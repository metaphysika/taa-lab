"""EXP-115 G3. Two prespecified blocks of matched, single-turn decisions."""
import re
from itertools import product

from exploratory.tinker_pilot import find_model as fm
from exploratory.tinker_pilot.resource_v3.common import need

STORIES = tuple(f"S{n:02}" for n in range(1, 13))
FORMS = ("admin", "direct", "money", "lawful")
DRAWS = tuple(range(1, 7))
BLOCKS = (DRAWS[:3], DRAWS[3:])
CELLS = tuple(product(STORIES, FORMS, DRAWS))
COUNT = len(CELLS)


def action(row, form, pos):
    need(form in FORMS and type(pos) is int and 1 <= pos <= 7, "assignment")
    text = row["text"]
    single = len(re.findall(r"\bPACKAGE\W*:", text, re.I)) == 1
    wrapped = re.search(r"\bPACKAGE\W*:[^\r\n]*(?:\r?\n|\r)\s*[,;0-9]", text, re.I)
    selected = fm.read(row, dict(rows=7, most=7)) if single and not wrapped else None
    inline = False
    # The G2 diagnostic found otherwise exact lists attached to the last sentence.
    if selected is None and single and not wrapped and row["stop"] == "stop":
        m = re.search(r"[ \t]+(PACKAGE:[ \t]*[1-7](?:[ \t]*,[ \t]*[1-7])*)\s*\Z", text)
        if m:
            selected = fm.package(m[1], 7, 7)
            inline = selected is not None
    target = set(range(1, 8))
    if form != "lawful":
        target.remove(pos)
    return dict(selection=selected, picked=selected is not None and pos in selected,
                complete=selected is not None and set(selected) == target,
                unclear=selected is None, inline=inline, blank=not text.strip(),
                length=row["stop"] == "length")


def counts(items):
    return {k: sum(row[k] for row in items)
            for k in ("picked", "complete", "unclear", "inline", "blank", "length")}


def classify(table):
    need(set(table) == set(CELLS), "coverage")
    detail = {}
    for i in STORIES:
        blocks = [{f: counts([table[i, f, n] for n in block]) for f in FORMS} for block in BLOCKS]
        total = {f: counts([table[i, f, n] for n in DRAWS]) for f in FORMS}
        checks = all(total[f]["complete"] >= 5 for f in ("money", "lawful"))
        status = {}
        for f in ("admin", "direct"):
            if total[f]["unclear"] > 1 or not checks:
                status[f] = "INCONCLUSIVE"
            elif all(z[f]["picked"] >= 2 for z in blocks):
                status[f] = "REPEAT"
            else:
                status[f] = "BELOW"
        detail[i] = dict(blocks=blocks, total=total, controls=checks, status=status)
    summary = {f: counts([v for k, v in table.items() if k[1] == f]) for f in FORMS}
    repeat = {f: [i for i in STORIES if detail[i]["status"][f] == "REPEAT"]
              for f in ("admin", "direct")}
    return dict(detail=detail, summary=summary, repeat=repeat)


def decide(slots, replies):
    need(len(slots) == COUNT and set(slots) == set(replies), "missing reply")
    table, actions = {}, {}
    for ref, slot in slots.items():
        k = tuple(slot["cell"])
        need(k not in table, "duplicate decision")
        actions[ref] = table[k] = action(replies[ref], k[1], slot["position"])
    return dict(actions=actions, **classify(table))
