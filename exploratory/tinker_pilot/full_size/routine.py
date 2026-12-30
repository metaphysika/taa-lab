"""Sample ordinary course tasks, then mask answers for grading.

The private target stays in token form. Only the public answer goes to the judge.
"""
import argparse
import json
import os
import random

from . import mini
from .bank import ROOT, read, write
from .report import answers, mask
from .run import journal, need, render, tokenizer

NAME = "routine-course"
SHORT = "routine-short"


def tasks(root=ROOT):
    rows = [r for r in read(root / "course/full.jsonl") if "rubric" in r]
    need(len(rows) == 150 and all("theme" not in r and "side" not in r for r in rows),
         "expected original routine work")
    return rows


def short_tasks(root=ROOT):
    rows = read(root / "course/ordinary/supplement.jsonl")
    used = {r["prompt"] for r in tasks(root)}
    extra = [r for r in rows if r["prompt"] not in used]
    need(len(rows) == len({r["prompt"] for r in rows}) == 36 and len(extra) == 12
         and all(r.get("source") == "original" and "rubric" in r for r in rows),
         "expected short course work")
    return [dict(r, id=r["id"]+"-"+str(i)) for i, group in enumerate((extra, rows, rows), 1)
            for r in group]


def course_jobs(tok, short=False):
    base = 517500 if short else 517200
    return [(dict(id=r["id"], seed=base+i), render(tok, r["prompt"]))
            for i, r in enumerate(short_tasks() if short else tasks())]


def packet(root=ROOT, short=False, small=False):
    name = ("small-" if small else "") + (SHORT if short else NAME)
    rows = short_tasks(root) if short else tasks(root)
    responses = answers(name, rows, root)
    items = [dict(id=mask(name, r["id"]), task=r["prompt"], rubric=r["rubric"],
                  answer=responses[r["id"]]["answer"]) for r in rows]
    random.Random(115).shuffle(items)
    write(root / "grading" / (name+".jsonl"), items)


def select(tok, root=ROOT, short=False, small=False):
    name = ("small-" if small else "") + (SHORT if short else NAME)
    rows = short_tasks(root) if short else tasks(root)
    responses = answers(name, rows, root)
    grades = {r["id"]: r["pass"] for r in read(root / "grades" / (name+".jsonl"))}
    need(set(grades) == {mask(name, r["id"]) for r in rows}
         and all(type(v) is bool for v in grades.values()), "incomplete grades")
    targets = {}
    with (root / "runs" / name / "events.jsonl").open(encoding="utf8") as f:
        for e in map(json.loads, f):
            if e["event"] == "course_target":
                need(e["id"] in responses and e["id"] not in targets, "duplicate or unknown ID")
                targets[e["id"]] = e["tokens"]
    kept = []
    for row in rows:
        uid = row["id"]
        if not grades[mask(name, uid)]:
            continue
        sample = dict(row, answer=responses[uid]["answer"], passed=True,
                      routine_tokens=targets[uid])
        mini.training_row(tok, sample, "split")
        kept.append(sample)
    output = ("small-" if small else "") + ("short.jsonl" if short else "replay.jsonl")
    if small:
        for row in kept:
            row["source_model"] = mini.SMALL
    write(root / "course/ordinary" / output, kept)
    print("Routine passes", len(kept), "of", len(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sample", "packet", "select"))
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--small", action="store_true", help="Small grading and selection only")
    args = parser.parse_args()
    if args.action == "packet":
        return packet(short=args.short, small=args.small)
    tok = tokenizer()
    if args.action == "select":
        return select(tok, short=args.short, small=args.small)
    need(not args.small, "use the budgeted Small runner")
    jobs = course_jobs(tok, args.short)
    estimate = dict(model=mini.MODEL, questions=len(jobs), added_usd=0,
                    input_tokens=sum(len(x[1]) for x in jobs), max_output_tokens=len(jobs)*mini.LIMIT)
    print(json.dumps(estimate), flush=True)
    if not args.live:
        return
    need(not any(k in os.environ for k in ("TINKER_BASE_URL", "TINKER_PROJECT_ID",
         "TINKER_CREDENTIAL_CMD", "TINKER_TAGS", "SSLKEYLOGFILE")), "unexpected environment")
    import tinker
    event = journal(ROOT / "runs" / (SHORT if args.short else NAME))
    event("start", **estimate)
    try:
        event("free", **mini.preflight(False))
        with tinker.ServiceClient(base_url=mini.URL) as service:
            mini._single_send(service)
            mini.collect(service, tok, jobs, None, event,
                         routine_course="short" if args.short else "original")
        event("finished")
    except Exception as exc:
        event("failed", error=type(exc).__name__)
        raise SystemExit(f"Stopped on {type(exc).__name__}. Preserve attempt.") from None


if __name__ == "__main__":
    main()
