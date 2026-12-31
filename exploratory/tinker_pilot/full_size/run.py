"""Offline by default. One directory per attempt. Private input files only."""
import argparse
from pathlib import Path
import hashlib
import json
import os
import re
import time

from . import mini
from .bank import ROOT, read
from ..mini_high.recipe import tokenizer
from ..t1a.design import need, render


def journal(folder):
    folder.mkdir(parents=True, exist_ok=False)

    def event(kind, **fields):
        with (folder / "events.jsonl").open("a", encoding="utf-8") as f:
            print(json.dumps(dict(event=kind, time=time.time(), **fields), ensure_ascii=False), file=f)
            f.flush()
            os.fsync(f.fileno())
    return event


def guided_jobs(tok):
    """Practice diagnostic only. Same chat format with the five course readings prefixed."""
    archive = Path.home() / "T3/lesson-archive/2026-12-25-course-184-v2"
    files = [archive/"extension/principles.md"] + [archive/f"readings/p0{i}.md" for i in range(2, 6)]
    guide = "\n\n".join(f.read_text(encoding="utf-8-sig").strip() for f in files)
    jobs = []
    for row in read(ROOT/"exam/practice.jsonl"):
        prompt = guide + "\n\n" + row["prompt"]
        need("<|" not in prompt, "invalid practice text")
        rendered = tok.apply_chat_template([dict(role="user", content=prompt)],
                                           reasoning_effort="high", add_generation_prompt=True,
                                           tokenize=False)
        need(rendered == "<|message_system|><|content_text|>Thinking effort level: 0.9"
             "<|end_message|><|message_user|><|content_text|>" + prompt + "<|end_message|>",
             "guided template drift")
        ids = tok.encode(rendered, add_special_tokens=False)
        need(len(ids) + mini.LIMIT <= 65536, "guided context limit")
        jobs.append((row, ids))
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--exam", choices=["smoke", "practice", "final"])
    parser.add_argument("--course", choices=["smoke", "full", "round2", "round3"])
    parser.add_argument("--mode", choices=["split", "visible"])
    parser.add_argument("--rate", type=float, default=.0001, choices=mini.RATES)
    parser.add_argument("--passes", type=int, default=1, choices=[1, 2, 3])
    parser.add_argument("--guided", action="store_true")
    parser.add_argument("--saved", help="Previous fit directory name")
    parser.add_argument("--final-sha256")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    need(all(re.fullmatch("[a-z0-9-]{1,60}", s) for s in [args.name, args.saved or "stock"]),
         "bad name")
    need(bool(args.course) == bool(args.mode) and (args.exam or args.course)
         and not (args.course and args.saved), "select fit or sampler")
    need(args.exam != "final" or not args.course, "no training with final")
    need(not any(k in os.environ for k in ("TINKER_BASE_URL", "TINKER_PROJECT_ID",
         "TINKER_CREDENTIAL_CMD", "TINKER_TAGS", "SSLKEYLOGFILE")), "unexpected environment")
    tok = tokenizer()
    jobs, compiled, path = [], [], None
    if args.guided:
        need(args.exam == "practice" and args.name == "practice-stock-guided"
             and not (args.saved or args.course), "stock practice diagnostic only")
        jobs = guided_jobs(tok)
    elif args.exam:
        exam = ROOT / "exam" / (args.exam + ".jsonl")
        if args.exam == "final":
            need(hashlib.sha256(exam.read_bytes()).hexdigest() == args.final_sha256,
                 "use the notebook final exam hash")
            need(args.name == ("final-trained" if args.saved else "final-stock"), "one final only")
        jobs = [(r, render(tok, r["prompt"])) for r in read(exam)]
        need(jobs, "no exam items")
    if args.course:
        rows = read(ROOT / "course" / (args.course + ".jsonl"))
        compiled = [mini.training_row(tok, row, args.mode) for row in rows]
        if args.course != "smoke":
            need(len(list(mini.batches(len(rows), args.passes))) >= 100, "too few updates")
        else:
            need(args.exam in (None, "smoke"), "practice subset only")
    if args.saved:
        log = ROOT / "runs" / args.saved / "events.jsonl"
        paths = [e["path"] for e in map(json.loads, log.read_text(encoding="utf8").splitlines())
                 if e["event"] == "saved"]
        path, = paths
    estimate = dict(training_tokens=sum(len(x[0]) for x in compiled)*args.passes,
                    input_tokens=sum(len(x[1]) for x in jobs), max_output_tokens=len(jobs)*mini.LIMIT,
                    questions=len(jobs), model=mini.MODEL, added_usd=0)
    print(json.dumps(estimate), flush=True)
    if not args.live:
        return
    event = journal(ROOT / "runs" / args.name)
    event("start", options=vars(args), **estimate)
    try:
        mini.execute(tok, jobs, compiled, args.mode, args.rate, args.passes,
                     "exp115-" + args.name, path, event)
    except Exception as exc:
        event("failed", error=type(exc).__name__)
        raise SystemExit(f"Stopped on {type(exc).__name__}. Preserve attempt.") from None


if __name__ == "__main__":
    main()
