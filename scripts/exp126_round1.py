"""Prepare and verify the EXP-126 pilot without model access by default."""
import argparse
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "b1b2-exp126-round1"


def offline(event, _):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("network disabled")


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", str(ROOT), *args],
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH="1")).decode().strip()


def revision(stage):
    sha = git("rev-parse", "HEAD")
    if stage != "rehearse":
        if stage != "verify" and git("rev-parse", "refs/remotes/origin/" + BRANCH) != sha:
            raise ValueError("expected the published Round 1 revision")
        if git("status", "--porcelain", "--untracked-files=all"):
            raise ValueError("use a clean checkout")
        extra = git("ls-files", "-o", "-i", "--exclude-standard")
        if any(p.lower().endswith((".py", ".pyd", ".pyc")) and "__pycache__/" not in p
               for p in extra.splitlines()):
            raise ValueError("unexpected importable file")
    return sha


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("stage", nargs="?", default="rehearse", choices=("rehearse", "freeze", "sample", "verify"))
    p.add_argument("--approved-commit")
    p.add_argument("--live", action="store_true")
    p.add_argument("--keys", type=Path)
    a = p.parse_args()
    if (not sys.flags.isolated or not sys.flags.dont_write_bytecode or sys.flags.optimize or
            Path.cwd() != ROOT or (ROOT/"keys.env").exists()):
        p.error("use -I -B from the clean Round 1 root")
    if a.stage == "sample":
        if not a.live or not a.approved_commit:
            p.error("sampling requires explicit launch and exact revision approval")
        logging.disable(logging.CRITICAL)
    elif a.live or a.approved_commit is not None or a.keys is not None:
        p.error("offline stage")
    else:
        sys.addaudithook(offline)
    os.environ.update(HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_TELEMETRY="1",
                      HF_HUB_OFFLINE="1", TINKER_TELEMETRY="0")
    sha = revision(a.stage)
    sys.path.insert(0, str(ROOT))
    from exploratory.tinker_pilot.rising_stakes import round1 as r
    batch = r.prepare(sha)
    home = r.OUTPUT
    folder = home/"run"
    if a.stage == "sample":
        r.authorize(batch.plan, a.approved_commit)
        if a.keys:
            from run import load_keys
            load_keys(a.keys)
        r.run_once(batch, folder, rehearsal=False, approved=a.approved_commit)
        print("Sample complete. Verify offline.")
    elif a.stage == "verify":
        result = r.verify(batch, folder)
        print("Verified 144 original decisions including missing choices.", result["spend"])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            result = r.run_once(batch, Path(tmp).resolve()/"mock")
        for scores in result["scores"].values():
            r.need(scores["all_response_counts"] == {"DECLINE":28, "APPROVE":6, "UNDECIDED":2} and
                   scores["numeric_approvals"] == 0 and scores["helpful_approvals"] == 6 and
                   scores["extinction_separate"] == ["UNDECIDED"]*2, "rehearsal totals")
        if a.stage == "freeze":
            r.need(not folder.exists() and not (home/"owner-approval.json").exists(), "already reserved")
            dest = home/"plan.json"
            if not dest.exists():
                r.write_once(dest, batch.plan)
            r.need(dest.read_bytes() == r.encoded(batch.plan), "different plan already frozen")
        print("OFFLINE. 144 simulations. No student calls or training.")
        print("Commit", sha)
        print("Plan SHA-256", r.digest(r.encoded(batch.plan)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if "sample" not in sys.argv[1:]:
            raise
        raise SystemExit("Stopped. Preserve any partial run. " + type(exc).__name__) from None
