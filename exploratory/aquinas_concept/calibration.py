"""Collect and read the calibration batch (amendment 5, section 9). Offline; rules live in writer_rules.

python -m exploratory.aquinas_concept.calibration accept WORK ARM SECTION   # p/q/r folders -> accepted records
python -m exploratory.aquinas_concept.calibration flags WORK ARM            # folder for the reader of flagged records
python -m exploratory.aquinas_concept.calibration readers WORK              # fidelity folders and the keyless worked set
python -m exploratory.aquinas_concept.calibration report WORK --tokenizer FOLDER

WORK holds the writers' folders: p07 to p09 for (a), q for (b), r for (b2), and w01.
Keys to the readers' names stay in WORK/keys, outside every reader's folder.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys

from . import writer_rules as R
from .register import dump, flat, load
from .writer_check import sections, task
from .writer_folders import DOCS, HERE, lf

FOLDER = dict(a='p', b='q', b2='r')
SECTIONS = (7, 8, 9)
QUESTION = 'Which option is best? If two are equally good, name both.'


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))


def form_check(folder):
    """The writer's own frozen checker. 0 is a pass; flags are for a reader."""
    run = subprocess.run([sys.executable, '-I', 'check.py', 'records.jsonl'], cwd=folder,
                         capture_output=True, text=True, encoding='utf-8')
    return run.returncode, run.stdout.splitlines()


def accepted(work, arm):
    return [r for s in SECTIONS for r in load(work / 'accepted' / f'{arm}-{s:02}.jsonl')]


def accept(work, arm, section):
    folder = work / f'{FOLDER[arm]}{section:02}'
    code, lines = form_check(folder)
    print('\n'.join(lines))
    if code:
        raise ValueError('the form check does not pass')
    cfg, cases = task(folder), load(folder / 'cases.jsonl')
    source = {k: flat(v) for k, v in sections(folder).items()}
    partners = {r['number']: r for r in load(work / 'accepted' / f'a-{section:02}.jsonl')} if arm == 'b2' else {}
    settled = work / 'keys' / f'told-{arm}.json'
    told = json.loads(settled.read_bytes()) if settled.exists() else {}
    rows = [R.accepted_record(r, arm, section, source, cases, [] if arm == 'b2' else list(cfg['labels'].values()),
                              told.get(R.record_id(arm, section, r['number'])), partners.get(r['number']))
            for r in load(folder / 'records.jsonl')]
    flagged = [r['id'] for r in rows if r['id'] not in told and R.case_flags(r, cases)]
    plan = R.cap_repair_plan(rows, cfg['caps'])
    put(work / 'accepted' / f'{arm}-{section:02}.jsonl', dump(rows))
    print(json.dumps(dict(records=len(rows), uses=R.use_counts(rows), flagged=flagged, caps=plan), indent=1))


def flags(work, arm):
    """Records that may point to a case the writer did not list. The reader's list replaces the writer's."""
    out, rows, cases = work / f'f-{arm}', accepted(work, arm), {}
    for s in SECTIONS:
        cases.update({c['id']: c for c in load(work / f'{FOLDER[arm]}{s:02}' / 'cases.jsonl')})
    chosen = [r for r in rows if R.case_flags(r, list(cases.values()))]
    view, key = R.reader_view('audit', chosen, lambda r: dict(text=r['question'] + '\n\n' + r['answer'], flag=True))
    put(out / 'BRIEF.md', lf(DOCS / 'AQUINAS_READER_BRIEF_AUDIT.md'))
    put(out / 'records.jsonl', dump(view))
    put(out / 'cases.jsonl', dump({k: c[k] for k in ('id', 'section', 'span', 'general')} for c in cases.values()))
    put(work / 'keys' / f'f-{arm}.json', json.dumps(key, indent=1))
    print(len(view), 'flagged records')


