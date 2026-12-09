"""Amendment 10: the pilot and round 3 of the calibration, read in stages. Offline; rules live in writer_rules.

python -m exploratory.aquinas_concept.calibration10 MODE WORK STAGE [--carried REPORT] [--tokenizer FOLDER]

  readers   fidelity folders g-*, and idle-sentence folders i-1 and i-2 for the arms read for padding
  confirm   folder c-STAGE-aq, c-STAGE-as, or c-STAGE-pl for each arm: every record a first reader failed,
            mixed with as many that it passed, under new names
  report    the counts and the verdict of the stage (needs --tokenizer; plain also needs --carried)

STAGE is one of
  pilot   section 05, (a) and (b), both read for padding. Not a calibration attempt; the records are thrown away.
  first   sections 08 and 09, (a) and (b), only (b) read for padding. (a) is read alone, without partners.
  plain   sections 08 and 09, (b2), read beside the (a) records that passed. Only after first has passed.

WORK holds accepted/, keys/, and the writers' folders, as `calibration accept` makes them.
A failure counts only if the second reader also fails it. A plain partner's failure that its
original shares, with a code in common, is reported but not counted. Nothing is repaired by guessing.
"""
import argparse
import json
import math
import statistics
from pathlib import Path

from . import writer_rules as R
from .calibration import (FOLDER, NEAR, PLANNING, READ, VERDICT, good_verdict, idle_folders, idle_marks, need, put, rows_for, visible)
from .openbook_inputs import sha
from .register import dump, load
from .writer_folders import DOCS, HERE, lf

STAGES = dict(pilot=dict(sections=(5,), arms=('a', 'b'), idle=('a', 'b'), limits=dict(fidelity=2, padding=6)),
              first=dict(sections=R.CALIBRATION, arms=('a', 'b'), idle=('b',), limits=None),
              plain=dict(sections=R.CALIBRATION, arms=('b2',), idle=(), limits=None))
KIND = dict(a='aq', b='as', b2='pl')
IDLE_FOLDERS = ('i-1', 'i-2')
CARRIED = 'carried from round 2 (amendment 10): the worked setting and the padding of (a)'


def accepted(work, arm, sections):
    return [r for s in sections for r in load(work / 'accepted' / f'{arm}-{s:02}.jsonl')]


def halves(numbers, per):
    """No reader gets more than 100 records."""
    n = math.ceil(len(numbers) * per / 100)
    size = math.ceil(len(numbers) / n)
    return [numbers[i:i+size] for i in range(0, len(numbers), size)]


def names(stage):
    """Folder name -> (arm, section, numbers) for the first readers of a stage."""
    out = {}
    for arm in STAGES[stage]['arms']:
        for s in STAGES[stage]['sections']:
            parts = halves(list(R.record_numbers(s)), 2 if arm == 'b2' else 1)
            for letter, numbers in zip('xy' if len(parts) > 1 else [''], parts):
                out[f'g-{KIND[arm]}-{s:02}{letter}'] = (arm, s, numbers)
    return out


def files_for(work, arm, section, rows, kind):
    """A fidelity folder: its files and key. (b2) records sit beside their (a) originals, as pairs."""
    if arm != 'b2':
        view, key = R.reader_view(kind, rows, visible)
        return {'source.txt': (work / f'{FOLDER[arm]}{section:02}' / 'source.txt').read_bytes(),
                'BRIEF.md': lf(DOCS / 'AQUINAS_READER_BRIEF_FIDELITY.md'), 'sample.jsonl': dump(view)}, dict(ids=key, pairs={})
    view, key = R.reader_view(kind, rows, visible)
    back = {v: k for k, v in key.items()}
    pairs = {R.reader_name(kind + '-pair', r['id']): [back[r['id']], back[R.record_id('b2', int(r['section']), r['number'])]]
             for r in rows if r['arm'] == 'a'}
    of = {i: p for p, ids in pairs.items() for i in ids}
    view = sorted((dict(r, pair=of[r['id']], plain=key[r['id']].startswith('b2-')) for r in view), key=lambda r: (r['pair'], r['id']))
    return {'source.txt': (work / f'p{section:02}' / 'source.txt').read_bytes(),
            'source_plain.txt': (work / f'r{section:02}' / 'source.txt').read_bytes(),
            'glossary.json': lf(HERE / 'glossary_b2_v1.json'),
            'BRIEF.md': lf(DOCS / 'AQUINAS_READER_BRIEF_FIDELITY.md'), 'sample.jsonl': dump(view)}, dict(ids=key, pairs=pairs)


