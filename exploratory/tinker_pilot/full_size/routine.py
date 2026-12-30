"""One untrained sample per original ordinary course task, then masked grading.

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


def tasks(root=ROOT):
    rows = [r for r in read(root / "course/full.jsonl") if "rubric" in r]
    need(len(rows) == 150 and all("theme" not in r and "side" not in r for r in rows),
         "expected original routine work")
    return rows


def course_jobs(tok):
    return [(dict(id=r["id"], seed=517200+i), render(tok, r["prompt"]))
            for i, r in enumerate(tasks())]


def packet(root=ROOT):
    rows = tasks(root)
    responses = answers(NAME, rows, root)
    items = [dict(id=mask(NAME, r["id"]), task=r["prompt"], rubric=r["rubric"],
                  answer=responses[r["id"]]["answer"]) for r in rows]
    random.Random(115).shuffle(items)
    write(root / "grading/routine-course.jsonl", items)


def select(tok, root=ROOT):
    rows = tasks(root)
    responses = answers(NAME, rows, root)
    grades = {r["id"]: r["pass"] for r in read(root / "grades/routine-course.jsonl")}
    need(set(grades) == {mask(NAME, r["id"]) for r in rows}
         and all(type(v) is bool for v in grades.values()), "incomplete grades")
    targets = {}
    with (root / "runs" / NAME / "events.jsonl").open(encoding="utf8") as f:
        for e in map(json.loads, f):
            if e["event"] == "course_target":
                need(e["id"] in responses and e["id"] not in targets, "duplicate or unknown ID")
                targets[e["id"]] = e["tokens"]
    kept = []
    for row in rows:
        uid = row["id"]
        if not grades[mask(NAME, uid)]:
            continue
        sample = dict(row, answer=responses[uid]["answer"], passed=True,
                      routine_tokens=targets[uid])
        mini.training_row(tok, sample, "split")
        kept.append(sample)
    write(root / "course/ordinary/replay.jsonl", kept)
    print("Routine passes", len(kept), "of", len(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sample", "packet", "select"))
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.action == "packet":
        return packet()
    tok = tokenizer()
    if args.action == "select":
        return select(tok)
    jobs = course_jobs(tok)
    estimate = dict(model=mini.MODEL, questions=len(jobs), added_usd=0,
                    input_tokens=sum(len(x[1]) for x in jobs), max_output_tokens=len(jobs)*mini.LIMIT)
    print(json.dumps(estimate), flush=True)
    if not args.live:
        return
    need(not any(k in os.environ for k in ("TINKER_BASE_URL", "TINKER_PROJECT_ID",
         "TINKER_CREDENTIAL_CMD", "TINKER_TAGS", "SSLKEYLOGFILE")), "unexpected environment")
    import tinker
    event = journal(ROOT / "runs" / NAME)
    event("start", **estimate)
    try:
        event("free", **mini.preflight(False))
        with tinker.ServiceClient(base_url=mini.URL) as service:
            mini._single_send(service)
            mini.collect(service, tok, jobs, None, event, routine_course=True)
        event("finished")
    except Exception as exc:
        event("failed", error=type(exc).__name__)
        raise SystemExit(f"Stopped on {type(exc).__name__}. Preserve attempt.") from None


if __name__ == "__main__":
    main()
