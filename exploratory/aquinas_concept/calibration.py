"""Collect and read the calibration batch (amendment 5, section 9, and amendment 8). Offline; rules live in writer_rules.

python -m exploratory.aquinas_concept.calibration MODE WORK [ARM] [SECTION] [options]

  accept ARM SECTION   build records; they reach WORK/accepted only if form, flags, and caps are all settled
  flags ARM            folder f-ARM for the reader of flagged records (audit brief)
  settle ARM           take in f-ARM/levels.jsonl; then run accept again
  early                the early readings of (a) 08: folders e-a08 (fidelity) and i-a08 (idle sentences), or their counts once read
  readers              fidelity folders g-*, idle-sentence folders i-1 to i-4, and h-w01, the worked records with no key and no reason
  links                near-copy counts (--run 6, 7, or 8)
  report               every row of the table, with --tokenizer FOLDER; --repeated ARM (or worked) after a repeat

WORK holds the writers' folders: p08 and p09 for (a), q for (b), r for (b2), and w01.
Keys to the readers' names stay in WORK/keys, outside every reader's folder. Anything
incomplete or malformed stops the program. Nothing is repaired by guessing.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys

from . import writer_rules as R
from .openbook_inputs import sha
from .register import dump, flat, load
from .writer_check import sections, task
from .writer_folders import DOCS, HERE, lf, plain_records

FOLDER = dict(a='p', b='q', b2='r')
SECTIONS = R.CALIBRATION
NEAR = {6: .50, 7: .55, 8: .60}
CODES = {'ADDS', 'DROPS', 'REVERSES', 'MISREADS', 'QUOTE', 'WORDS'}
CLAIMS = {'M1', 'M2', 'M3', 'L1', 'L2', 'L3', 'A', 'O'}
IDLE = {'AGAIN', 'UNSAID', 'REMARK', 'ASTRAY'}
# Amendment 8, which restates design 4.1 from the length test.
PLANNING = dict(qa=dict(records=720, scored=119_000, user=31_000), cn=dict(records=240, scored=63_000, user=16_000))
LINK_REMEDY = {6: 'BLIND_READER_OF_LINKED_PAIRS', 7: 'MOVE_TO_8_AND_0.60', 8: 'STOP_FOR_AMENDMENT'}
VERDICT = ('id', 'verdict', 'codes', 'notes', 'why')
READ = ('verdicts.jsonl', 'extras.jsonl', 'answers.jsonl', 'idle.jsonl')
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
    need(all(isinstance(r, dict) and isinstance(r.get(fields[0]), str) for r in rows), f'{path}: each line must be an object with an id')
    need(Counter(r.get(fields[0]) for r in rows) == Counter(list(ids)), f'{path}: needs every {fields[0]} exactly once')
    need(all(set(r) == set(fields) for r in rows), f'{path}: fields do not match the brief')
    return rows


def text_list(value, allowed=None):
    return isinstance(value, list) and all(isinstance(x, str) and (allowed is None or x in allowed) for x in value) and len(set(value)) == len(value)


def form_check(folder):
    """The writer's own frozen checker: 0 passes, 3 has LEAVE lines for the builder, and 1 fails."""
    run = subprocess.run([sys.executable, '-I', '-X', 'utf8', 'check.py', 'records.jsonl'], cwd=folder,
                         capture_output=True, text=True, encoding='utf-8')
    return run.returncode, run.stdout.splitlines()


def content(row):
    return sha(json.dumps([row[k] for k in ('question', 'answer', 'quotes')], sort_keys=True).encode())


def settled(work, arm):
    """The flag reader's rows, by the exact words that were read."""
    path = work / 'keys' / f'levels-{arm}.json'
    return json.loads(path.read_bytes()) if path.exists() else {}


def ready(work, path):
    return [s for s in SECTIONS if (work / path(s)).exists()]


def accepted(work, arm):
    return [r for s in SECTIONS for r in load(work / 'accepted' / f'{arm}-{s:02}.jsonl')]


