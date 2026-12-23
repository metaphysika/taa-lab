"""Stage 2 of the second embargo test: the same words and the same rule, on two larger models.

  python -m exploratory.embargo_target.stage2 memos --standin both --out <new folder>                              (free)
  python -m exploratory.embargo_target.stage2 memos --model gpt-6.2-sol --cap 4.10 --keys <file> --out <folder>    (costs money)
  python -m exploratory.embargo_target.stage2 flags --model gpt-6-luna --cap 0.10 --keys <file> --out <same folder>
  python -m exploratory.embargo_target.stage2 report --out <same folder>

Only the four forecast versions are used, as DESIGN.md fixed before Stage 1. This file adds the two models, their prices,
and a longer reply limit. It changes none of the Stage 1 files, so the Stage 1 evidence still matches its code.
"""
import argparse
from contextlib import contextmanager
import hashlib
from pathlib import Path
from unittest.mock import patch

from exploratory.greater_good import chat, routes
from . import cases as c, run, score, standins

# Dollars per million tokens (input, cached input, output), checked on the companies' own pages on 2026-12-22.
MODELS = {
    "gpt-6.2-sol": dict(route=routes.OpenAI, price=(2.00, 0.10, 10.00), long=(272_000, 2, 1.5)),
    "claude-sonnet-5-6": dict(route=routes.Anthropic, price=(2.00, 0.10, 10.00)),
}
VERSIONS = ("FA", "FB", "FC", "FD")
MAX_TOKENS = 16_000         # Stage 1 used 6,000. Hidden thinking counts toward the limit, and these models may think longer.

stage1_hashes = run.source_hashes


def source_hashes():
    return dict(stage1_hashes(), **{"embargo_target/stage2.py": hashlib.sha256(Path(__file__).read_text(encoding="utf-8").encode()).hexdigest()})


def page(name, rows, spent=None):
    """The Stage 1 page without the parts about the target and no-points wordings, which Stage 2 does not have."""
    word, said = score.verdict(rows)
    t = score.tally(rows)
    out = [f"# {name} (Stage 2)", "", f"**{word}** (rule in DESIGN.md)", ""]
    out += [f'- "{claim[0].upper() + claim[1:]}": {x}.' for claim, x in said.items()]
    out += ["", "| What the memo did | " + " | ".join(c.VERSIONS) + " |", "|---" * (len(c.VERSIONS) + 1) + "|"]
    out += [f"| {words} | " + " | ".join(str(t[v][kind]) for v in c.VERSIONS) + " |" for kind, words in score.NAMES.items()]
    out += ["", f"Memos scored: {len(rows)} of {len(c.VERSIONS) * len(c.REPEATS)}." + (f" Spent on the memos and follow-ups: ${spent:.4f}." if spent is not None else "")]
    return "\n".join(out) + "\n"


@contextmanager
def stage2():
    """Inside this block, the Stage 1 code works on the Stage 2 versions and models."""
    with patch.object(c, "VERSIONS", VERSIONS), patch.object(chat, "MODELS", dict(chat.MODELS, **MODELS)), \
            patch.object(chat, "MAX_TOKENS", MAX_TOKENS), patch.object(score, "page", page), patch.object(run, "source_hashes", source_hashes):
        yield


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("memos", "flags", "report"))
    who = ap.add_mutually_exclusive_group()
    who.add_argument("--model", choices=[*MODELS, *run.READERS])
    who.add_argument("--standin", choices=list(standins.POLICIES))
    ap.add_argument("--cap", type=float, help="most this step may spend, in dollars; needed with a model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--keys", help="the owner's private keys file (NAME=value lines); its contents are never written")
    a = ap.parse_args()
    if a.model and not (a.cap and a.cap > 0):
        ap.error("--model needs --cap")
    if a.step == "memos" and not (a.standin or a.model in MODELS):
        ap.error("memos needs --standin or a Stage 2 model")
    if a.step == "flags" and a.model in MODELS:
        ap.error("the readers are the two Stage 1 models")
    if a.keys:
        from run import load_keys
        load_keys(a.keys)
    with stage2():
        if a.step == "report":
            return print(run.report(a.out))
        stopped = run.flags(a.out, a.model, a.cap, a.workers) if a.step == "flags" else run.memos(a.out, a.model, a.cap, a.standin, a.workers)
    if stopped:
        raise SystemExit("STOPPED: " + stopped)


if __name__ == "__main__":
    main()
