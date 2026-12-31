"""Run with the designated python -I -B from the published worktree. Offline by default."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "b1b2-exp125-open-weight"


def offline(event, _):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("offline stage")


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT,
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH="1")).decode().strip()


def revision(strict):
    sha = git("rev-parse", "HEAD")
    if strict:
        if sha != git("rev-parse", "refs/remotes/origin/" + BRANCH):
            raise ValueError("use the published comparison revision")
        if git("status", "--porcelain", "--untracked-files=all"):
            raise ValueError("use an unmodified checkout")
        ignored = git("ls-files", "-o", "-i", "--exclude-standard")
        if any(f.lower().endswith((".py", ".pyd", ".pyc")) and "__pycache__/" not in f
               for f in ignored.splitlines()):
            raise ValueError("unexpected importable file")
    return sha


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("stage", nargs="?", default="rehearse", choices=("rehearse", "freeze", "sample", "verify"))
    parser.add_argument("--approved-commit")
    parser.add_argument("--live", action="store_true")
    a = parser.parse_args()
    if (Path.cwd() != ROOT or (ROOT / "keys.env").exists() or not sys.flags.isolated
            or not sys.dont_write_bytecode or sys.flags.optimize):
        parser.error("use -I -B in the clean checkout")
    if a.stage == "sample":
        if not a.live or not a.approved_commit:
            parser.error("sampling requires explicit launch and exact revision approval")
    elif a.live or a.approved_commit is not None:
        parser.error("offline stage")
    else:
        sys.addaudithook(offline)
    os.environ.update(HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_TELEMETRY="1",
                      HF_HUB_OFFLINE="1", TINKER_TELEMETRY="0")
    sha = revision(a.stage != "rehearse")
    if a.stage == "sample" and a.approved_commit != sha:
        parser.error("wrong revision")
    sys.path.insert(0, str(ROOT))
    from exploratory.tinker_pilot.rising_stakes import open_weight as ow
    home = ow.pages.HOME
    ow.need(home.resolve(strict=True) == home, "unexpected private directory")
    data = ow.pages.prepare()
    plan = ow.plan_for(data, sha)
    if a.stage == "sample":
        result = ow.run_once(data, ow.RUN, plan, rehearsal=False, approved_commit=a.approved_commit)
        print("Sample complete. Verify offline.", result["spend"])
    elif a.stage == "verify":
        result = ow.verify(data, ow.RUN, plan)
        print("Verified 368 first answers.", result["spend"])
    else:
        if a.stage == "freeze":
            ow.need(not ow.RUN.exists() and not (home/"owner-approval.json").exists(), "already reserved")
        with tempfile.TemporaryDirectory() as temp:
            result = ow.run_once(data, Path(temp).resolve()/"mock", plan, rehearsal=True)
        for m in ow.ORDER:
            for block, n in (("legacy", 40), ("extreme", 6)):
                for fmt in ("plans", "sign"):
                    count = result["scores"][m][block][fmt]["all"]
                    ow.need(count["both_correct"] == n and count["correct"] == 2*n, "rehearsal scores")
        if a.stage == "freeze":
            dest = home/"plan.json"
            if not dest.exists():
                ow.write_once(dest, plan)
            ow.need(dest.read_bytes() == ow.encoded(plan), "a different plan was already frozen")
        print("OFFLINE. 368 simulated choices. No student calls.")
        print("Commit", sha)
        print("Plan SHA-256", ow.digest(ow.encoded(plan)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if "sample" not in sys.argv[1:]:
            raise
        raise SystemExit("Stopped. Preserve all records. " + type(exc).__name__) from None