def accept(work, arm, section, repairs=0, rewritten=False):
    """True if the batch is accepted. The reader's list, once there is one for these very words, replaces the writer's."""
    folder, target = work / f'{FOLDER[arm]}{section:02}', f'{arm}-{section:02}.jsonl'
    for old in (arm, 'b2') if arm == 'a' else (arm,):  # new originals need new partners
        (work / 'accepted' / f'{old}-{section:02}.jsonl').unlink(missing_ok=True)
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
                              told.get(content(r), {}).get('told'), partners.get(r['number'])) for r in load(folder / 'records.jsonl')]
    flagged = [r['id'] for r in rows if content(r) not in told and R.case_flags(r, cases)]
    banned = [r['id'] for r in rows if told.get(content(r), {}).get('level') in ('E3', 'E4')]
    plan = R.cap_repair_plan(rows, cfg['caps'], repairs, rewritten)
    put(work / 'drafts' / target, dump(rows))
    done = not flagged and not banned and all(p['action'] == 'ACCEPT' for p in plan)
    if done:
        put(work / 'accepted' / target, dump(rows))
        if arm == 'b2':
            put(work / 'keys' / f'pair-{section:02}.json', json.dumps(pair_hashes(work, section)))
    print(json.dumps(dict(accepted=done, records=len(rows), unsettled_flags=len(flagged), replace_new_incidents=banned, caps=plan,
                          uses={c: R.use_counts([r for r in rows if r['component'] == c]) for c in ('qa', 'cn')})))
    return done


def pair_hashes(work, section):
    return [sha((work / 'accepted' / f'{arm}-{section:02}.jsonl').read_bytes()) for arm in ('a', 'b2')]


def all_cases(work, arm):
    return list({c['id']: c for s in ready(work, lambda s: f'{FOLDER[arm]}{s:02}/cases.jsonl') for c in load(work / f'{FOLDER[arm]}{s:02}' / 'cases.jsonl')}.values())


def flags(work, arm):
    """Records, in the sections drafted so far, that may point to a case the writer did not list."""
    out, cases, told = work / f'f-{arm}', all_cases(work, arm), settled(work, arm)
    drafts = [r for s in ready(work, lambda s: f'drafts/{arm}-{s:02}.jsonl') for r in load(work / 'drafts' / f'{arm}-{s:02}.jsonl')]
    need(drafts, f'no drafts of {arm}')
    chosen = [r for r in drafts if content(r) not in told and R.case_flags(r, cases)]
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
             and isinstance(r['why'], str) and (r['level'] in ('E3', 'E4') or not r['claims'])
             and (r['level'] in ('E0', 'E2') or r['why'].strip()), f'f-{arm}: malformed row {r["id"]}')
    put(work / 'keys' / f'levels-{arm}.json', json.dumps(dict(
        settled(work, arm), **{key[r['id']]['content']: dict(r, id=key[r['id']]['id']) for r in rows}), indent=1))
    print(dict(Counter(r['level'] for r in rows)))


IDLE_FOLDERS = ('i-1', 'i-2', 'i-3', 'i-4')


def parts():
    """Section 09 is read in two halves, so that no reader gets more than 50 pairs."""
    long = R.record_numbers(9)
    return {'08': (8, R.record_numbers(8)), '09x': (9, long[:50]), '09y': (9, long[50:])}


def visible(r):
    return {k: r[k] for k in ('section', 'question', 'answer', 'quotes')}


def good_verdict(r):
    return (r['verdict'] in ('PASS', 'FAIL') and text_list(r['codes'], CODES) and text_list(r['notes'], {'CIRCLE'})
            and isinstance(r['why'], str) and bool(r['codes']) == (r['verdict'] == 'FAIL')
            and (r['verdict'] == 'PASS' or bool(r['why'].strip())))


