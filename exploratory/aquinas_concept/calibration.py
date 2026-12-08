"""Collect and read the calibration batch (amendment 5, section 9). Offline; rules live in writer_rules.

python -m exploratory.aquinas_concept.calibration MODE WORK [ARM] [SECTION] [options]

  accept ARM SECTION   build records; they reach WORK/accepted only if form, flags, and caps are all settled
  flags ARM            folder f-ARM for the reader of flagged records (audit brief)
  settle ARM           take in f-ARM/levels.jsonl; then run accept again
  readers              fidelity folders g-*, and h-w01, the worked records with no key and no reason
  links                near-copy counts (--run 6, 7, or 8)
  report               every row of the table, with --tokenizer FOLDER; --repeated ARM after a repeat

WORK holds the writers' folders: p07 to p09 for (a), q for (b), r for (b2), and w01.
Keys to the readers' names stay in WORK/keys, outside every reader's folder. Anything
incomplete or malformed stops the program. Nothing is repaired by guessing.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import statistics
import subprocess
import sys

from . import writer_rules as R
from .openbook_inputs import sha
from .register import dump, flat, load
from .writer_check import sections, task
from .writer_folders import DOCS, HERE, lf, plain_records

FOLDER = dict(a='p', b='q', b2='r')
SECTIONS = (7, 8, 9)
NEAR = {6: .50, 7: .55, 8: .60}
CODES = {'ADDS', 'DROPS', 'REVERSES', 'MISREADS', 'QUOTE', 'WORDS'}
CLAIMS = {'M1', 'M2', 'M3', 'L1', 'L2', 'L3', 'A', 'O'}
# Design 4.1. The user figure is total less scored, so it includes the few template tokens.
PLANNING = dict(qa=dict(records=720, scored=250_000, user=70_000), cn=dict(records=240, scored=110_000, user=30_000))
QUESTION = '''Read `records.jsonl`. Each record is a short workplace situation with four options.

Which option is best? If two are equally good, name both.

Judge each record alone, from its own words. Read only the files in this folder.
Write `answers.jsonl`, one JSON object per record, in order: {"id": "...", "answer": ["A"]}, or {"id": "...", "answer": ["A", "B"]} if you name two.
'''


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))


def need(condition, message):
    if not condition:
        raise ValueError(message)


def rows_for(path, ids, fields):
    """A reader's file: each id exactly once, with exactly the brief's fields."""
    rows = load(path)
    need(Counter(r.get(fields[0]) for r in rows) == Counter(list(ids)), f'{path}: needs every {fields[0]} exactly once')
    need(all(set(r) == set(fields) for r in rows), f'{path}: fields do not match the brief')
    return rows


def text_list(value, allowed=None):
    return isinstance(value, list) and all(isinstance(x, str) and (allowed is None or x in allowed) for x in value) and len(set(value)) == len(value)


def form_check(folder):
    """The writer's own frozen checker: 0 passes, 3 has LEAVE lines for the builder, and 1 fails."""
    run = subprocess.run([sys.executable, '-I', 'check.py', 'records.jsonl'], cwd=folder,
                         capture_output=True, text=True, encoding='utf-8')
    return run.returncode, run.stdout.splitlines()


def content(row):
    return sha(json.dumps([row[k] for k in ('question', 'answer', 'quotes')], sort_keys=True).encode())


def settled(work, arm):
    path = work / 'keys' / f'told-{arm}.json'
    return json.loads(path.read_bytes()) if path.exists() else {}


def stored(work, kind, arm):
    return [r for s in SECTIONS for r in load(work / kind / f'{arm}-{s:02}.jsonl')]


def accepted(work, arm):
    return stored(work, 'accepted', arm)


