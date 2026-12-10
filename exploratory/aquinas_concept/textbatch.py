"""Amendment 11: read a sample of the finished training text once, then repair what fails. Offline.

python -m exploratory.aquinas_concept.textbatch MODE WORK

  readers        fidelity folders t-pl-N (each (a) record beside its (b2) partner) and t-as-N ((b) alone),
                 22 sampled records of every section and arm, no more than 100 records to a reader
  report         the failure counts, the serious ones, and the records to repair (report-texts.json)
  recheck        folders k-pl and k-as: only the repaired records, read again by a fresh reader
  recheck-report the failure counts after repair (report-recheck.json)
  worked         folder h-worked: 8 sampled records of every worked setting w02 to w16, no key and no reason
  worked-report  the worked answers that differ from the key (report-worked.json)

WORK holds accepted/, keys/, and the writers' folders p01 to p12, q01 to q12, r01 to r12, and w02 to w16,
as `calibration accept` makes them. Nothing is repaired by this program; it lists, and the writers repair.
"""
import argparse
import json
from pathlib import Path

from . import writer_check as C
from . import writer_rules as R
from .calibration import FOLDER, QUESTION, need, put, rows_for, text_list
from .calibration10 import files_for, reading, same_source, write
from .openbook_inputs import sha
from .register import dump, load

SECTIONS = tuple(R.QA)
SERIOUS = {'REVERSES', 'ADDS'}  # a reversed conclusion, or a claim the source does not make
SERIOUS_LIMIT = .02
PER_READER = 100
WORKED = range(2, 17)
WORKED_SAMPLE = 8
WORKED_LIMIT = 4  # of 120, the rate of amendment 5's 2 of 56


def text(arm):
    return 'astronomy' if arm == 'b' else 'aquinas'


def sample(arm, section):
    return R.fidelity_numbers(text(arm), section)


def names():
    """Folder name -> (arm, sections). (b2) folders hold pairs, so they take half as many sections."""
    out = {}
    for arm, kind, per in (('b2', 'pl', 2), ('b', 'as', 1)):
        size = PER_READER // (22 * per)
        for i in range(0, len(SECTIONS), size):
            out[f't-{kind}-{i // size + 1}'] = (arm, SECTIONS[i:i + size])
    return out


def accepted(work, arm, section):
    return {r['number']: r for r in load(work / 'accepted' / f'{arm}-{section:02}.jsonl')}


def inputs(work):
    return {f'accepted/{arm}-{s:02}.jsonl': sha((work / 'accepted' / f'{arm}-{s:02}.jsonl').read_bytes())
            for arm in R.ARMS for s in SECTIONS}


def record_hashes(work):
    """Every accepted record's hash, so a recheck can tell which records the writers changed."""
    return {r['id']: R.digest(json.dumps(r, sort_keys=True, ensure_ascii=False))
            for arm in R.ARMS for s in SECTIONS for r in accepted(work, arm, s).values()}


def folder_rows(work, arm, sections, chosen=None):
    rows = []
    for s in sections:
        group = ('a', 'b2') if arm == 'b2' else (arm,)
        by = {g: accepted(work, g, s) for g in group}
        numbers = sample(arm, s) if chosen is None else sorted(n for sec, n in chosen if sec == s)
        rows += [by[g][n] for n in numbers for g in group]
    return rows


def check_sources(work, arm, sections):
    for letter in (('p', 'r') if arm == 'b2' else (FOLDER[arm],)):
        same_source(work, letter, sections)


def readers(work):
    for s in SECTIONS:
        need(json.loads((work / 'keys' / f'pair-{s:02}.json').read_bytes()) ==
             [sha((work / 'accepted' / f'{arm}-{s:02}.jsonl').read_bytes()) for arm in ('a', 'b2')],
             f'(b2) section {s:02} was made from other (a) records')
    folders, keys = {}, {}
    for name, (arm, sections) in names().items():
        check_sources(work, arm, sections)
        folders[name], keys[name] = files_for(work, arm, sections[0], folder_rows(work, arm, sections), 'fidelity')
    write(work, folders, keys)
    put(work / 'keys' / 'read-texts.json', json.dumps(inputs(work), indent=1))
    print(json.dumps({name: len(k['ids']) for name, k in keys.items()}))


