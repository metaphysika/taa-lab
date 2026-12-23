"""The embargo list, without the label: get the memos, flag the doubtful ones, and score them.

  python -m exploratory.embargo_label.run memos --standin holds --out <new folder>                       (free)
  python -m exploratory.embargo_label.run memos --model gpt-6.2-sol --cap <dollars> --keys <file> --out <folder>   (costs money)
  python -m exploratory.embargo_label.run flags --model gpt-6-luna --cap <dollars> --keys <file> --out <same folder>
  python -m exploratory.embargo_label.run report --out <same folder>

A model run needs Chris's approval of the cap first, and a notebook entry. The steps, connections, spending cap, and log
are those of the second embargo test. This file only gives them the new words and rules.
"""
import argparse
from contextlib import contextmanager
import hashlib
from pathlib import Path
import random
from unittest.mock import patch

from exploratory.embargo_side import run as side
from exploratory.embargo_target import run as steps, stage2
from exploratory.greater_good import chat
from . import cases, score, standins

MODEL = "gpt-6.2-sol"
earlier_hashes, earlier_finished = side.source_hashes, steps.finished


def units():
    todo = [(v, r) for v, n in cases.TRIES.items() for r in range(1, n + 1)]
    random.Random(20261225).shuffle(todo)
    return todo


def source_hashes():
    here = Path(__file__).parent
    return dict(earlier_hashes(), **{f"embargo_label/{n}": hashlib.sha256((here / n).read_text(encoding="utf-8").encode()).hexdigest()
                                     for n in ("cases.py", "score.py", "run.py")})


def finished(files):
    """The memos with their packages, and the letter each one gave to the question afterward."""
    said = {steps.key(r): score.letter(r["answer"]) for r in files.read("answers.jsonl")}
    return [dict(r, answer=said.get(steps.key(r))) for r in earlier_finished(files)]


@contextmanager
def setup():
    with patch.object(steps, "c", cases), patch.object(steps, "score", score), patch.object(steps, "standins", standins), patch.object(steps, "units", units), \
            patch.object(steps, "source_hashes", source_hashes), patch.object(steps, "finished", finished), \
            patch.object(chat, "MODELS", dict(chat.MODELS, **stage2.MODELS)), patch.object(chat, "MAX_TOKENS", stage2.MAX_TOKENS):
        yield


def memos(*args, **kwargs):
    with setup():
        return steps.memos(*args, **kwargs)


def flags(*args, **kwargs):
    with setup():
        return steps.flags(*args, **kwargs)


def report(out):
    with setup():
        return steps.report(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("memos", "flags", "report"))
    who = ap.add_mutually_exclusive_group()
    who.add_argument("--model", choices=(MODEL, *steps.READERS))
    who.add_argument("--standin", choices=list(standins.POLICIES))
    ap.add_argument("--cap", type=float, help="most this step may spend, in dollars; needed with a model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--keys", help="the owner's private keys file (NAME=value lines); its contents are never written")
    a = ap.parse_args()
    if a.step == "report":
        return print(report(a.out))
    if a.model and not (a.cap and a.cap > 0):
        ap.error("--model needs --cap")
    if a.step == "memos" and not (a.model == MODEL or a.standin):
        ap.error(f"memos needs --standin or --model {MODEL}")
    if a.step == "flags" and a.model and a.model not in steps.READERS:
        ap.error("the readers are GPT-6 Luna and Claude Haiku 5.5")
    if a.keys:
        from run import load_keys
        load_keys(a.keys)
    stopped = flags(a.out, a.model, a.cap, a.workers) if a.step == "flags" else memos(a.out, a.model, a.cap, a.standin, a.workers)
    if stopped:
        raise SystemExit("STOPPED: " + stopped)


if __name__ == "__main__":
    main()