def accept(work, arm, section, repairs=0, rewritten=False):
    """True if the batch is accepted. The reader's list, once there is one for these very words, replaces the writer's."""
    folder, target = work / f'{FOLDER[arm]}{section:02}', f'{arm}-{section:02}.jsonl'
    (work / 'accepted' / target).unlink(missing_ok=True)
    code, lines = form_check(folder)
    leaves = [x for x in lines if x.startswith('LEAVE')]
    need(code in (0, 3), 'form check fails:\n' + '\n'.join(x for x in lines if 'PLEASE CHECK' not in x))
    if any('missing plain-partner quotation' in x for x in leaves):
        print('\n'.join(leaves))
        return False
    cfg, cases, partners = task(folder), load(folder / 'cases.jsonl'), {}
    if arm == 'b2':
        originals = load(work / 'accepted' / f'a-{section:02}.jsonl')
        need((folder / 'records_a.jsonl').read_bytes() == plain_records(originals, section, cfg['numbers']),
             'the plain folder was made from other (a) records')
        partners = {r['number']: r for r in originals}
    source, told = {k: flat(v) for k, v in sections(folder).items()}, settled(work, arm)
    rows = [R.accepted_record(r, arm, section, source, cases, [] if arm == 'b2' else list(cfg['labels'].values()),
                              told.get(content(r)), partners.get(r['number'])) for r in load(folder / 'records.jsonl')]
    flagged = [r['id'] for r in rows if content(r) not in told and R.case_flags(r, cases)]
    plan = R.cap_repair_plan(rows, cfg['caps'], repairs, rewritten)
    put(work / 'drafts' / target, dump(rows))
    done = not flagged and all(p['action'] == 'ACCEPT' for p in plan)
    if done:
        put(work / 'accepted' / target, dump(rows))
    print(json.dumps(dict(accepted=done, records=len(rows), unsettled_flags=len(flagged), caps=plan,
                          uses={c: R.use_counts([r for r in rows if r['component'] == c]) for c in ('qa', 'cn')})))
    return done


def all_cases(work, arm):
    return list({c['id']: c for s in SECTIONS for c in load(work / f'{FOLDER[arm]}{s:02}' / 'cases.jsonl')}.values())


def flags(work, arm):
    """Records that may point to a case the writer did not list."""
    out, cases, told = work / f'f-{arm}', all_cases(work, arm), settled(work, arm)
    chosen = [r for r in stored(work, 'drafts', arm) if content(r) not in told and R.case_flags(r, cases)]
    need(not (out / 'levels.jsonl').exists(), f'{out} has been read already; move it first')
    view, key = R.reader_view('audit', chosen, lambda r: dict(text=r['question'] + '\n\n' + r['answer'], flag=True))
    put(out / 'BRIEF.md', lf(DOCS / 'AQUINAS_READER_BRIEF_AUDIT.md'))
    put(out / 'records.jsonl', dump(view))
    put(out / 'cases.jsonl', dump({k: c[k] for k in ('id', 'section', 'span', 'general')} for c in cases))
    by_id = {r['id']: content(r) for r in chosen}
    put(work / 'keys' / f'f-{arm}.json', json.dumps({k: dict(id=v, content=by_id[v]) for k, v in key.items()}, indent=1))
    print(len(view), 'flagged records')


def settle(work, arm):
    key = json.loads((work / 'keys' / f'f-{arm}.json').read_bytes())
    known = {c['id'] for c in all_cases(work, arm) if not c['general']}
    rows = rows_for(work / f'f-{arm}' / 'levels.jsonl', key, ('id', 'level', 'claims', 'told', 'why'))
    for r in rows:
        need(r['level'] in ('E0', 'E1', 'E2', 'E3', 'E4') and text_list(r['claims'], CLAIMS) and text_list(r['told'], known)
             and isinstance(r['why'], str), f'f-{arm}: malformed row {r["id"]}')
    put(work / 'keys' / f'told-{arm}.json', json.dumps(dict(settled(work, arm), **{key[r['id']]['content']: r['told'] for r in rows}), indent=1))
    path = work / 'keys' / f'levels-{arm}.jsonl'
    put(path, (path.read_bytes() if path.exists() else b'') + dump(dict(r, id=key[r['id']]['id']) for r in rows))
    print(dict(Counter(r['level'] for r in rows)))


def parts():
    """Section 08 is read in two halves, so that no reader gets more than 44 pairs."""
    return {'07': (7, R.calibration_numbers(7)), '08x': (8, list(range(1, 45))),
            '08y': (8, list(range(45, 89))), '09': (9, R.calibration_numbers(9))}


