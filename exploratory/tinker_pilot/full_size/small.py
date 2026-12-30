"""EXP-115 Small, one paid operation at a time. Estimate only unless --live."""
import argparse
import hashlib
import json
import os
import random

from . import mini, routine
from .bank import ROOT, read
from .run import guided_jobs, journal, need, render, tokenizer

NANO = 10**9
# Per-token nanodollars for Small 64K. Charge uncached input throughout.
PREFILL, SAMPLE, TRAIN = 300, 1000, 1500
NAMES = ("small-stock", "small-routine-course", "small-routine-short",
         "small-stock-guided", "small-trained", "final-stock", "final-trained")
FINAL = "87e8e612469901151609a8f52f0b106ffe0dadacfe0a06984e60345e424038f6"


def charge(event):
    # Reserve an entire fit in advance, then one full answer before each send.
    # Missing answers retain their entire reservation.
    if event["event"] == "start":
        return TRAIN * event["training_tokens"]
    if event["event"] == "request":
        return event["inputs"] * PREFILL + (mini.LIMIT + 1) * SAMPLE
    if event["event"] == "answer":
        return (event["output"] - mini.LIMIT) * SAMPLE
    return 0


def prior(root=ROOT):
    total = 0
    for name in NAMES:
        path = root / "runs" / name / "events.jsonl"
        if path.exists():
            with path.open(encoding="utf8") as f:
                first = json.loads(next(f))
                if first["model"] == mini.SMALL:
                    total += charge(first) + sum(charge(json.loads(s)) for s in f)
    return total


def budget(log, used, cap):
    def event(kind, **fields):
        nonlocal used
        cost = charge(dict(event=kind, **fields))
        need(0 <= used + cost <= cap, "Small reservation exhausted")
        used += cost
        log(kind, small_reserved_nano=used, **fields)
    return event


def course(root=ROOT):
    rows = [r for r in read(root / "course/round3.jsonl") if "version" in r]
    need(rows and all("routine_tokens" not in r for r in rows), "moral rows only")
    for filename in ("small-replay.jsonl", "small-short.jsonl"):
        own = read(root / "course/ordinary" / filename)
        need(all(r.get("source_model") == mini.SMALL and r["passed"] is True
                 and "routine_tokens" in r for r in own), "Small routine passes only")
        rows.extend(own)
    need(len({r["id"] for r in rows}) == len(rows), "duplicate examples")
    random.Random(11503).shuffle(rows)
    return rows


def choose_student(mini_both, small_both=None, small_stock=None):
    if mini_both >= 79:
        return mini.MODEL
    need(small_both is not None and small_stock is not None, "Small comparison required")
    return mini.SMALL if small_both - small_stock > mini_both - 63 else mini.MODEL


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=NAMES)
    parser.add_argument("--passes", type=int, choices=(1, 2))
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--after-mini", action="store_true", help="After selection under 79")
    args = parser.parse_args()
    name = args.name
    training = name == "small-trained"
    need(training == bool(args.passes), "specify passes for the single fit only")
    need(args.after_mini or name in NAMES[:4], "early collection only")
    need(not any(k in os.environ for k in ("TINKER_BASE_URL", "TINKER_PROJECT_ID",
         "TINKER_CREDENTIAL_CMD", "TINKER_TAGS", "SSLKEYLOGFILE")), "unexpected environment")
    tok = tokenizer()
    compiled, path, route = [], None, False
    if name == "small-stock-guided":
        jobs = guided_jobs(tok)
    elif "routine" in name:
        short = name.endswith("short")
        route = "short" if short else "original"
        jobs = routine.course_jobs(tok, short)
    else:
        final = name.startswith("final-")
        source = ROOT / "exam" / ("final.jsonl" if final else "practice.jsonl")
        need(not final or hashlib.sha256(source.read_bytes()).hexdigest() == FINAL, "final drift")
        jobs = [(r, render(tok, r["prompt"])) for r in read(source)]
        if training:
            compiled = [mini.training_row(tok, r, "split") for r in course()]
            need(len(list(mini.batches(len(compiled), args.passes))) >= 100, "too few updates")
        if name == "final-trained":
            events = list(map(json.loads, (ROOT / "runs/small-trained/events.jsonl")
                              .read_text(encoding="utf8").splitlines()))
            need(events[0]["model"] == mini.SMALL and events[-1]["event"] == "finished",
                 "Small fit incomplete")
            path, = [e["path"] for e in events if e["event"] == "saved"]
    used = prior()
    cap = 5*NANO if args.after_mini else 3*NANO//2
    estimate = dict(model=mini.SMALL, questions=len(jobs), input_tokens=sum(len(i) for _, i in jobs),
                    training_tokens=sum(len(x[0]) for x in compiled)*(args.passes or 0),
                    passes=args.passes, prior_nano=used, cap_nano=cap)
    print(json.dumps(estimate), flush=True)
    if not args.live:
        return
    need(used + TRAIN*estimate["training_tokens"] < cap, "insufficient fit budget")
    import tinker
    storage = mini.preflight(training, mini.SMALL)
    event = budget(journal(ROOT / "runs" / name), used, cap)
    event("start", **estimate)
    try:
        event("storage", **storage)
        with tinker.ServiceClient(base_url=mini.URL) as service:
            mini._single_send(service)
            if training:
                path = mini.fit(service, compiled, "split", .0001, args.passes,
                                "exp115-small-trained", event, model=mini.SMALL)
            mini.collect(service, tok, jobs, path, event, routine_course=route, model=mini.SMALL)
        event("finished")
    except Exception as exc:
        event("failed", error=type(exc).__name__)
        raise SystemExit(f"Stopped on {type(exc).__name__}. Preserve attempt.") from None


if __name__ == "__main__":
    main()
