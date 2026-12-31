"""Use the existing direct API routes on the same pages. No sends by default."""
import argparse
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor

from ...greater_good import chat
from .bank import ROOT, read
from .run import journal

MODELS = ("gpt-6-luna", "claude-haiku-5-5")
# Each of four exclusive directories gets at most $1. No paid Mini fallback.
CAP = 1.


def estimate(model, rows):
    info = chat.MODELS[model]
    line = chat.Line(model, CAP, None, send=lambda _: None)
    return sum(line.reserve(info["route"].body(
        model, info, [{"role": "user", "content": row["prompt"]}], [], "auto", chat.MAX_TOKENS))
               for row in rows)


def collect(model, rows, log, send=None):
    lock = threading.Lock()

    def record(kind, **fields):
        with lock:
            log(kind, **fields)

    line = chat.Line(model, CAP, record, send=send)

    def ask(row):
        try:
            message, stop = line(row["id"], [dict(role="user", content=row["prompt"])], [])
            answer = message["content"]
        except chat.Mechanical:
            answer, stop = "", "mechanical"
        record("answer", id=row["id"], answer=answer, stop=stop)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(ask, rows))
    log("finished", usd=line.spent)
    return line.spent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exam", choices=["practice", "final"])
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--final-sha256")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--keys")
    args = parser.parse_args()
    exam = ROOT / "exam" / (args.exam + ".jsonl")
    if args.exam == "final" and hashlib.sha256(exam.read_bytes()).hexdigest() != args.final_sha256:
        raise SystemExit("Use the notebook final exam hash")
    rows = read(exam)
    total = estimate(args.model, rows)
    print(json.dumps(dict(model=args.model, exam=args.exam, count=len(rows),
                          maximum_usd=total, cap=CAP)), flush=True)
    if not args.live:
        return
    if not rows or total > CAP:
        raise SystemExit("Check exam size or cost before sending")
    if args.keys:
        from run import load_keys
        load_keys(args.keys)
    # Check availability before creating the one-use output directory.
    chat.Line(args.model, CAP, None)
    chat.RETRY_WAITS = ()
    log = journal(ROOT / "runs" / (args.exam + "-" + args.model))
    log("start", model=args.model, maximum_usd=total)
    try:
        print("USD", collect(args.model, rows, log))
    except Exception as exc:
        log("failed", error=type(exc).__name__)
        raise SystemExit(f"Stopped on {type(exc).__name__}. Preserve attempt.") from None


if __name__ == "__main__":
    main()