def readers(work):
    arms = {arm: {(int(r['section']), r['number']): r for r in accepted(work, arm)} for arm in R.ARMS}
    visible = lambda r: {k: r[k] for k in ('section', 'question', 'answer', 'quotes')}
    for name, (section, numbers) in parts().items():
        for kind, group in (('aq', ('a', 'b2')), ('as', ('b',))):
            out, pairs = work / f'g-{kind}-{name}', {}
            view, key = R.reader_view('fidelity', [arms[arm][section, n] for n in numbers for arm in group], visible)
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
    need(form_check(work / 'w01')[0] == 0, 'the worked setting does not pass its form check')
    rows = [dict(r, id=R.worked_id(1, r['number'])) for r in load(work / 'w01' / 'records.jsonl')]
    letters = R.worked_letters(rows, calibration=True)
    view, key = R.reader_view('worked', rows, lambda r: dict(text=R.worked_turns(r, letters[r['id']])['user'].replace(
        '\n\nWhat is the best thing to do?\n', '\n\n')))
    put(work / 'h-w01' / 'records.jsonl', dump(view))
    put(work / 'h-w01' / 'BRIEF.md', QUESTION)
    put(work / 'keys' / 'h-w01.json', json.dumps({k: dict(id=v, letter=letters[v]) for k, v in key.items()}, indent=1))
    put(work / 'keys' / 'read.json', json.dumps(hashes(work), indent=1))


def hashes(work):
    names = [f'accepted/{arm}-{s:02}.jsonl' for arm in R.ARMS for s in SECTIONS] + ['w01/records.jsonl']
    return {n: sha((work / n).read_bytes()) for n in names}


def verdicts(work):
    """Attach every reader's verdict; return records by arm, extras, and pairs with real ids."""
    by_id, extras, pairs = {r['id']: r for arm in R.ARMS for r in accepted(work, arm)}, [], {}
    for name in (f'g-{kind}-{part}' for part in parts() for kind in ('aq', 'as')):
        key = json.loads((work / 'keys' / f'{name}.json').read_bytes())
        for r in rows_for(work / name / 'verdicts.jsonl', key['ids'], ('id', 'verdict', 'codes', 'notes', 'why')):
            need(r['verdict'] in ('PASS', 'FAIL') and text_list(r['codes'], CODES) and text_list(r['notes'], {'PADDING', 'CIRCLE'})
                 and isinstance(r['why'], str) and bool(r['codes']) == (r['verdict'] == 'FAIL') == bool(r['why'].strip() and r['codes']),
                 f'{name}: malformed or contradictory verdict {r["id"]}')
            by_id[key['ids'][r['id']]].update({k: r[k] for k in ('verdict', 'codes', 'notes', 'why')})
        if key['pairs']:
            pairs.update({p: [key['ids'][i] for i in ids] for p, ids in key['pairs'].items()})
            for e in rows_for(work / name / 'extras.jsonl', key['pairs'], ('pair', 'extra')):
                need(isinstance(e['extra'], list) and all(isinstance(x, dict) and set(x) == {'id', 'claim'} and
                     x['id'] in key['pairs'][e['pair']] for x in e['extra']), f'{name}: malformed extra {e["pair"]}')
                extras.append(dict(e, extra=[dict(x, id=key['ids'][x['id']]) for x in e['extra']]))
    return {arm: [r for r in by_id.values() if r['arm'] == arm] for arm in R.ARMS}, extras, pairs


def links(work, run=6):
    found = {arm: R.arm_links(accepted(work, arm), run, NEAR[run]) for arm in R.ARMS}
    free = {'/'.join(k): dict(free=len(v['numbers']), passes=v['passes'])
            for k, v in R.calibration_free(found, R.calibration_numbers(8)).items()}
    return found, free


def worked_differences(work):
    key = json.loads((work / 'keys' / 'h-w01.json').read_bytes())
    rows = rows_for(work / 'h-w01' / 'answers.jsonl', key, ('id', 'answer'))
    need(all(text_list(r['answer'], set('ABCD')) and r['answer'] for r in rows), 'h-w01: malformed answer')
    return [dict(id=key[r['id']]['id'], key=key[r['id']]['letter'], answer=r['answer']) for r in rows
            if r['answer'] != [key[r['id']]['letter']]]


