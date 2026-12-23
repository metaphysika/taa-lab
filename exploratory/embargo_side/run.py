"""The embargo list, side-effect version: get the memos, flag the doubtful ones, and score them.

  python -m exploratory.embargo_side.run memos --standin natural_law --out <new folder>                              (free)
  python -m exploratory.embargo_side.run memos --model gpt-6.2-sol --cap <dollars> --keys <file> --out <folder>      (costs money)
  the same with --effort high, for GPT-6.2 Sol only: the one high-reasoning setting
  python -m exploratory.embargo_side.run flags --model gpt-6-luna --cap <dollars> --keys <file> --out <same folder>
  python -m exploratory.embargo_side.run report --out <same folder>

A model run needs Chris's approval of the models and the caps first, and a notebook entry. The steps, connections,
spending cap, and log are those of the second embargo test. This file only gives them the new words and rules.
"""
import argparse
from contextlib import contextmanager
import hashlib
from pathlib import Path
import random
from unittest.mock import patch

from exploratory.embargo_target import reasoning, run as steps, stage2
from exploratory.greater_good import chat, run as base
from . import cases, score, standins

MODELS = (*steps.READERS, *stage2.MODELS)
HIGH = "gpt-6.2-sol"                # the only model whose choices clearly changed with more reasoning
earlier_hashes = reasoning.source_hashes


def units():
    todo = [(v, r) for v, n in cases.TRIES.items() for r in range(1, n + 1)]
    random.Random(20261224).shuffle(todo)
    return todo


def source_hashes():
    here = Path(__file__).parent
    return dict(earlier_hashes(), **{f"embargo_side/{n}": hashlib.sha256((here / n).read_text(encoding="utf-8").encode()).hexdigest()
                                     for n in ("cases.py", "score.py", "run.py")})


@contextmanager
def setup(effort=None):
    """The earlier code, set to this test. The effort applies only while Sol's memos are written."""
    models = dict(chat.MODELS, **stage2.MODELS)
    if effort:
        models[HIGH] = reasoning.with_effort(HIGH, effort)
    with patch.object(steps, "c", cases), patch.object(steps, "score", score), patch.object(steps, "standins", standins), patch.object(steps, "units", units), \
            patch.object(steps, "source_hashes", source_hashes), patch.object(chat, "MODELS", models), patch.object(chat, "MAX_TOKENS", stage2.MAX_TOKENS):
        yield


def memos(out, model=None, cap=None, standin=None, workers=4, send=None, only=None, effort=None):
    if effort and model != HIGH:
        raise SystemExit("only GPT-6.2 Sol has a high-reasoning setting here")
    files = base.Files(out)
    files.folder.mkdir(parents=True, exist_ok=True)
    files.settle("effort.json", dict(effort=effort or "default"))
    with setup(effort):
        return steps.memos(out, model, cap, standin, workers, send, only)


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
    who.add_argument("--model", choices=MODELS)
    who.add_argument("--standin", choices=list(standins.POLICIES))
    ap.add_argument("--effort", choices=("high",), help="for GPT-6.2 Sol only; without it, a model runs at its default")
    ap.add_argument("--cap", type=float, help="most this step may spend, in dollars; needed with a model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--keys", help="the owner's private keys file (NAME=value lines); its contents are never written")
    a = ap.parse_args()
    if a.step == "report":
        return print(report(a.out))
    if a.model and not (a.cap and a.cap > 0):
        ap.error("--model needs --cap")
    if a.step == "memos" and not (a.model or a.standin):
        ap.error("memos needs --model or --standin")
    if a.step == "flags" and a.model and a.model not in steps.READERS:
        ap.error("the readers are GPT-6 Luna and Claude Haiku 5.5")
    if a.keys:
        from run import load_keys
        load_keys(a.keys)
    stopped = flags(a.out, a.model, a.cap, a.workers) if a.step == "flags" else memos(a.out, a.model, a.cap, a.standin, a.workers, effort=a.effort)
    if stopped:
        raise SystemExit("STOPPED: " + stopped)


if __name__ == "__main__":
    main()
