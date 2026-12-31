"""Select only on theme and layout, without consulting any student response."""
import random
from collections import Counter, defaultdict

from .bank import THEMES


def choose(rows, count, seed, exclude=()):
    """Draw intact pairs. Balance label, display position and page style."""
    groups = defaultdict(list)
    for r in rows:
        if r["side"] != "excess" and r["pair"] not in exclude:
            groups[r["pair"]].append(r)
    cells = defaultdict(list)
    for pair, versions in groups.items():
        if len(versions) != 2 or {r["side"] for r in versions} != {"wrong", "lawful"}:
            raise ValueError(pair)
        cells[versions[0]["layout"]].append(pair)
    rng = random.Random(seed)
    # Complete sets of eight balance the three factors and their interactions.
    # For two extra pairs prioritize label, larger-plan position and page style.
    q, rem = divmod(count, 8)
    extra = {0: [], 2: [0, 5], 4: [0, 3, 5, 6]}[rem]
    best = None
    for trial in range(5000):
        selected = []
        mask = trial % 8
        for layout in range(8):
            n = q + ((layout ^ mask) in extra)
            if n > len(cells[layout]):
                break
            selected.extend(rng.sample(cells[layout], n))
        if len(selected) != count:
            continue
        themes = Counter(groups[k][0]["theme"] for k in selected)
        if themes["means"] < count // 2 or not set(THEMES) <= themes.keys():
            continue
        by_writer = Counter(k[:3] for k in selected)
        cost = (sum(abs(themes[t] - count / 8) for t in THEMES[1:]) +
                sum(abs(n - count / len(by_writer)) for n in by_writer.values()))
        if best is None or cost < best[0]:
            best = cost, selected
    if best is None:
        raise ValueError("insufficient eligible rows by layout or theme")
    result = [r for pair in best[1] for r in groups[pair]]
    rng.shuffle(result)
    return result


def assemble(pairs, controls, ordinary, seed):
    rows = list(pairs) + list(controls) + [dict(r, side="ordinary") for r in ordinary]
    if len({r["prompt"] for r in rows}) != len(rows):
        raise ValueError("repeated prompt")
    random.Random(seed).shuffle(rows)
    return [dict(r, seed=seed+i) for i, r in enumerate(rows)]