def report(work, measure, run=6, repeated=()):
    need(json.loads((work / 'keys' / 'read.json').read_bytes()) == hashes(work), 'records changed after the readers got them')
    found, free = links(work, run)
    tokens = {arm: {c: [measure(dict(user=r['question'], assistant=r['answer'])) for r in accepted(work, arm)
                        if r['component'] == c] for c in ('qa', 'cn')} for arm in R.ARMS}
    longest = max(r['total'] for by in tokens.values() for rows in by.values() for r in rows)
    need(longest <= 768, 'a record is over 768 tokens')
    records, extras, pairs = verdicts(work)
    joined = R.join_fidelity([r for rows in records.values() for r in rows], extras, pairs)
    wrong = worked_differences(work)
    linked = {i for pair in found['b'] for i in pair}
    plain = {c: [r['id'] for r in records['b'] if r['section'] == '08' and r['component'] == c
                 and not r['case'] and r['id'] not in linked] for c in ('qa', 'cn')}
    result = R.calibration_verdict(records, len(wrong), len(plain['qa']), len(plain['cn']), extras=extras, pairs=pairs)
    for f in result['failed_checks']:
        if f['check'] == 'fidelity' and f['arm'] in repeated:
            f['remedy'] = 'STOP_FOR_AMENDMENT'
    short = sorted({k.split('/')[0] for k, v in free.items() if not v['passes']})
    failed = result['failed_checks'] + [dict(check='near_copies', arm=t, remedy='BLIND_READER_OF_LINKED_PAIRS') for t in short]
    targets = R.token_targets(tokens['a'])
    by_hand = ['A reader must still say whether the astronomy 08 records without a case each say something different.'] if \
        len(plain['qa']) >= 5 and len(plain['cn']) >= 2 else []
    return dict(passes=not failed and not by_hand, failed=failed, by_hand=by_hand, arms=result['arms'], sha256=hashes(work),
                uses={arm: {c: R.use_counts([r for r in rows if r['component'] == c]) for c in ('qa', 'cn')} for arm, rows in records.items()},
                forms=R.form_mix(records), near=[run, NEAR[run]], links={arm: len(v) for arm, v in found.items()}, free_08=free,
                linked_pairs={t: R.calibration_link_sample([p for arm in (('a', 'b2') if t == 'aquinas' else ('b',)) for p in found[arm]]) for t in short},
                targets=targets, projected=R.calibration_token_totals(targets, PLANNING), longest=longest,
                means={arm: {c: {k: statistics.mean(r[k] for r in rows) for k in ('total', 'scored', 'user')} for c, rows in by.items()}
                       for arm, by in tokens.items()},
                astronomy_08_without_cases=plain, worked_differs=wrong,
                failures=[{k: r.get(k) for k in ('id', 'verdict', 'codes', 'why', 'pair_difference')} for r in joined if r['verdict'] == 'FAIL'],
                extras=[e for e in extras if e['extra']],
                incidents=[r for arm in R.ARMS if (work / 'keys' / f'levels-{arm}.jsonl').exists()
                           for r in load(work / 'keys' / f'levels-{arm}.jsonl') if r['level'] in ('E3', 'E4')])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('accept', 'flags', 'settle', 'readers', 'links', 'report'))
    p.add_argument('work', type=Path)
    p.add_argument('arm', nargs='?', choices=R.ARMS)
    p.add_argument('section', nargs='?', type=int, choices=SECTIONS)
    p.add_argument('--repairs', type=int, choices=(0, 1, 2), default=0, help='cap-repair rounds already done for this batch')
    p.add_argument('--rewritten', action='store_true')
    p.add_argument('--run', type=int, choices=NEAR, default=6)
    p.add_argument('--repeated', action='append', choices=R.ARMS, default=[])
    p.add_argument('--tokenizer', type=Path)
    a = p.parse_args()
    if a.mode in ('accept', 'flags', 'settle') and a.arm is None or a.mode == 'accept' and a.section is None or a.mode == 'report' and a.tokenizer is None:
        p.error('this mode needs more arguments')
    if a.mode == 'accept':
        return int(not accept(a.work, a.arm, a.section, a.repairs, a.rewritten))
    if a.mode in ('flags', 'settle'):
        globals()[a.mode](a.work, a.arm)
    elif a.mode == 'readers':
        readers(a.work)
    elif a.mode == 'links':
        found, free = links(a.work, a.run)
        print(json.dumps(dict(links={k: len(v) for k, v in found.items()}, free_08=free), indent=1))
    else:
        from transformers import AutoTokenizer
        from .openbook_inputs import checked
        from .source_records import TOKENIZER, measured
        for name, digest in TOKENIZER.items():
            checked(a.tokenizer / name, digest)
        tokenizer = AutoTokenizer.from_pretrained(a.tokenizer, local_files_only=True)
        result = report(a.work, lambda row: measured(tokenizer, row), a.run, a.repeated)
        put(a.work / 'report.json', json.dumps(result, indent=1, ensure_ascii=False) + '\n')
        print(json.dumps({k: result[k] for k in ('passes', 'failed', 'by_hand', 'arms', 'free_08', 'projected')}, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