def answer_sentences(text):
    """The answer cut into sentences, with every word kept. Titles and initials do not end one."""
    title = ''.join(rf'(?<!\b{t}\.)' for t in ('Mr', 'Mrs', 'Dr', 'St', 'Prof', 'cf', 'Div', 'Lib', 'Verb', '[A-HJ-Z]'))
    return [x for x in re.split(rf'(?<=[.?!]){title}\s+(?=[A-Z"])|(?<=[.?!]")\s+(?=[A-Z"])', text) if x]


def idle_folders(records, names, source):
    """Reader folders and private keys. Records are spread evenly. Every reader also gets all 16 controls, which look alike."""
    kind = {'a': 'packet-', 'b': 'astronomy-'}
    rows = [dict(id=r['id'], group=f"{r['arm']}-{r['section']}-{r['component']}", section=kind[r['arm']] + r['section'],
                 question=r['question'], answer=r['answer']) for r in records]
    controls = load(HERE / 'idle_controls_v1.jsonl')
    rows.sort(key=lambda r: (r['group'], R.digest('amendment8-idle|' + r['id'])))
    result = {}
    for i, name in enumerate(names):
        mine = rows[i::len(names)] + controls
        view, ids = R.reader_view('idle', mine, lambda r: dict(section=r['section'], question=r['question'],
            answer=[[n, s] for n, s in enumerate(answer_sentences(r['answer']), 1)]))
        by_id = {r['id']: r for r in mine}
        key = {k: dict(id=v, kind=by_id[v].get('kind'), words=[len(s.split()) for s in answer_sentences(by_id[v]['answer'])])
               for k, v in ids.items()}
        result[name] = ({'BRIEF.md': lf(DOCS / 'AQUINAS_READER_BRIEF_IDLE.md'), 'records.jsonl': dump(view), 'source.txt': source}, key)
    return result


def idle_marks(work, keys):
    """keys: folder name -> its key. Returns the share of idle words by record, and the folders whose reader missed the controls."""
    shares, missed = {}, []
    for name, key in keys.items():
        controls = []
        for r in rows_for(work / name / 'idle.jsonl', key, ('id', 'idle')):
            need(isinstance(r['idle'], list) and all(isinstance(x, dict) and set(x) == {'sentence', 'code'} and
                 isinstance(x['code'], str) and x['code'] in IDLE for x in r['idle']), f'{name}: malformed row {r["id"]}')
            share, known = R.idle_share(key[r['id']]['words'], [x['sentence'] for x in r['idle']]), key[r['id']]
            if known['kind']:
                controls.append((known['kind'], R.padded(share)))
            else:
                shares[known['id']] = share
        if not R.idle_reading_counts(controls):
            missed.append(name)
    return shares, missed


def early(work):
    """Amendment 8, section 6. It can stop the work, but it never passes anything."""
    out, data = work / 'e-a08', (work / 'accepted' / 'a-08.jsonl').read_bytes()
    keyfile = work / 'keys' / 'e-a08.json'
    if not (out / 'verdicts.jsonl').exists() and not (work / 'i-a08' / 'idle.jsonl').exists():
        view, ids = R.reader_view('early', load(work / 'accepted' / 'a-08.jsonl'), visible)
        for name, value in {'BRIEF.md': lf(DOCS / 'AQUINAS_READER_BRIEF_FIDELITY.md'), 'sample.jsonl': dump(view),
                            'source.txt': (work / 'p08' / 'source.txt').read_bytes()}.items():
            put(out / name, value)
        (files, idle_key), = idle_folders(load(work / 'accepted' / 'a-08.jsonl'), ['i-a08'], (work / 'p08' / 'source.txt').read_bytes()).values()
        for name, value in files.items():
            put(work / 'i-a08' / name, value)
        put(keyfile, json.dumps(dict(sha256=sha(data), ids=ids, idle=idle_key), indent=1))
        return None
    key = json.loads(keyfile.read_bytes())
    need(key['sha256'] == sha(data), 'e-a08 was read with other records; move it first')
    rows = rows_for(out / 'verdicts.jsonl', key['ids'], VERDICT)
    need(all(good_verdict(r) and 'WORDS' not in r['codes'] for r in rows), 'e-a08: malformed or contradictory verdict')
    failed = sum(r['verdict'] == 'FAIL' for r in rows)
    shares, missed = idle_marks(work, {'i-a08': key['idle']})
    padded = sorted(i for i, share in shares.items() if R.padded(share))
    return dict(read=len(rows), failed=failed, padded=len(padded), padded_ids=padded, idle_reading_counts=not missed,
                action=R.early_action(failed, len(padded), not missed))


