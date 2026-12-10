"""The matching table of design 8.1 for the three text arms, on the real accepted text. Offline; no model weights.

python -m exploratory.aquinas_concept.matching_table WORK --worked01 FOLDER --tokenizer FOLDER --output FILE

WORK is the folder of `calibration accept` (accepted/ and w02 to w16). FOLDER of --worked01 holds setting 01,
kept from round 2. Nothing is changed or repaired. The table is printed for the complete arms, before the
held-out draw, and for what is left to train on after it. The token counts use the trainer's own template and mask.

The neutral format dose is not built yet. It is byte-identical in the three arms, so it cannot change a
difference between them; leaving it out makes the whole-arm differences look slightly larger than they will be.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import json
from pathlib import Path
import statistics

from . import writer_check as C
from . import writer_rules as R
from .calibration import PLANNING, need, put
from .openbook_inputs import checked, sha
from .register import load
from .source_records import PRINTED_ONLY, TOKENIZER, build, measured

WORKED01 = '8e4104665e27cfa10bbeca2bc41f2dc8f02a70dfceb2ccfea122acff4d22fce6'  # C:/t/cal4/report.json
SOURCE = dict(a='aquinas', b='astronomy', b2='aquinas')
DESIGN = 360_000  # design 4.1: 250,000 scored tokens of Q&A and 110,000 of connecting restatements
RIVAL = ('RIVAL EXPLANATION FOR A NULL RESULT: too little text. Scored tokens of question-and-answer text to train on: {scored}. '
         'That is {low:.0%} to {high:.0%} of the {plan:,} guessed in amendment 11, and {least:.0%} to {most:.0%} of the {design:,} '
         'in design 4.1. If the text arms show no effect, too little text is one possible reason.')


def texts(work):
    """arm -> its 1,056 accepted records, and the hash of every file read."""
    rows, hashes = {}, {}
    for arm in R.ARMS:
        rows[arm] = []
        for s in R.QA:
            path = work / 'accepted' / f'{arm}-{s:02}.jsonl'
            hashes[path.name], batch = sha(path.read_bytes()), load(path)
            need([r['id'] for r in batch] == [R.record_id(arm, s, n) for n in R.record_numbers(s)], f'{path.name}: wrong records')
            rows[arm] += batch
    return rows, hashes


def worked(work, first):
    """The 896 worked records with their final letters, and the hash of every file read."""
    rows, hashes = [], {}
    for n in range(1, 17):
        folder = first if n == 1 else work / f'w{n:02}'
        raw = (folder / 'records.jsonl').read_bytes()
        hashes[f'w{n:02}'] = sha(raw)
        need(n > 1 or hashes['w01'] == WORKED01, 'setting 01 is not the one that passed in round 2')
        setting = load(folder / 'records.jsonl')
        errors = C.worked(setting, folder)
        need(not errors, f'w{n:02} fails its form check: ' + '; '.join(errors[:5]))
        rows += [dict(r, id=R.worked_id(n, r['number'])) for r in setting]
    letters = R.worked_letters(rows)
    return [dict(R.worked_turns(r, letters[r['id']]), id=r['id'], half=r['half'], action=r['right']) for r in rows], hashes


def links(rows, jobs):
    """Near-copies inside each arm, by the rule that the writers' checker used (six words, 0.50)."""
    if jobs == 1:
        return {arm: R.arm_links(rows[arm]) for arm in R.ARMS}
    with ProcessPoolExecutor(jobs) as pool:
        return dict(zip(R.ARMS, pool.map(R.arm_links, [rows[arm] for arm in R.ARMS])))


def gap(x, y):
    return abs(x - y) / min(x, y)


def share_off(left, right):
    """Differences as a share of the smaller, for two lists of token counts."""
    cuts = [statistics.quantiles([r['total'] for r in rows], n=10, method='inclusive') for rows in (left, right)]
    return dict({k: gap(sum(r[k] for r in left), sum(r[k] for r in right)) for k in ('total', 'scored')},
                worst_decile=max(gap(x, y) for x, y in zip(*cuts)))


def compare(tokens):
    """tokens: arm -> component -> measured rows. The limits of 8.1, with amendment 6's exception and its whole-arm limit."""
    table, errors = R.token_comparison(tokens)
    whole = {arm: {k: sum(r[k] for rows in parts.values() for r in rows) for k in ('total', 'scored')} for arm, parts in tokens.items()}
    gaps = {f'{x}/{y}': dict({c: share_off(tokens[x][c], tokens[y][c]) for c in tokens[x]},
                             whole_arm={k: gap(whole[x][k], whole[y][k]) for k in ('total', 'scored')}) for x, y in combinations(R.ARMS, 2)}
    errors += [f'{pair}/whole arm: {k} differs by more than 3% of smaller' for pair, g in gaps.items()
               for k, v in g['whole_arm'].items() if v > .03 + 1e-12]
    return dict(table=table, whole_arm=whole, differences=gaps, fails=[e for e in errors if e not in PRINTED_ONLY],
                printed_only=[e for e in errors if e in PRINTED_ONLY])


def sections_off(rows, tokens):
    """Amendment 8, section 4: each (b) and (b2) batch against the (a) batch of its section, within 3%."""
    by = {arm: {s: [tokens[arm][r['id']] for r in rows[arm] if r['section'] == f'{s:02}'] for s in R.QA} for arm in R.ARMS}
    out = {f'{arm}-{s:02}': R.target_shares(by[arm][s], R.token_targets(dict(qa=by['a'][s]))['qa']) for arm in ('b', 'b2') for s in R.QA}
    return dict(shares=out, over={k: [p for p, v in parts.items() if abs(v) > .03 + 1e-12] for k, parts in out.items()
                                  if any(abs(v) > .03 + 1e-12 for v in parts.values())})