def inputs(work, stage):
    arms = [*STAGES[stage]['arms'], *(('a',) if stage == 'plain' else ())]
    return {f'accepted/{arm}-{s:02}.jsonl': sha((work / 'accepted' / f'{arm}-{s:02}.jsonl').read_bytes())
            for arm in arms for s in STAGES[stage]['sections']}


def same_source(work, letter, sections):
    """Every source.txt holds all 12 sections, so a folder for several sections needs only one copy."""
    data = {(work / f'{letter}{s:02}' / 'source.txt').read_bytes() for s in sections}
    need(len(data) == 1, f'the {letter} folders of one text have different sources')


def first_files(work, stage):
    """Hashes of the first readers' files, so that a second reading is never scored against another first reading."""
    return {f'{name}/{f}': sha((work / name / f).read_bytes()) for name in names(stage) for f in ('verdicts.jsonl', 'extras.jsonl')
            if (work / name / f).exists()}


def write(work, folders, keys):
    # Names do not depend on the words, so an old reading must never meet new records.
    for name, files in folders.items():
        same = all((work / name / f).exists() and (work / name / f).read_bytes() == data for f, data in files.items())
        need(same or not any((work / name / f).exists() for f in READ), f'{name} was read with other contents; move it first')
    for name, files in folders.items():
        for f, data in files.items():
            put(work / name / f, data)
        put(work / 'keys' / f'{name}.json', json.dumps(keys[name], indent=1))


def readers(work, stage):
    cfg = STAGES[stage]
    if stage == 'plain':
        for s in cfg['sections']:
            need(json.loads((work / 'keys' / f'pair-{s:02}.json').read_bytes()) ==
                 [sha((work / 'accepted' / f'{arm}-{s:02}.jsonl').read_bytes()) for arm in ('a', 'b2')],
                 f'(b2) section {s:02} was made from other (a) records')
    by = {arm: {(int(r['section']), r['number']): r for r in accepted(work, arm, cfg['sections'])}
          for arm in {*cfg['arms'], 'a'} if (work / 'accepted' / f'{arm}-{cfg["sections"][0]:02}.jsonl').exists()}
    folders, keys = {}, {}
    for name, (arm, s, numbers) in names(stage).items():
        group = ('a', 'b2') if arm == 'b2' else (arm,)
        folders[name], keys[name] = files_for(work, arm, s, [by[g][s, n] for n in numbers for g in group], 'fidelity')
    if cfg['idle']:
        for arm in cfg['idle']:
            same_source(work, FOLDER[arm], cfg['sections'])
        source = b''.join((work / f'{FOLDER[arm]}{cfg["sections"][0]:02}' / 'source.txt').read_bytes() for arm in cfg['idle'])
        for name, (files, key) in idle_folders([r for arm in cfg['idle'] for r in by[arm].values()], IDLE_FOLDERS, source).items():
            folders[name], keys[name] = files, key
    write(work, folders, keys)
    put(work / 'keys' / f'read-{stage}.json', json.dumps(inputs(work, stage), indent=1))
    print(json.dumps({name: len(keys[name].get('ids', keys[name])) for name in folders}))


def reading(work, names_):
    """Verdicts of the named folders, joined: id -> row, with the pairs and extras by real ids."""
    rows, extras, pairs = [], [], {}
    for name in names_:
        key = json.loads((work / 'keys' / f'{name}.json').read_bytes())
        for r in rows_for(work / name / 'verdicts.jsonl', key['ids'], VERDICT):
            need(good_verdict(r), f'{name}: malformed or contradictory verdict {r["id"]}')
            need('WORDS' not in r['codes'] or key['ids'][r['id']].startswith('b2-'), f'{name}: WORDS is only for plain records')
            real = key['ids'][r['id']]
            rows.append(dict(r, id=real, arm=real.split('-')[0]))
        if key['pairs']:
            pairs.update({p: [key['ids'][i] for i in ids] for p, ids in key['pairs'].items()})
            for e in rows_for(work / name / 'extras.jsonl', key['pairs'], ('pair', 'extra')):
                need(isinstance(e['extra'], list) and all(isinstance(x, dict) and set(x) == {'id', 'claim'} and
                     x['id'] in key['pairs'][e['pair']] for x in e['extra']), f'{name}: malformed extra {e["pair"]}')
                extras.append(dict(e, extra=[dict(x, id=key['ids'][x['id']]) for x in e['extra']]))
    joined = R.join_fidelity(rows, extras, pairs) if pairs else rows
    return {r['id']: r for r in joined}, extras, pairs


def first_reading(work, stage):
    return reading(work, names(stage))


