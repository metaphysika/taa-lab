"""Check Job B's draft items for form and overlap (amendment 5, section 7; amendment 12, section 4; amendment 13). Offline.

Recall items get no form reading, since blocks that share their answers settle it, and a statement's is only printed.

python -m exploratory.aquinas_concept.job_b_items folders ITEMS OUT --work WORK --worked01 FOLDER [--only NAME:3,17 ...]
python -m exploratory.aquinas_concept.job_b_items settle ITEMS OUT

ITEMS holds one folder for each set, as the writers leave them. `folders` runs the frozen form checker, matches every
item with the study text by program, and makes reader folders: form-NAME, and overlap if anything was matched. After a
replacement, --only names the replaced items; the rest are not read again. `settle` lists the items that fail.
Keys stay in OUT/keys, and an item file that changed after the readers got it is refused.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from . import job_b_inputs as I
from . import writer_check as C
from . import writer_rules as R
from .calibration import need, put
from .matching_table import texts, worked
from .openbook_inputs import sha
from .register import dump, load
from .writer_folders import DOCS, lf

CHECK = dict(recall=C.recall, apply=C.apply_items, probe=C.probe)


def kind_of(name):
    return name.split('-')[0]


def presented(name, rows):
    """number -> what a form reader may be shown, by key. Recall shows the first of its four orders."""
    kind = kind_of(name)
    if kind == 'recall':
        return {f'{name}-{v["number"]}': (v['number'], v, v['right']) for v in R.item_presentation('recall', rows, name.split('-', 1)[1]) if v['order'] == 0}
    out = {}
    by = {r['number']: r for r in rows}
    for v in R.item_presentation(kind, rows):
        number = int(v['id'].split('-')[1])
        out[v['id']] = (number, v, by[number]['right'] if kind == 'apply' else v['id'].split('-')[2])
    return out


def form_folder(name, rows, numbers):
    shown = {k: v for k, v in presented(name, rows).items() if v[0] in numbers}
    view, key = R.reader_view('form', [dict(id=k) for k in shown], lambda r: R.form_view(kind_of(name), shown[r['id']][1]))
    return view, {short: dict(name=name, number=shown[long][0], answer=shown[long][2]) for short, long in key.items()}


def matches(job):
    """One set against its study text: (number, the first matched view, the ids of every record matched in any view)."""
    name, rows, restatements, block = job
    source = name.split('-', 1)[1] if kind_of(name) == 'recall' else None
    found = R.overlap_flags(kind_of(name), rows, restatements, block, source=source)
    by, out = {r['number']: r for r in rows}, {}
    for key, ids in found.items():
        number, part = key if isinstance(key, tuple) else (key, None)
        entry = out.setdefault((number, part if kind_of(name) == 'probe' else None), dict(view=dict(R.item_views(kind_of(name), by[number], source))[key], ids=set()))
        entry['ids'] |= set(ids)
    return [dict(name=name, number=n, part=part, view=e['view'], ids=sorted(e['ids'])) for (n, part), e in out.items()]


def overlap_folder(found, references):
    by = {r['id']: r for r in references}
    rows = [dict(id=f'{f["name"]}-{f["number"]}-{f["part"]}', **{k: f[k] for k in ('name', 'number', 'view', 'ids')}) for f in found]
    view, key = R.reader_view('overlap', rows, lambda r: dict(item=r['view'], records=[dict(text=R.visible_text(by[i])) for i in r['ids']]))
    named = {r['id']: r for r in rows}
    return view, {short: dict(name=named[long]['name'], number=named[long]['number'], ids=named[long]['ids']) for short, long in key.items()}


def wanted(only, sets):
    """--only NAME:3,17 -> numbers to read again. Pairs of apply items go together."""
    if not only:
        return {n: {r['number'] for r in rows} for n, rows in sets.items()}
    out = {n: set() for n in sets}
    for part in only:
        name, numbers = part.split(':')
        for n in map(int, numbers.split(',')):
            out[name] |= {n, n + 1 if n % 2 else n - 1} if name == 'apply' else {n}
    return out


def checked_items(items):
    sets = {n: load(items / n / 'items.jsonl') for n in I.NAMES}
    for n, rows in sets.items():
        errors = [e for e in CHECK[kind_of(n)](rows, items / n) if C.FLAG not in e]
        need(not errors, f'{n} fails its form checker: ' + '; '.join(errors[:5]))
    return sets


def folders(items, out, work, worked01, only=(), jobs=5):
    need(not out.exists(), 'OUT must be new')
    sets = checked_items(items)
    numbers = wanted(only, sets)
    rows, _ = texts(work)
    restatements = [r for arm in R.ARMS for r in rows[arm]]
    block, _ = worked(work, worked01)
    todo = [(n, [r for r in sets[n] if r['number'] in numbers[n]], restatements, block if n == 'apply' else ()) for n in I.NAMES if numbers[n]]
    if jobs == 1:
        results = list(map(matches, todo))
    else:
        with ProcessPoolExecutor(jobs) as pool:
            results = list(pool.map(matches, todo))
    found = [f for result in results for f in result]
    made = {f'form-{n}': form_folder(n, sets[n], numbers[n]) for n, *_ in todo if kind_of(n) != 'recall'}
    if found:
        made['overlap'] = overlap_folder(found, restatements + block)
    hashes = {n: sha((items / n / 'items.jsonl').read_bytes()) for n in I.NAMES}
    for name, (view, key) in made.items():
        put(out / name / 'view.jsonl', dump(view))
        put(out / name / 'BRIEF.md', lf(DOCS / f'AQUINAS_READER_BRIEF_{name.split("-")[0].upper()}.md'))
        put(out / 'keys' / f'{name}.json', json.dumps(key, indent=1, ensure_ascii=False))
    put(out / 'keys' / 'inputs.json', json.dumps(hashes, indent=1))
    return {name: len(view) for name, (view, _) in made.items()}


def settle(items, out):
    need(json.loads((out / 'keys' / 'inputs.json').read_bytes()) == {n: sha((items / n / 'items.jsonl').read_bytes()) for n in I.NAMES},
         'an item file changed after the readers got it')
    fails, guesses = [], {}
    for folder in sorted(p for p in out.iterdir() if p.is_dir() and p.name != 'keys'):
        key = json.loads((out / 'keys' / f'{folder.name}.json').read_bytes())
        form = folder.name != 'overlap'
        rows = load(folder / ('marks.jsonl' if form else 'verdicts.jsonl'))
        need(sorted(r['id'] for r in rows) == sorted(key), f'{folder.name}: every line of the view needs one answer')
        right = 0
        for r in rows:
            k = key[r['id']]
            if form:
                need(type(r['form']) is bool and r['guess'] in ('A', 'B', 'C', 'D', 'right', 'wrong', None), f'{folder.name}: malformed mark')
                right += R.form_fails(dict(r, form=True), k['answer'])
                failed, code = k['name'] != 'probe' and R.form_fails(r, k['answer']), 'FORM'
            else:
                need(r['verdict'] in ('PASS', 'FAIL'), 'overlap: malformed verdict')
                failed, code = r['verdict'] == 'FAIL', 'OVERLAP'
            if failed:
                fails.append(dict(name=k['name'], number=k['number'], code=code, why=r['why'] if form else r['shared']))
        if form:
            guesses[folder.name] = dict(items=len(rows), marked=sum(r['form'] for r in rows), guessed_right=right)
    report = dict(form_readings=guesses, fails=sorted(fails, key=lambda f: (f['name'], f['number'])),
                  replace={n: {code: sorted({f['number'] for f in fails if (f['name'], f['code']) == (n, code)}) for code in ('FORM', 'OVERLAP')} for n in I.NAMES})
    put(out / 'report.json', json.dumps(report, indent=1, ensure_ascii=False) + '\n')
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('folders', 'settle'))
    p.add_argument('items', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--work', type=Path)
    p.add_argument('--worked01', type=Path)
    p.add_argument('--only', nargs='+', default=())
    a = p.parse_args()
    if a.mode == 'folders':
        if not a.work or not a.worked01:
            p.error('--work and --worked01 are needed')
        print(json.dumps(folders(a.items, a.out, a.work, a.worked01, a.only), indent=1))
    else:
        print(json.dumps(settle(a.items, a.out)['replace'], indent=1))


if __name__ == '__main__':
    main()