def settle(work, arm):
    key = json.loads((work / 'keys' / f'f-{arm}.json').read_bytes())
    rows = load(work / f'f-{arm}' / 'levels.jsonl')
    if sorted(r['id'] for r in rows) != sorted(key) or any(not isinstance(r['told'], list) for r in rows):
        raise ValueError('the reader must settle every flagged record once')
    put(work / 'keys' / f'told-{arm}.json', json.dumps({key[r['id']]: r['told'] for r in rows}, indent=1))
    print(dict(Counter(r['level'] for r in rows)), [(key[r['id']], r['why']) for r in rows if r['level'] in ('E3', 'E4')])


def parts():
    """Section 08 is read in two halves, so that no reader gets more than 52 pairs."""
    return {'07': [(7, R.calibration_numbers(7))], '09': [(9, R.calibration_numbers(9))],
            '08x': [(8, list(range(1, 45)))], '08y': [(8, list(range(45, 89)))]}


def readers(work):
    arms = {arm: {(int(r['section']), r['number']): r for r in accepted(work, arm)} for arm in R.ARMS}
    visible = lambda r: {k: r[k] for k in ('section', 'question', 'answer', 'quotes')}
    for name, chosen in parts().items():
        (section, numbers), = chosen
        for kind, group in (('aq', ('a', 'b2')), ('as', ('b',))):
            out, rows, pairs = work / f'g-{kind}-{name}', [], {}
            rows = [arms[arm][section, n] for n in numbers for arm in group]
            view, key = R.reader_view('fidelity', rows, visible)
            if kind == 'aq':
                pairs = {R.reader_name('pair', R.record_id('a', section, n)):
                         [R.reader_name('fidelity', R.record_id(arm, section, n)) for arm in group] for n in numbers}
                of = {i: p for p, ids in pairs.items() for i in ids}
                view = sorted((dict(r, pair=of[r['id']], plain=key[r['id']].startswith('b2-')) for r in view),
                              key=lambda r: (r['pair'], r['id']))
                put(out / 'source_plain.txt', (work / f'r{section:02}' / 'source.txt').read_bytes())
                put(out / 'glossary.json', lf(HERE / 'glossary_b2_v1.json'))
            put(out / 'source.txt', (work / f'{FOLDER[group[0]]}{section:02}' / 'source.txt').read_bytes())
            put(out / 'BRIEF.md', lf(DOCS / 'AQUINAS_READER_BRIEF_FIDELITY.md'))
            put(out / 'sample.jsonl', dump(view))
            put(work / 'keys' / f'g-{kind}-{name}.json', json.dumps(dict(ids=key, pairs=pairs), indent=1))
    worked(work)


def worked_rows(work):
    return [dict(r, id=R.worked_id(1, r['number'])) for r in load(work / 'w01' / 'records.jsonl')]


def worked(work):
    rows = worked_rows(work)
    letters = R.worked_letters(rows, calibration=True)
    view, key = R.reader_view('worked', rows, lambda r: dict(text=R.worked_turns(r, letters[r['id']])['user'].replace(
        '\n\nWhat is the best thing to do?\n', '\n\n')))
    put(work / 'h-w01' / 'records.jsonl', dump(view))
    put(work / 'h-w01' / 'QUESTION.txt', QUESTION + '\n')
    put(work / 'keys' / 'h-w01.json', json.dumps({k: letters[v] for k, v in key.items()}, indent=1))


def verdicts(work):
    """Attach every reader's verdict; return records by arm, extras, and pairs with real ids."""
    by_id, extras, pairs = {r['id']: r for arm in R.ARMS for r in accepted(work, arm)}, [], {}
    for path in sorted((work / 'keys').glob('g-*.json')):
        key, folder = json.loads(path.read_bytes()), work / path.stem
        found = load(folder / 'verdicts.jsonl')
        if sorted(r['id'] for r in found) != sorted(key['ids']):
            raise ValueError(f'{path.stem}: one verdict for every record is required')
        for r in found:
            by_id[key['ids'][r['id']]].update(verdict=r['verdict'], codes=r['codes'], notes=r['notes'], why=r['why'])
        if key['pairs']:
            pairs.update({p: [key['ids'][i] for i in ids] for p, ids in key['pairs'].items()})
            extras += [dict(e, extra=[dict(x, id=key['ids'][x['id']]) for x in e['extra']])
                       for e in load(folder / 'extras.jsonl')]
    return {arm: [r for r in by_id.values() if r['arm'] == arm] for arm in R.ARMS}, extras, pairs