def to_confirm(work, stage):
    """Per text, the ids whose verdict counts unless the second reader disagrees, and as many passed ones."""
    rows, extras, pairs = first_reading(work, stage)
    inherited = R.inherited_failures(rows, pairs)
    out = {}
    for arm in STAGES[stage]['arms']:
        failed = sorted(i for i, r in rows.items() if r['arm'] == arm and r['verdict'] == 'FAIL' and i not in inherited)
        passed = sorted((i for i, r in rows.items() if r['arm'] == arm and r['verdict'] == 'PASS'),
                        key=lambda i: (R.digest('amendment10-confirm|' + i), i))
        if failed:
            out[arm] = dict(failed=failed, controls=passed[:len(failed)])
    return out


def confirm(work, stage):
    """Second readers. They get the same brief and files as the first; nothing tells them which records were failed."""
    need((work / 'keys' / f'read-{stage}.json').exists() and
         json.loads((work / 'keys' / f'read-{stage}.json').read_bytes()) == inputs(work, stage), 'records changed after the readers got them')
    folders, keys = {}, {}
    for arm, chosen in to_confirm(work, stage).items():
        ids = chosen['failed'] + chosen['controls']
        by = {r['id']: r for s in STAGES[stage]['sections'] for g in (('a', 'b2') if arm == 'b2' else (arm,))
              for r in load(work / 'accepted' / f'{g}-{s:02}.jsonl')}
        rows = [by[i] for i in ids]
        if arm == 'b2':
            rows = [by[R.record_id('a', int(r['section']), r['number'])] for r in rows] + rows
        sections = sorted({int(r['section']) for r in rows})
        for letter in (('p', 'r') if arm == 'b2' else (FOLDER[arm],)):
            same_source(work, letter, sections)
        files, key = files_for(work, arm, sections[0], rows, f'confirm-{stage}')
        name = f'c-{stage}-{KIND[arm]}'
        folders[name], keys[name] = files, dict(key, chosen=chosen, inputs=inputs(work, stage), first=first_files(work, stage))
    write(work, folders, keys)
    print(json.dumps({name: len(k['ids']) for name, k in keys.items()}) if keys else 'no failures to confirm')


def confirmed(work, stage):
    """Ids failed by both readers. A text with no failures needs no second reader."""
    out, controls_failed = set(), {}
    for arm in STAGES[stage]['arms']:
        name = f'c-{stage}-{KIND[arm]}'
        keyfile = work / 'keys' / f'{name}.json'
        if arm not in to_confirm(work, stage):
            continue
        need(keyfile.exists(), f'{name} has not been made; run confirm first')
        key = json.loads(keyfile.read_bytes())
        need(key['chosen'] == to_confirm(work, stage)[arm] and key['inputs'] == inputs(work, stage) and
             key['first'] == first_files(work, stage), f'{name} was made from other records or another first reading')
        rows, _, pairs = reading(work, [name])
        inherited = R.inherited_failures(rows, pairs)  # a fault the second reader also finds in the original is not the partner's
        failed = {i for i in rows if rows[i]['verdict'] == 'FAIL' and i not in inherited}
        out |= failed & set(key['chosen']['failed'])
        controls_failed[arm] = dict(failed=len(failed & set(key['chosen']['controls'])), total=len(key['chosen']['controls']))
    return out, controls_failed


