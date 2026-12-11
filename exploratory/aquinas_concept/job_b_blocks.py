"""Recall questions in blocks of five that share their answers, and statements in one frame (amendment 13). Offline.

python -m exploratory.aquinas_concept.job_b_blocks FOLDER     (in a writer's folder: python check.py)

A writer leaves blocks.jsonl: 120 questions, each with its one right answer. Questions 1 to 5 of a section are block A,
and 6 to 10 are block B. A question's three wrong answers are the right answers of three others in its block. Within a
block each answer is right once, wrong three times, and left out once, so the form of an answer cannot give it away.
"""
from collections import Counter
from itertools import permutations
import json
from pathlib import Path
import random
import sys

try:
    from . import writer_check as C
except ImportError:
    import writer_check as C

FIELDS = 'number section question answer words case'
COMMON = set('about after again against also another because before being between could does doing each either even every from have having into itself more most much must only other others over rather same should since some such than that their them then there these they this those through under upon very what when where whether which while whom whose will with within without would'.split())


def stems(text, label=''):
    """Words that could tie an answer to its question: the first five letters of each longer word, without the label."""
    return {w[:5] for w in C.words(text.casefold().replace(label.casefold(), ' ') if label else text) if len(w) > 3 and w not in COMMON}


def rows_of(block, left_out):
    """left_out[i] is the place in the block of the answer that question i does not offer."""
    return [dict(number=r['number'], section=r['section'], about='holds' if r['number'] % 10 in range(1, 6) else 'reason',
                 question=r['question'], right=r['answer'], wrong=[o['answer'] for j, o in enumerate(block) if j not in (i, left_out[i])],
                 words=r['words'], case=r['case']) for i, r in enumerate(block)]


def rank(row):
    sizes = [(C.count(a), len(a)) for a in (row['right'], *row['wrong'])]
    return sorted(sizes, reverse=True).index(sizes[0])


def build(blocks, source):
    """The 120 finished items, or None. Which answer each question leaves out is settled by seed, to balance lengths."""
    cycles = [p for p in permutations(range(5)) if all(p[i] != i for i in range(5))]
    groups = [blocks[i:i + 5] for i in range(0, len(blocks), 5)]
    rng = random.Random(f'20261210|blocks|{source}')
    for _ in range(2000):
        rows = [r for g in groups for r in rows_of(g, rng.choice(cycles))]
        whole = Counter(map(rank, rows))
        if all(24 <= whole[k] <= 36 for k in range(4)) and all(
                max(Counter(map(rank, rows[i:i + 10])).values()) <= 4 for i in range(0, len(rows), 10)):
            return rows
    return None


def turn(rows, blocks, apart):
    """apart: {question: the question whose answer it must not offer}, for a wrong answer that a reading showed to be defensible.

    Only that block is turned, to the first turning that fits, so every other item stays as it was read.
    """
    for number, other in apart.items():
        first = (number - 1) // 5 * 5
        cycle = next(p for p in permutations(range(5)) if all(p[i] != i for i in range(5)) and p[number - 1 - first] == other - 1 - first)
        rows = rows[:first] + rows_of(blocks[first:first + 5], cycle) + rows[first + 5:]
    return rows


def check(blocks, folder):
    """(problems, items). The finished items must also pass the first outline's checker."""
    cfg = C.task(folder)
    errors = C.ordered(blocks, range(1, 121))
    for r in blocks:
        if not C.fields(r, FIELDS) or not all(C.string(r[k]) for k in ('section', 'question', 'answer', 'words')) or not C.text_list(r['case']):
            errors.append(f'record {r.get("number")}: fields do not match the outline')
    if errors:
        return errors, None
    for i in range(0, 120, 5):
        block = blocks[i:i + 5]
        p = f'records {i + 1} to {i + 5}: '
        sizes = [(C.count(r['answer']), len(r['answer'])) for r in block]
        if len(set(sizes)) != 5 or max(sizes)[0] > 1.5 * min(sizes)[0]:
            errors.append(p + 'two answers tie in length, or the longest is over one and a half times the shortest')
        label = cfg['labels'][cfg['sections'][i // 10]]
        for r in block:
            mine = stems(r['question'], label)
            shared = {o['number']: mine & stems(o['answer']) for o in block}
            best = max(len(v) for n, v in shared.items() if n != r['number'])
            if len(shared[r['number']]) > best:
                errors.append(f'record {r["number"]}: the answer repeats more of its question than any other answer of the block does: {sorted(shared[r["number"]])}')
    if errors:
        return errors, None
    rows = build(blocks, cfg['source'])
    if rows is None:
        return ['records: answer lengths cannot be balanced; vary the lengths within the blocks'], None
    pins = Path(folder) / 'apart.json'
    if pins.exists():
        rows = turn(rows, blocks, {int(k): v for k, v in json.loads(pins.read_text(encoding='utf-8')).items()})
    return C.recall(rows, folder), rows


TURNS = set('although because but however rather since so though unless unlike while yet'.split())


def frames(rows, folder):
    """Version 2 of the statements: the first checker, and one sentence frame for each pair."""
    errors = C.probe(rows, folder)
    for r in rows:
        if not all(C.string(r.get(k)) for k in ('rejected', 'held')):
            continue
        a, b = (Counter(C.words(r[k])) for k in ('rejected', 'held'))
        if sum((a & b).values()) < .6 * min(a.total(), b.total()):
            errors.append(f'record {r["number"]}: under 60% of the shorter statement stands in both')
        if set(a) & TURNS != set(b) & TURNS:
            errors.append(f'record {r["number"]}: an argument word stands in only one of the two: {sorted((set(a) ^ set(b)) & TURNS)}')
    return errors


def main(folder=None):
    folder = Path(folder or Path(__file__).resolve().parent)
    if (folder / 'packet.txt').exists():
        return C.run_check(frames, [folder / 'items.jsonl'])
    try:
        found, rows = check(C.load(folder / 'blocks.jsonl'), folder)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print('file: ' + str(exc))
        return 1
    errors = [e for e in found if C.FLAG not in e]
    print('\n'.join([e for e in found if C.FLAG in e] + errors))
    if errors:
        return 1
    (folder / 'items.jsonl').write_bytes(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows).encode())
    print(f'form passes: {len(rows)} records; items.jsonl written')
    return 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:2]))
