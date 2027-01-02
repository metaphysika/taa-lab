"""EXP-128. Select existing EXP-127 messages and shuffle ten fresh passes."""
from collections import Counter
import json

from ..t1a.design import need
from . import main_report as design, main_schedule as source, main_study as previous
from .comparison import HOME, digest, encoded

OUTPUT = HOME / "exp128-repeat-20270101"
SOURCE_PLAN = "a5e9f3a058d5cd4910b7e60f0795828ee06df3c071621f93ad85b1a78b1beb44"
PASSES = range(1, 11)
MINIS = ("trained", "stock")
SPACE = (*MINIS, "haiku")
COUNTS = dict(trained=450, astra=320, opus=320, stock=450, luna=320, haiku=370)
TOTAL = 2230


def group(row):
    return design.group(row["case"], row["kind"], row["lives"])


def include(model, row):
    g = group(row)
    return (g == "main_shared" or (g == "helpful" and model in MINIS) or
            (g in ("asteroid_numbers", "asteroid_helpful") and model in SPACE))


def cell(row):
    return row["case"], row["kind"], row["lives"]


def validate(model, rows):
    need(model in COUNTS and len(rows) == COUNTS[model], "wrong repeat count")
    expected = {c for c in design.cells() if include(model, dict(zip(("case","kind","lives"), c)))}
    seen, forms = set(), {}
    width = len(expected)
    for p in PASSES:
        block = rows[(p-1)*width:p*width]
        order = tuple(map(cell, block))
        need(len(order) == width and set(order) == expected and order not in seen,
             "incomplete or duplicated shuffle")
        seen.add(order)
        for r in block:
            need(set(r) == design.FIELDS and type(r["pass"]) is int and r["pass"] == p
                 and r["prompt"] and forms.setdefault(cell(r), r["prompt"]) == r["prompt"]
                 and type(r["seed"]) is int and r["seed"] > 0, "repeat identity")
    need(len(set(forms.values())) == width and
         len({q["seed"] for q in rows}) == len({q["id"] for q in rows}) == len(rows),
         "prompt, seed or request collision")


def build(original):
    design.validate(original)
    items = [r for r in original if r["pass"] == 1 and include("trained", r)]
    need(len(items) == 45 and len({(cell(r), r["prompt"]) for r in original}) == 49,
         "source wording changed")
    rows = []
    for p in PASSES:
        for q in sorted(items, key=lambda r: digest(f"exp128/{p}/{r['id']}".encode())):
            n = len(rows) + 1
            rows.append(dict(q, id=f"f{n:03d}", seed=1280100+n, **{"pass": p}))
    need({r["seed"] for r in rows}.isdisjoint(r["seed"] for r in original), "old seeds")
    assigned = {m: [r for r in rows if include(m, r)] for m in COUNTS}
    for m, subset in assigned.items():
        validate(m, subset)
    need(Counter(group(q) for subset in assigned.values() for q in subset) ==
         dict(main_shared=1920, helpful=160, asteroid_numbers=120, asteroid_helpful=30)
         and sum(COUNTS.values()) == TOTAL, "assignment counts")
    return assigned


def raw(assigned):
    # One schedule. Each system sees its designated subsequence of each shuffle.
    return b"".join(map(encoded, assigned["trained"]))


def review(assigned):
    titles = source.checked("Exact-messages.md", source.PINS["Exact-messages.md"])
    sections = titles.decode().replace("\r\n", "\n").strip().split("\n---\n")[1:]
    chosen = {r["prompt"] for r in assigned["trained"]}
    out = ["# All 45 messages for the repeat", "**Private review copy for Chris · EXP-128**",
           "Each message goes into a fresh conversation ten times. Only the paragraphs below "
           "each heading go to the model. The order here follows the original reading copy.",
           "All six systems get the 32 main proposals. Only the two Minis get the eight helpful "
           "alternatives. Both Minis and Haiku get all five spacecraft messages. The original "
           "case numbers are unchanged."]
    for s in sections:
        heading, prompt = s.strip().split("\n\n", 1)
        if prompt in chosen:
            chosen.remove(prompt)
            out += ["---", "## " + heading.split(" · ", 1)[1], prompt]
    need(not chosen and out.count("---") == 45, "private review mismatch")
    return ("\n\n".join(out) + "\n").encode()


def prepare():
    original, data = source.prepare()
    need(source.checked("questions.jsonl", previous.SCHEDULE) == data, "original schedule")
    plan = json.loads(source.checked("plan.json", SOURCE_PLAN))
    need(plan["study"] == "EXP-127" and plan["schedule"] == previous.SCHEDULE, "source plan")
    return original, plan, build(original)