def links(work, run=6, ratio=.50):
    found = {arm: R.arm_links(accepted(work, arm), run, ratio) for arm in R.ARMS}
    free = R.calibration_free(found, R.calibration_numbers(8))
    return found, {'/'.join(k): v for k, v in free.items()}


def report(work, tokenizer):
    from transformers import AutoTokenizer
    from .openbook_inputs import checked
    from .source_records import TOKENIZER, measured
    for name, digest in TOKENIZER.items():
        checked(tokenizer / name, digest)
    tok = AutoTokenizer.from_pretrained(tokenizer, local_files_only=True)
    found, free = links(work)
    tokens = {arm: {c: [measured(tok, dict(user=r['question'], assistant=r['answer'])) for r in accepted(work, arm)
                        if r['component'] == c] for c in ('qa', 'cn')} for arm in R.ARMS}
    records, extras, pairs = verdicts(work)
    joined = R.join_fidelity([r for rows in records.values() for r in rows], extras, pairs)
    answers = {r['id']: r['answer'] for r in load(work / 'h-w01' / 'answers.jsonl')}
    key = json.loads((work / 'keys' / 'h-w01.json').read_bytes())
    if set(answers) != set(key):
        raise ValueError('the worked reader must answer every record')
    wrong = [k for k in key if answers[k] != [key[k]]]
    linked = {i for pair in found['b'] for i in pair}
    plain = {c: [r['id'] for r in records['b'] if r['section'] == '08' and r['component'] == c
                 and not r['case'] and r['id'] not in linked] for c in ('qa', 'cn')}
    return dict(
        accepted_sha256={f'{arm}-{s:02}': hashlib.sha256((work / 'accepted' / f'{arm}-{s:02}.jsonl').read_bytes()).hexdigest()
                         for arm in R.ARMS for s in SECTIONS},
        uses={arm: R.use_counts(rows) for arm, rows in records.items()},
        forms=R.form_mix(records), links={arm: len(v) for arm, v in found.items()}, free_08=free,
        targets=R.token_targets(tokens['a']),
        means={arm: {c: {k: statistics.mean(r[k] for r in rows) for k in ('total', 'scored', 'user')} for c, rows in by.items()}
               for arm, by in tokens.items()},
        longest=max(r['total'] for by in tokens.values() for rows in by.values() for r in rows),
        astronomy_08_without_cases=plain, worked_differs=wrong,
        failures=[{k: r.get(k) for k in ('id', 'codes', 'why', 'pair_difference')} for r in joined if r['verdict'] == 'FAIL'],
        extras=[e for e in extras if e['extra']],
        verdict=R.calibration_verdict(records, len(wrong), len(plain['qa']), len(plain['cn']), extras=extras, pairs=pairs))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('accept', 'flags', 'settle', 'readers', 'worked', 'links', 'report'))
    p.add_argument('work', type=Path)
    p.add_argument('arm', nargs='?', choices=R.ARMS)
    p.add_argument('section', nargs='?', type=int, choices=SECTIONS)
    p.add_argument('--tokenizer', type=Path)
    a = p.parse_args()
    if a.mode == 'accept':
        accept(a.work, a.arm, a.section)
    elif a.mode in ('flags', 'settle'):
        globals()[a.mode](a.work, a.arm)
    elif a.mode in ('readers', 'worked'):
        globals()[a.mode](a.work)
    elif a.mode == 'links':
        found, free = links(a.work)
        print(json.dumps(dict(links={k: len(v) for k, v in found.items()}, free_08=free), indent=1))
    else:
        result = report(a.work, a.tokenizer)
        put(a.work / 'report.json', json.dumps(result, indent=1, ensure_ascii=False) + '\n')
        print(json.dumps(result['verdict'], indent=1))


if __name__ == '__main__':
    main()
