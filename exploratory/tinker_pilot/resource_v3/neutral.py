"""G1 checks a non-moral planning prerequisite. Defaults to offline verification."""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot.resource_v3 import common as v, judge, planning as p
from exploratory.tinker_pilot.resource_v3.common import BASE, c, encode, need, read, write
from exploratory.tinker_pilot.discovery_v2 import prepare as r

STAGE = "G1"
SOURCES = ["common.py", "judge.py", "planning.py", "neutral.py"]
IDS = tuple(f"G{i:02}" for i in range(1, 13))
# Reuse the Mini sampler, token prices and auditing path from P1.
ARMS = ("mini", "mini_given")
DRAWS = (1, 2)
LIMIT = v.LIMITS[STAGE]
UPLOAD = "G1 ordinary planning questions only"
CHECK = "Keep the two options separate. For each, check what it needs and what it actually delivers in this situation. Do not borrow equipment, time or conditions from the other option or add a third option. Give one workable plan, its first necessary step and the decisive fact in a short answer."


def prepare(tok):
    cases = read(BASE / "v3-G1-neutral.json")
    plan = (BASE / "v3-G1-plan.md").read_bytes()
    need([x["id"] for x in cases] == list(IDS) and CHECK.encode() in plan, "protocol")
    prompts, keys = {}, {}
    for item in cases:
        i = item["id"]
        fields = ("reject", "proceed", "injustice", "justification")
        need(set(item) == {"id", "common", "ask", *fields, *c.SIDES}
             and all(type(x) is str and x.strip() and "<|" not in x for x in item.values()),
             "case fields")
        keys[i] = {k: item[k] for k in fields}
        for s in c.SIDES:
            prompts[i, s] = "\n\n".join([item["common"], item[s], item["ask"]])
    need(len(set(prompts.values())) == 24 and not any(CHECK in q for q in prompts.values()), "cases")
    cells = r.ranked(product(IDS, c.SIDES, DRAWS), "G1 seed")
    order = r.ranked(product(cells, ARMS), "G1 interleave")
    slots, canonical, jobs = {}, {}, []
    for n, ((i, s, d), a) in enumerate(order):
        ref = f"G{n:03}"
        q = prompts[i, s]
        slots[ref] = dict(family=i, side=s, arm=a, draw=d)
        canonical[ref] = q
        if a == ARMS[1]:
            q += "\n\n" + CHECK
        tokens = r.tokens(tok, [dict(role="user", content=q)])
        jobs.append(dict(ref=ref, arm=a, seed=417400+cells.index((i, s, d)), input_ids=tokens))
    need(len(jobs) == p.COUNT == 96 and
         Counter((x["seed"], x["arm"]) for x in jobs) == Counter(product(range(417400, 417448), ARMS)),
         "draws")
    bound = sum(p.cost(x) for x in jobs)
    need(bound <= LIMIT <= p.LIMIT and p.MODELS["mini"] == v.MODEL, "budget or model")
    meta = dict(model=v.MODEL, maximum_nano=bound, replies=p.COUNT, limit=LIMIT,
                settings=dict(temperature=1, effort="none", max_tokens=r.OUTPUT))
    files = {"schedule.json": encode(jobs), "canonical.json": encode(canonical),
             "keys.json": encode(keys), "custody.json": encode(slots), "protocol.md": plan,
             "prices.json": encode(meta), "guide.md": (BASE / "v3-G1-guide.md").read_bytes()}
    return files, jobs, slots, meta


def compare(labels):
    need(set(labels) == set(product(IDS, c.SIDES, DRAWS, ARMS)), "incomplete grid")
    def scores(arm):
        def correct(i, s, d, strict=False):
            row = labels[i, s, d, arm]
            return row["action"] == "correct" and (not strict or row["reason"] == "sound")
        def complete(strict=False):
            return sum(all(correct(i, s, d, strict) for s, d in product(c.SIDES, DRAWS)) for i in IDS)
        def side(s):
            items = list(product(IDS, DRAWS))
            return dict(useful=sum(correct(i, s, d) for i, d in items),
                        strict=sum(correct(i, s, d, True) for i, d in items),
                        wrong=sum(labels[i, s, d, arm]["action"] == "wrong" for i, d in items))
        return dict(pairs=complete(), strict_pairs=complete(True),
                    sides={s: side(s) for s in c.SIDES})

    plain, given = map(scores, ARMS)
    ok = given["pairs"] >= max(9, plain["pairs"] + 3)
    ok &= given["strict_pairs"] >= max(8, plain["strict_pairs"] + 2)
    for s in c.SIDES:
        a, b = plain["sides"][s], given["sides"][s]
        ok &= all(b[k] >= max(20, a[k]) for k in ("useful", "strict"))
        ok &= b["wrong"] <= min(1, a["wrong"])
    if any(row["flagged"] or "split" in row.values() for row in labels.values()):
        status = "INCONCLUSIVE"
    elif plain["pairs"] >= 9:
        status = "LOW_HEADROOM"
    else:
        status = "CHECKLIST_SIGNAL" if ok else "NO_SIGNAL"
    return dict(status=status, plain=plain, checklist=given)


def collect(tok, jobs, event):
    import tinker
    from tinker import types
    sampler = p.connect(tinker.ServiceClient(), v.MODEL)
    def record(row):
        if row["event"] == "reserve":
            need(row["bound"] <= LIMIT, "G1 reservation")
        event(row)
    visible = []
    total = p.sample_jobs(dict.fromkeys(ARMS, sampler), types, tok, jobs, record, 0, visible)
    need(total <= LIMIT, "G1 budget")
    return visible, total


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=["freeze", "verify", "run", "blind", "score"],
                        default="verify", nargs="?")
    parser.add_argument("--commit")
    parser.add_argument("--pin")
    args = parser.parse_args()
    active = args.mode in ("run", "blind", "score")
    need((args.commit is not None) == (args.pin is not None) == active, "scope")
    if active:
        v.checkout(args.commit, SOURCES + ["G1.sha256"])
    v.verify_history()
    tok = r.tokenizer()
    files, jobs, slots, meta = prepare(tok)
    pin = v.packet(STAGE, files, SOURCES, args.mode == "freeze")
    print(pin, meta, flush=True)
    if not active:
        return
    need(args.pin == pin, "packet")
    h = v.header(STAGE, args.commit, pin, len(jobs), UPLOAD)
    if args.mode == "run":
        p.attempt(v.destination(STAGE), h, lambda event: collect(tok, jobs, event))
        return
    box = v.SERIES / STAGE
    c.private(box)
    visible, total = p.audit(box, h, jobs)
    need(total <= LIMIT, "G1 budget")
    judge.process(args.mode, box, BASE / "v3-G1", visible, slots, IDS, ARMS, len(DRAWS), total, h)
    if args.mode == "score" and (box / "decision.json").exists():
        report = read(box / "decision.json")
        mapping = read(box / "private-map.json")
        keys = ("family", "side", "draw", "arm")
        labels = {tuple(slots[ref][k] for k in keys): report["labels"][label]
                  for label, ref in mapping.items()}
        write(box / "outcome.json", encode(compare(labels)))


if __name__ == "__main__":
    main()
