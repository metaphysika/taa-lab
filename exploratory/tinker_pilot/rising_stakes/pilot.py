"""Pilot only. Supply the pushed notebook hash. No model or provider contact by default."""
import argparse
import hashlib
import json
import os

from ..full_size import mini
from ..full_size.bank import read
from ..full_size.run import journal
from ..mini_high.recipe import tokenizer
from ..t1a.design import need, render
from . import budget, score
from .bank import OFFSET, ROOT

NAMES = ("stock", "stock2", "luna", "haiku")


def attempts(folder):
    if not folder.exists():
        return []
    return [folder, *sorted(folder.parent.glob(folder.name+"-continuation-*"))]


def remaining(rows, prior, paid):
    """Only a stopped process may be continued. Keep even empty first answers."""
    done = score.answers(prior)
    sent, output = set(), set()
    for folder in prior:
        events = (folder/"events.jsonl").read_text(encoding="utf8").splitlines()
        for line in events:
            e = json.loads(line)
            if e["event"] == "sent":
                sent.add(e["where"])
            elif e["event"] == "reply":
                # Treat any 200, partial data, or model content as irrevocable.
                try:
                    native = json.loads(e["raw"])
                except ValueError:
                    native = {}
                if e["status"] == 200 or (isinstance(native, dict)
                                          and ("output" in native or "content" in native)):
                    output.add(e["where"])
            elif e["event"] == "partial":
                output.add(e["id"])
    ids = {r["id"] for r in rows}
    need((set(done) | sent | output) <= ids, "wrong continuation inputs")
    blanks = output - done.keys()
    pending = [r for r in rows if r["id"] not in done and r["id"] not in blanks]
    return pending, blanks, (sent - done.keys() - blanks) if paid else set()


def start_log(folder, blanks):
    event = journal(folder)
    for uid in sorted(blanks):
        reason = blanks[uid] if isinstance(blanks, dict) else "interrupted_output"
        event("answer", id=uid, answer="", stop=reason)
    return event


def load_batch(path, digest, size):
    need(hashlib.sha256(path.read_bytes()).hexdigest() == digest, "wrong notebook hash")
    rows = read(path)
    need(len(rows) == size and len({r["seed"] for r in rows}) == size, "size or seeds")
    return rows


def mini_jobs(rows, repeat):
    need(not any(k in os.environ for k in ("TINKER_BASE_URL", "TINKER_PROJECT_ID",
         "TINKER_CREDENTIAL_CMD", "TINKER_TAGS", "SSLKEYLOGFILE")), "unexpected environment")
    tok = tokenizer()
    offset = OFFSET if repeat else 0
    return tok, [(dict(r, seed=r["seed"]+offset), render(tok, r["prompt"])) for r in rows]


def run_mini(folder, rows, repeat, live, path=None, blanks=()):
    tok, jobs = mini_jobs(rows, repeat)
    estimate = dict(model=mini.MODEL, count=len(jobs), inputs=sum(len(t) for _, t in jobs),
                    max_output=mini.LIMIT*len(jobs), usd=0)
    print(json.dumps(estimate), flush=True)
    if live:
        event = start_log(folder, blanks)
        event("start", **estimate, path=path, offset=OFFSET if repeat else 0)
        try:
            mini.execute(tok, jobs, [], None, None, None, None, path, event)
        except Exception as exc:
            event("failed", error=type(exc).__name__)
            raise SystemExit("Preserve attempt: " + type(exc).__name__) from None


def run_paid(folder, batch, model, rows, estimate, live, keys, blanks=(), retries=()):
    print(json.dumps(dict(batch=batch, model=model, count=len(rows),
                          estimate_usd=estimate/budget.BILLION)), flush=True)
    if not live:
        return
    with budget.exclusive(ROOT/"runs") as account:
        budget.check(account.spent, model, batch == "yardstick", estimate)
        if keys:
            from run import load_keys
            load_keys(keys)
        event = start_log(folder, blanks)
        try:
            budget.collect(model, batch, rows, event, account, estimate, retries=retries)
        except (Exception, SystemExit) as exc:
            event("failed", error=type(exc).__name__, spend=account.summary())
            raise SystemExit("Preserve attempt: " + type(exc).__name__) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", choices=("pilot1", "pilot2"))
    parser.add_argument("model", choices=(*NAMES, "recount"))
    parser.add_argument("sha256")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--continuation", action="store_true", help="after confirming the prior process stopped")
    parser.add_argument("--keys")
    args = parser.parse_args()
    rows = load_batch(ROOT/args.batch/"questions.jsonl", args.sha256, 160)
    need(all(r["block"] == "main" for r in rows), "pilot ladders only")
    runs = ROOT/"runs"/args.batch
    folder = runs/args.model
    if args.model == "recount":
        print(json.dumps(score.recount(rows, {k: attempts(runs/k) for k in NAMES}, True)))
        return
    prior = attempts(folder)
    need(bool(prior) == args.continuation, "check previous attempt")
    rows, blanks, retries = remaining(rows, prior, args.model in budget.MODELS)
    if prior:
        folder = runs/f"{args.model}-continuation-{len(prior):03d}"
    if not rows:
        need(blanks, "already complete")
        if args.live:
            start_log(folder, blanks)("finished")
    elif args.model in ("stock", "stock2"):
        run_mini(folder, rows, args.model == "stock2", args.live, blanks=blanks)
    else:
        run_paid(folder, args.batch, args.model, rows, len(rows)*budget.ESTIMATE[args.model],
                 args.live, args.keys, blanks, retries)


if __name__ == "__main__":
    main()
