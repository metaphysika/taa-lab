"""The training order of design 8.1 and amendment 12. Standard library only.

Every arm's records are listed in fixed blocks. The order is worked out on places in that list, not on records, so
with the same seed the shared records stand at the same steps in every arm of a set.
"""
import random

BATCH = 8
WORKED, SOURCE, QA, EPISODES = 896, 144, 960, 2000
DOSES = (200, 296)
TEXT_ARMS, PRACTICE_ARMS = ('a', 'b', 'b2'), ('c', 'd', 'e1')
SKIP_LIMIT = 8


def blocks(arm, dose):
    """[(name, records)] in list order."""
    if dose not in DOSES:
        raise ValueError('the format dose has 200 records, or 296 after its one remedy')
    if arm in TEXT_ARMS:
        return [('dose', dose), ('worked', WORKED), ('source', SOURCE), ('qa', QA)]
    if arm in PRACTICE_ARMS:
        return [('dose', dose), ('episodes', EPISODES)]
    raise ValueError('unknown arm')


def steps(arm, dose):
    records = sum(n for _, n in blocks(arm, dose)) + (QA if arm in TEXT_ARMS else 0)
    if records % BATCH:
        raise ValueError('a partial batch')
    return records // BATCH


def order(arm, seed, dose=200):
    """Places in the arm's list, in training order. In a text arm each Q&A place comes once in each half."""
    size = sum(n for _, n in blocks(arm, dose))
    rng = random.Random(f'20261210|order|{"text" if arm in TEXT_ARMS else "practice"}|{seed}')
    if arm in PRACTICE_ARMS:
        out = list(range(size))
        rng.shuffle(out)
        return out
    others, qa = list(range(size - QA)), list(range(size - QA, size))
    rng.shuffle(others)
    out, middle = [], len(others) // 2
    for part in (others[:middle], others[middle:]):
        half = part + qa
        rng.shuffle(half)
        out += half
    return out