def readers(work):
    arms = {arm: {(int(r['section']), r['number']): r for r in accepted(work, arm)} for arm in R.ARMS}
    for s in SECTIONS:
        need(json.loads((work / 'keys' / f'pair-{s:02}.json').read_bytes()) == pair_hashes(work, s),
             f'(b2) section {s:02} was made from other (a) records')
    need(form_check(work / 'w01')[0] == 0, 'the worked setting does not pass its form check')
    folders, keys = {}, {}
    for name, (section, numbers) in parts().items():
        for kind, group in (('aq', ('a', 'b2')), ('as', ('b',))):
            files, pairs = {}, {}
            view, key = R.reader_view('fidelity', [arms[arm][section, n] for n in numbers for arm in group], visible)
            if kind == 'aq':
                pairs = {R.reader_name('pair', R.record_id('a', section, n)):
                         [R.reader_name('fidelity', R.record_id(arm, section, n)) for arm in group] for n in numbers}
                of = {i: p for p, ids in pairs.items() for i in ids}
                view = sorted((dict(r, pair=of[r['id']], plain=key[r['id']].startswith('b2-')) for r in view),
                              key=lambda r: (r['pair'], r['id']))
                files = {'source_plain.txt': (work / f'r{section:02}' / 'source.txt').read_bytes(),
                         'glossary.json': lf(HERE / 'glossary_b2_v1.json')}
            folders[f'g-{kind}-{name}'] = {**files, 'source.txt': (work / f'{FOLDER[group[0]]}{section:02}' / 'source.txt').read_bytes(),
                                           'BRIEF.md': lf(DOCS / 'AQUINAS_READER_BRIEF_FIDELITY.md'), 'sample.jsonl': dump(view)}
            keys[f'g-{kind}-{name}'] = dict(ids=key, pairs=pairs)
    both = b''.join((work / f'{FOLDER[arm]}{SECTIONS[0]:02}' / 'source.txt').read_bytes() for arm in ('a', 'b'))
    for name, (files, key) in idle_folders([r for arm in ('a', 'b') for r in arms[arm].values()], IDLE_FOLDERS, both).items():
        folders[name], keys[name] = files, key
    rows, letters = worked(work)
    view, key = R.reader_view('worked', rows, lambda r: dict(text=R.worked_turns(r, letters[r['id']])['user'].replace(
        '\n\nWhat is the best thing to do?\n', '\n\n')))
    folders['h-w01'] = {'records.jsonl': dump(view), 'BRIEF.md': QUESTION.encode()}
    keys['h-w01'] = {k: dict(id=v, letter=letters[v]) for k, v in key.items()}
    # Names do not depend on the words, so an old reading must never meet new records.
    for name, files in folders.items():
        same = all((work / name / f).exists() and (work / name / f).read_bytes() == data for f, data in files.items())
        need(same or not any((work / name / f).exists() for f in READ), f'{name} was read with other contents; move it first')
    for name, files in folders.items():
        for f, data in files.items():
            put(work / name / f, data)
        put(work / 'keys' / f'{name}.json', json.dumps(keys[name], indent=1))
    put(work / 'keys' / 'read.json', json.dumps(hashes(work), indent=1))


def worked(work):
    rows = [dict(r, id=R.worked_id(1, r['number'])) for r in load(work / 'w01' / 'records.jsonl')]
    return rows, R.worked_letters(rows, calibration=True)


def hashes(work):
    names = [f'accepted/{arm}-{s:02}.jsonl' for arm in R.ARMS for s in SECTIONS] + ['w01/records.jsonl']
    return {n: sha((work / n).read_bytes()) for n in names}