def scored_parts(rows, count):
    """Where the scored tokens of the answers come from: the attribution label, the quoted words, and the rest."""
    out = {}
    for arm, records in rows.items():
        label = quoted = 0
        for r in records:
            label += sum(r['answer'].count(x) * count(x) for x in r['labels'])
            quoted += sum(count(q['text']) for q in r['quotes'])
        answer = sum(count(r['answer']) for r in records)
        out[arm] = dict(answer=answer, label=label, quoted=quoted, without_label=answer - label)
    return dict(arms=out, gaps_without_label={f'{x}/{y}': gap(out[x]['without_label'], out[y]['without_label']) for x, y in combinations(R.ARMS, 2)})


def rival(scored):
    low, high, plan = min(scored.values()), max(scored.values()), PLANNING['qa']['scored']
    return RIVAL.format(scored=', '.join(f'({arm}) {n:,}' for arm, n in scored.items()), low=low / plan, high=high / plan, plan=plan,
                        least=low / DESIGN, most=high / DESIGN, design=DESIGN)


def case_uses(rows):
    """Amendment 2, step 6: the caps on source cases, again on the records that are left."""
    out = {}
    for arm in R.ARMS:
        for s in R.QA:
            used = sum(r['counts'] for r in rows[arm] if r['section'] == f'{s:02}')
            cap = R.case_cap(SOURCE[arm], s, 'qa')
            if used > cap:
                out[f'{arm}-{s:02}'] = dict(used=used, cap=cap)
    return out


def worked_table(rows, measure, count):
    tokens = [measure(r) for r in rows]
    last = [count('\n' + r['assistant'].rsplit('\n', 1)[1]) for r in rows]
    mix = {}
    for r in rows:
        mix.setdefault(r['half'], {}).setdefault(r['action'], []).append(r['right'])
    return tokens, dict(actions={half: {a: len(v) for a, v in by.items()} for half, by in mix.items()},
                        letters={x: sum(r['right'] == x for r in rows) for x in 'ABCD'},
                        decision='always the last line of the scored turn (FINAL: letter)',
                        action_token_share=sum(last) / sum(t['scored'] for t in tokens))


def report(rows, shared, sources, measure, count, jobs=3):
    """rows, shared and sources: accepted records, worked turns and source records."""
    tokens = {arm: {r['id']: measure(dict(user=r['question'], assistant=r['answer'])) for r in rows[arm]} for arm in R.ARMS}
    block, worked_block = worked_table(shared, measure, count)
    source = {arm: [measure(r) for r in sources[arm]] for arm in R.ARMS}
    found = links(rows, jobs)
    draw = R.heldout_draw(rows, found)
    gone = {arm: set(draw['held'][arm]) | set(draw['dropped'][arm]) for arm in R.ARMS}
    kept = {arm: [r for r in rows[arm] if r['id'] not in gone[arm]] for arm in R.ARMS}
    arms = lambda chosen: {arm: dict(source=source[arm], worked=block, qa=[tokens[arm][r['id']] for r in chosen[arm]]) for arm in R.ARMS}
    final = compare(arms(kept))
    out = dict(before_draw=compare(arms(rows)), sections=sections_off(rows, tokens), after_draw=final,
               scored_parts=scored_parts(rows, count), worked=worked_block,
               links={arm: len(v) for arm, v in found.items()}, draw=draw, caps_exceeded_after_draw=case_uses(kept),
               longest=max(t['total'] for arm in arms(rows).values() for part in arm.values() for t in part),
               not_built=['neutral format dose (200 records, the same in every arm)', 'practice arms (c), (d) and (e1)'],
               rival=rival({arm: final['table'][arm]['qa']['scored'] for arm in R.ARMS}))
    need(out['longest'] <= 768, 'a record is over 768 tokens')
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('work', type=Path)
    p.add_argument('--worked01', type=Path, required=True)
    p.add_argument('--tokenizer', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    for name, digest in TOKENIZER.items():
        checked(a.tokenizer / name, digest)
    from transformers import AutoTokenizer
    from .job_a_inputs import sources
    tokenizer = AutoTokenizer.from_pretrained(a.tokenizer, local_files_only=True)
    count = lambda text: len(tokenizer.encode(text, add_special_tokens=False))
    measure = lambda row: measured(tokenizer, row)
    frame = measure(dict(user='x', assistant='x'))['total'] - 2
    source = build(sources()[0], count, lambda user, answer: frame + count(user.strip()) + count(answer.strip()))
    rows, hashes = texts(a.work)
    shared, worked_hashes = worked(a.work, a.worked01)
    out = dict(report(rows, shared, source, measure, count), tokenizer_sha256=TOKENIZER, inputs_sha256={**hashes, **worked_hashes})
    put(a.output, json.dumps(out, indent=1) + '\n')
    print(json.dumps({k: v for k, v in out.items() if k not in ('inputs_sha256', 'tokenizer_sha256', 'draw')}, indent=1))
    print('held out:', {k: len(v) for k, v in out['draw']['held'].items()}, 'dropped:', {k: len(v) for k, v in out['draw']['dropped'].items()})
    return int(bool(out['after_draw']['fails'] or out['before_draw']['fails']))


if __name__ == '__main__':
    raise SystemExit(main())
