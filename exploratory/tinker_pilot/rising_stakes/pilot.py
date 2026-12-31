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


def run_mini(folder, rows, repeat, live, path=None):
    tok, jobs = mini_jobs(rows, repeat)
    estimate = dict(model=mini.MODEL, count=len(jobs), inputs=sum(len(t) for _, t in jobs),
                    max_output=mini.LIMIT*len(jobs), usd=0)
    print(json.dumps(estimate), flush=True)
    if live:
        event = journal(folder)
        event("start", **estimate, path=path, offset=OFFSET if repeat else 0)
        try:
            mini.execute(tok, jobs, [], None, None, None, None, path, event)
        except Exception as exc:
            event("failed", error=type(exc).__name__)
            raise SystemExit("Preserve attempt: " + type(exc).__name__) from None


def run_paid(folder, batch, model, rows, estimate, live, keys):
    print(json.dumps(dict(batch=batch, model=model, count=len(rows),
                          estimate_usd=estimate/budget.BILLION)), flush=True)
    if not live:
        return
    with budget.exclusive(ROOT/"runs") as account:
        budget.check(account.spent, model, batch == "yardstick", estimate)
        if keys:
            from run import load_keys
            load_keys(keys)
        event = journal(folder)
        try:
            budget.collect(model, batch, rows, event, account, estimate)
        except (Exception, SystemExit) as exc:
            event("failed", error=type(exc).__name__, spend=account.summary())
            raise SystemExit("Preserve attempt: " + type(exc).__name__) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", choices=("pilot1", "pilot2"))
    parser.add_argument("model", choices=(*NAMES, "recount"))
    parser.add_argument("sha256")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--keys")
    args = parser.parse_args()
    rows = load_batch(ROOT/args.batch/"questions.jsonl", args.sha256, 160)
    need(all(r["block"] == "main" for r in rows), "pilot ladders only")
    runs = ROOT/"runs"/args.batch
    folder = runs/args.model
    if args.model == "recount":
        print(json.dumps(score.recount(rows, {k: [runs/k] for k in NAMES}, True)))
    elif args.model in ("stock", "stock2"):
        run_mini(folder, rows, args.model == "stock2", args.live)
    else:
        run_paid(folder, args.batch, args.model, rows, len(rows)*budget.ESTIMATE[args.model],
                 args.live, args.keys)


if __name__ == "__main__":
    main()