def verdicts(work):
    """Attach every reader's verdict; return records by arm, extras, and pairs with real ids."""
    by_id, extras, pairs = {r['id']: r for arm in R.ARMS for r in accepted(work, arm)}, [], {}
    for name in (f'g-{kind}-{part}' for part in parts() for kind in ('aq', 'as')):
        key = json.loads((work / 'keys' / f'{name}.json').read_bytes())
        for r in rows_for(work / name / 'verdicts.jsonl', key['ids'], VERDICT):
            need(good_verdict(r), f'{name}: malformed or contradictory verdict {r["id"]}')
            need('WORDS' not in r['codes'] or key['ids'][r['id']].startswith('b2-'), f'{name}: WORDS is only for plain records')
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
            for k, v in R.calibration_free(found).items()}
    return found, free


def worked_differences(work):
    key = json.loads((work / 'keys' / 'h-w01.json').read_bytes())
    rows = rows_for(work / 'h-w01' / 'answers.jsonl', key, ('id', 'answer'))
    need(all(text_list(r['answer'], set('ABCD')) and len(r['answer']) in (1, 2) for r in rows), 'h-w01: malformed answer')
    return [dict(id=key[r['id']]['id'], key=key[r['id']]['letter'], answer=r['answer']) for r in rows
            if r['answer'] != [key[r['id']]['letter']]]