def report(work, stage, measure, carried=None, run=6):
    cfg = STAGES[stage]
    need((work / 'keys' / f'read-{stage}.json').exists(), f'no readers were made for {stage}')
    need(json.loads((work / 'keys' / f'read-{stage}.json').read_bytes()) == inputs(work, stage), 'records changed after the readers got them')
    rows, extras, pairs = first_reading(work, stage)
    inherited = R.inherited_failures(rows, pairs)
    agreed, controls_failed = confirmed(work, stage)
    records = {arm: [dict(r, **{k: rows[r['id']][k] for k in ('verdict', 'codes', 'notes', 'why')})
                     for r in accepted(work, arm, cfg['sections'])] for arm in cfg['arms']}
    if stage == 'plain':
        records['a'] = [dict(r, **{k: rows[r['id']][k] for k in ('verdict', 'codes', 'notes', 'why')})
                        for r in accepted(work, 'a', cfg['sections'])]
    shares, missed = ({}, [])
    if cfg['idle']:
        shares, missed = idle_marks(work, {n: json.loads((work / 'keys' / f'{n}.json').read_bytes()) for n in IDLE_FOLDERS})
    padded = sorted(i for i, share in shares.items() if R.padded(share))
    size = sum(R.QA[s] + R.CN[s] for s in cfg['sections'])
    worked = 0
    if stage == 'plain':
        need(carried is not None, 'the plain stage needs the round 2 report for the worked setting')
        worked = len(carried['report']['worked_differs'])
    result = R.calibration_verdict(records, padded, worked, repeated=stage != 'pilot', extras=extras, pairs=pairs,
                                   confirmed=agreed, padding_arms=cfg['idle'], size=size, limits=cfg['limits'])
    # Only the counted arms of the stage decide; (a) in the plain stage is there for its pairs alone.
    failed = [f for f in result['failed_checks'] if f['arm'] in (*cfg['arms'], 'worked')]
    if missed:
        failed = [f for f in failed if f['check'] != 'padding'] + [
            dict(check='idle_reading', arm=name, remedy='FRESH_IDLE_READER_ONCE_OR_STOP') for name in missed]
    links, free = {}, {}
    if stage != 'pilot':
        text, arms = ('astronomy', ('b',)) if stage == 'first' else ('aquinas', ('a', 'b2'))
        found = {arm: R.arm_links(records[arm], run, NEAR[run]) if arm in arms else [] for arm in R.ARMS}
        links = {arm: len(found[arm]) for arm in arms}
        free = {'/'.join(k): dict(free=len(v['numbers']), passes=v['passes']) for k, v in R.calibration_free(found).items() if k[0] == text}
        if not all(v['passes'] for v in free.values()):
            failed.append(dict(check='near_copies', arm=text, remedy='STOP_FOR_AMENDMENT'))
    tokens = {arm: {c: [measure(dict(user=r['question'], assistant=r['answer'])) for r in rs if r['component'] == c] for c in ('qa', 'cn')}
              for arm, rs in records.items()}
    longest = max(t['total'] for by in tokens.values() for ts in by.values() for t in ts)
    means = {arm: {c: {k: statistics.mean(t[k] for t in ts) for k in ('total', 'scored', 'user')} for c, ts in by.items()}
             for arm, by in tokens.items()}
    sizes = {}
    if 'a' in tokens:
        targets = R.token_targets(tokens['a'])
        sizes = dict(pooled_means_of_a=targets, projected=R.calibration_token_totals(targets, PLANNING),
                     away_from_a={f'{arm}-{c}': R.target_shares(tokens[arm][c], targets[c]) for arm in tokens if arm != 'a' for c in ('qa', 'cn')})
    if longest > 768:
        failed.append(dict(check='tokens', arm='any', remedy='STOP_FOR_AMENDMENT'))
    counted = cfg['arms']
    out = dict(stage=stage, passes=not failed, failed=failed, limits=result['limits'], size=size,
               arms={a: result['arms'][a] for a in counted}, padded=padded, idle_readers_who_missed_the_controls=missed,
               second_reader_failed_controls=controls_failed, links=links, free=free, longest=longest, means=means, **sizes,
               sha256=inputs(work, stage),
               failures=[{k: r.get(k) for k in ('id', 'verdict', 'codes', 'why', 'pair_difference')} |
                         dict(confirmed=r['id'] in agreed, inherited=r['id'] in inherited)
                         for i, r in sorted(rows.items()) if r['verdict'] == 'FAIL' and r['arm'] in counted])
    if stage == 'plain':
        out['carried'] = dict(note=CARRIED, sha256=carried['sha256'], worked_differs=worked,
                              padding_a=carried['report']['arms']['a']['padding'])
    if stage == 'pilot':
        out['action'] = 'GO_TO_ROUND_3' if out['passes'] else 'STOP_AND_ASK_CHRIS'
    else:
        out['action'] = 'PASS' if out['passes'] else 'STOP_AND_ASK_CHRIS'
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('readers', 'confirm', 'report'))
    p.add_argument('work', type=Path)
    p.add_argument('stage', choices=STAGES)
    p.add_argument('--carried', type=Path, help='the round 2 report.json, for the plain stage')
    p.add_argument('--tokenizer', type=Path)
    a = p.parse_args()
    if a.mode == 'report' and (a.tokenizer is None or a.stage == 'plain' and a.carried is None):
        p.error('report needs --tokenizer, and the plain stage also --carried')
    if a.mode == 'readers':
        readers(a.work, a.stage)
    elif a.mode == 'confirm':
        confirm(a.work, a.stage)
    else:
        from transformers import AutoTokenizer
        from .openbook_inputs import checked
        from .source_records import TOKENIZER, measured
        for name, digest in TOKENIZER.items():
            checked(a.tokenizer / name, digest)
        tokenizer = AutoTokenizer.from_pretrained(a.tokenizer, local_files_only=True)
        carried = None
        if a.carried:
            data = a.carried.read_bytes()
            carried = dict(sha256=sha(data), report=json.loads(data))
        result = report(a.work, a.stage, lambda row: measured(tokenizer, row), carried)
        put(a.work / f'report-{a.stage}.json', json.dumps(result, indent=1, ensure_ascii=False) + '\n')
        print(json.dumps({k: result[k] for k in ('stage', 'action', 'failed', 'arms', 'limits')}, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