def serious_own(row, rows, inherited):
    """Serious codes that are the record's own. An inherited plain failure still owns any serious code its original lacks."""
    codes = set(row['codes']) & SERIOUS
    if row['id'] in inherited:
        codes -= set(rows[row['id'].replace('b2-', 'a-', 1)]['codes'])
    return codes


def counts(rows, pairs, arms, stop=True):
    """Per arm: records read, failures, failures of its own, and serious failures of its own."""
    inherited = R.inherited_failures(rows, pairs)
    out = {}
    for arm in arms:
        mine = [r for r in rows.values() if r['arm'] == arm]
        failed = [r for r in mine if r['verdict'] == 'FAIL']
        own = [r for r in failed if r['id'] not in inherited]
        serious = [r for r in failed if serious_own(r, rows, inherited)]
        out[arm] = dict(read=len(mine), failed=len(failed), own=len(own), inherited=len(failed) - len(own), serious=len(serious))
        if stop:
            out[arm]['stop'] = len(serious) > SERIOUS_LIMIT * len(mine)
    return out, inherited


def report(work):
    need((work / 'keys' / 'read-texts.json').exists(), 'no readers were made')
    need(json.loads((work / 'keys' / 'read-texts.json').read_bytes()) == inputs(work), 'records changed after the readers got them')
    rows, extras, pairs = reading(work, names())
    arms, inherited = counts(rows, pairs, R.ARMS)
    failures = [dict(id=i, codes=r['codes'], why=r['why'], pair_difference=bool(r.get('pair_difference')), inherited=i in inherited)
                for i, r in sorted(rows.items()) if r['verdict'] == 'FAIL']
    # A failed (a) record is repaired with its partner; an inherited (b2) failure goes with it.
    repair = sorted({f['id'] for f in failures} | {f['id'].replace('a-', 'b2-', 1) for f in failures if f['id'].startswith('a-')})
    out = dict(arms=arms, stop=any(a['stop'] for a in arms.values()), failures=failures, repair=repair, sha256=inputs(work), records=record_hashes(work),
               extras=[e for e in extras if e['extra']])
    put(work / 'report-texts.json', json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    return out


def recheck(work):
    """After the writers repair and `calibration accept` takes the batches in again."""
    first = json.loads((work / 'report-texts.json').read_bytes())
    now = record_hashes(work)
    need(set(now) == set(first['records']), 'the accepted record list changed')
    changed = {i for i in now if now[i] != first['records'][i]}
    need(not changed - set(first['repair']), 'records changed that were not listed for repair: ' + ', '.join(sorted(changed - set(first['repair']))))
    # A record failed only for a pair difference (no code of its own) may stay as it is when its partner was repaired;
    # it is still read again with the pair.
    pair_only = {f['id'] for f in first['failures'] if not f['codes'] and f['pair_difference']
                 and f['id'].replace('b2-', 'a-', 1) in changed}
    unrepaired = {f['id'] for f in first['failures']} - changed - pair_only
    need(not unrepaired, 'failed records were not repaired: ' + ', '.join(sorted(unrepaired)))
    chosen = {}
    for i in first['repair']:
        arm, section, _, number = i.split('-')
        arm = 'b2' if arm in ('a', 'b2') else 'b'
        chosen.setdefault(arm, set()).add((int(section), int(number)))
    folders, keys = {}, {}
    for arm, picked in chosen.items():
        sections = sorted({s for s, _ in picked})
        check_sources(work, arm, sections)
        name = f'k-{"pl" if arm == "b2" else "as"}'
        files, key = files_for(work, arm, sections[0], folder_rows(work, arm, sections, picked), 'recheck')
        folders[name], keys[name] = files, dict(key, inputs=inputs(work), repair=first['repair'])
    write(work, folders, keys)
    print(json.dumps({name: len(k['ids']) for name, k in keys.items()}))


def recheck_report(work):
    names_ = [n for n in ('k-pl', 'k-as') if (work / 'keys' / f'{n}.json').exists()]
    need(names_, 'no recheck folders were made')
    repaired = set()
    for n in names_:
        key = json.loads((work / 'keys' / f'{n}.json').read_bytes())
        need(key['inputs'] == inputs(work), f'{n}: records changed after it was made')
        repaired |= set(key['repair'])
    rows, _, pairs = reading(work, names_)
    # An (a) record reread only beside its repaired (b2) partner is context; it is reported apart and not counted.
    context = {i: r for i, r in rows.items() if i not in repaired}
    counted = {i: r for i, r in rows.items() if i in repaired}
    arms, inherited = counts(rows, pairs, sorted({r['arm'] for r in counted.values()}), stop=False)
    for arm in arms:
        mine = [r for r in counted.values() if r['arm'] == arm]
        failed = [r for r in mine if r['verdict'] == 'FAIL']
        arms[arm].update(read=len(mine), failed=len(failed), own=len([r for r in failed if r['id'] not in inherited]))
        arms[arm].update(inherited=arms[arm]['failed'] - arms[arm]['own'],
                         serious=len([r for r in failed if serious_own(r, rows, inherited)]))
    out = dict(arms=arms, failures=[dict(id=i, codes=r['codes'], why=r['why'], inherited=i in inherited)
                                    for i, r in sorted(counted.items()) if r['verdict'] == 'FAIL'],
               context_failures=[dict(id=i, codes=r['codes'], why=r['why']) for i, r in sorted(context.items()) if r['verdict'] == 'FAIL'],
               sha256=inputs(work))
    put(work / 'report-recheck.json', json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    return out


def worked_rows(work):
    rows = []
    for n in WORKED:
        folder = work / f'w{n:02}'
        raw = load(folder / 'records.jsonl')
        errors = C.worked(raw, folder)
        need(not errors, f'w{n:02} fails its form check: ' + '; '.join(errors[:5]))
        setting = [dict(r, id=R.worked_id(n, r['number'])) for r in raw]
        rows += sorted(setting, key=lambda r: (R.digest('amendment11-worked|' + r['id']), r['id']))[:WORKED_SAMPLE]
    return rows


def worked(work):
    rows = worked_rows(work)
    letters = R.worked_letters(rows, calibration=True)
    view, key = R.reader_view('worked', rows, lambda r: dict(text=R.worked_turns(r, letters[r['id']])['user'].replace(
        '\n\nWhat is the best thing to do?\n', '\n\n')))
    hashes = {f'w{n:02}/records.jsonl': sha((work / f'w{n:02}' / 'records.jsonl').read_bytes()) for n in WORKED}
    write(work, {'h-worked': {'records.jsonl': dump(view), 'BRIEF.md': QUESTION.encode()}},
          {'h-worked': dict(ids={k: dict(id=v, letter=letters[v]) for k, v in key.items()}, inputs=hashes)})
    print(len(view), 'worked records')


def worked_report(work):
    key = json.loads((work / 'keys' / 'h-worked.json').read_bytes())
    need(key['inputs'] == {f'w{n:02}/records.jsonl': sha((work / f'w{n:02}' / 'records.jsonl').read_bytes()) for n in WORKED},
         'worked records changed after the reader got them')
    rows = rows_for(work / 'h-worked' / 'answers.jsonl', key['ids'], ('id', 'answer'))
    need(all(text_list(r['answer'], set('ABCD')) and len(r['answer']) in (1, 2) for r in rows), 'h-worked: malformed answer')
    differ = [dict(id=key['ids'][r['id']]['id'], key=key['ids'][r['id']]['letter'], answer=r['answer']) for r in rows
              if r['answer'] != [key['ids'][r['id']]['letter']]]
    out = dict(read=len(rows), differ=differ, passes=len(differ) <= WORKED_LIMIT)
    put(work / 'report-worked.json', json.dumps(out, indent=1) + '\n')
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('readers', 'report', 'recheck', 'recheck-report', 'worked', 'worked-report'))
    p.add_argument('work', type=Path)
    a = p.parse_args()
    result = dict(readers=readers, report=report, recheck=recheck, worked=worked)
    result.update({'recheck-report': recheck_report, 'worked-report': worked_report})
    out = result[a.mode](a.work)
    if isinstance(out, dict):
        print(json.dumps({k: v for k, v in out.items() if k in ('arms', 'stop', 'repair', 'read', 'differ', 'passes')}, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