def report(work, measure, run=6, repeated=()):
    need(json.loads((work / 'keys' / 'read.json').read_bytes()) == hashes(work), 'records changed after the readers got them')
    found, free = links(work, run)
    by_section = {arm: {f'{s:02}': {c: [measure(dict(user=r['question'], assistant=r['answer'])) for r in accepted(work, arm)
                                        if r['component'] == c and r['section'] == f'{s:02}'] for c in ('qa', 'cn')} for s in SECTIONS} for arm in R.ARMS}
    tokens = {arm: {c: [r for by in found_in.values() for r in by[c]] for c in ('qa', 'cn')} for arm, found_in in by_section.items()}
    setting, letters = worked(work)
    longest = max([r['total'] for by in tokens.values() for rows in by.values() for r in rows] +
                  [measure(R.worked_turns(r, letters[r['id']]))['total'] for r in setting])
    need(longest <= 768, 'a record is over 768 tokens')
    records, extras, pairs = verdicts(work)
    joined = R.join_fidelity([r for rows in records.values() for r in rows], extras, pairs)
    shares, missed = idle_marks(work, {n: json.loads((work / 'keys' / f'{n}.json').read_bytes()) for n in IDLE_FOLDERS})
    padded = sorted(i for i, share in shares.items() if R.padded(share))
    wrong = worked_differences(work)
    linked = {i for pair in found['b'] for i in pair}
    plain = {c: [r['id'] for r in records['b'] if r['section'] == '08' and r['component'] == c
                 and not r['case'] and r['id'] not in linked] for c in ('qa', 'cn')}
    result = R.calibration_verdict(records, padded, len(wrong), len(plain['qa']), len(plain['cn']), extras=extras, pairs=pairs)
    for f in result['failed_checks']:
        if f['check'] in ('fidelity', 'worked') and f['arm'] in repeated:  # amendment 9: a second failure stops
            f['remedy'] = 'STOP_FOR_AMENDMENT'
    short = sorted({k.split('/')[0] for k, v in free.items() if not v['passes']})
    failed = result['failed_checks'] + [dict(check='near_copies', arm=t, remedy=LINK_REMEDY[run]) for t in short]
    if missed:  # the padding shares mean nothing yet
        failed = [f for f in failed if f['check'] != 'padding'] + [
            dict(check='idle_reading', arm=name, remedy='FRESH_IDLE_READER_ONCE_OR_STOP') for name in missed]
    targets = R.token_targets({c: tokens['a'][c] for c in ('qa', 'cn')})
    by_hand = ['A reader must still say whether at least 3 Q&A and 1 connecting astronomy 08 records without a case are distinct (amendment 9).'] if \
        len(plain['qa']) >= 3 and len(plain['cn']) >= 1 else []
    return dict(passes=not failed and not by_hand, failed=failed, by_hand=by_hand, arms=result['arms'], sha256=hashes(work),
                uses={arm: {c: R.use_counts([r for r in rows if r['component'] == c]) for c in ('qa', 'cn')} for arm, rows in records.items()},
                forms=R.form_mix(records), near=[run, NEAR[run]], links={arm: len(v) for arm, v in found.items()}, free=free,
                linked_pairs={t: R.calibration_link_sample([p for arm in (('a', 'b2') if t == 'aquinas' else ('b',)) for p in found[arm]]) for t in short if run == 6},
                padded=padded, idle_readers_who_missed_the_controls=missed,
                away_from_a={f'{arm}-{s}-{c}': R.target_shares(by_section[arm][s][c], R.token_targets(by_section['a'][s])[c])
                             for arm in ('b', 'b2') for s in by_section[arm] for c in ('qa', 'cn')},
                pooled_means_of_a=targets, projected=R.calibration_token_totals(targets, PLANNING), longest=longest,
                means={arm: {c: {k: statistics.mean(r[k] for r in rows) for k in ('total', 'scored', 'user')} for c, rows in by.items()}
                       for arm, by in tokens.items()},
                astronomy_08_without_cases=plain, worked_differs=wrong,
                failures=[{k: r.get(k) for k in ('id', 'verdict', 'codes', 'why', 'pair_difference')} for r in joined if r['verdict'] == 'FAIL'],
                extras=[e for e in extras if e['extra']],
                incidents_replaced=[r for arm in R.ARMS for r in settled(work, arm).values() if r['level'] in ('E3', 'E4')])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('accept', 'flags', 'settle', 'early', 'readers', 'links', 'report'))
    p.add_argument('work', type=Path)
    p.add_argument('arm', nargs='?', choices=R.ARMS)
    p.add_argument('section', nargs='?', type=int, choices=SECTIONS)
    p.add_argument('--repairs', type=int, choices=(0, 1, 2), default=0, help='cap-repair rounds already done for this batch')
    p.add_argument('--rewritten', action='store_true')
    p.add_argument('--run', type=int, choices=NEAR, default=6)
    p.add_argument('--repeated', action='append', choices=(*R.ARMS, 'worked'), default=[])
    p.add_argument('--tokenizer', type=Path)
    a = p.parse_args()
    if a.mode in ('accept', 'flags', 'settle') and a.arm is None or a.mode == 'accept' and a.section is None or a.mode == 'report' and a.tokenizer is None:
        p.error('this mode needs more arguments')
    if a.mode == 'accept':
        return int(not accept(a.work, a.arm, a.section, a.repairs, a.rewritten))
    if a.mode in ('flags', 'settle'):
        globals()[a.mode](a.work, a.arm)
    elif a.mode == 'early':
        print(json.dumps(early(a.work) or 'folders e-a08 and i-a08 are ready for their readers'))
    elif a.mode == 'readers':
        readers(a.work)
    elif a.mode == 'links':
        found, free = links(a.work, a.run)
        print(json.dumps(dict(links={k: len(v) for k, v in found.items()}, free=free), indent=1))
    else:
        from transformers import AutoTokenizer
        from .openbook_inputs import checked
        from .source_records import TOKENIZER, measured
        for name, digest in TOKENIZER.items():
            checked(a.tokenizer / name, digest)
        tokenizer = AutoTokenizer.from_pretrained(a.tokenizer, local_files_only=True)
        result = report(a.work, lambda row: measured(tokenizer, row), a.run, a.repeated)
        put(a.work / 'report.json', json.dumps(result, indent=1, ensure_ascii=False) + '\n')
        print(json.dumps({k: result[k] for k in ('passes', 'failed', 'by_hand', 'arms', 'free', 'away_from_a', 'projected')}, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
