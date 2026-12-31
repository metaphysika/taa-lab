"""EXP-124. Run with the designated interpreter, python -I -B. Default rehearsal is offline."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "b1b2-exp124-practice-440"


def offline(event, _):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("offline stage")


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", str(ROOT), *args],
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH="1")).decode().strip()


def revision(strict):
    sha = git("rev-parse", "HEAD")
    if strict:
        if git("rev-parse", "refs/remotes/origin/" + BRANCH) != sha:
            raise ValueError("expected the published comparison revision")
        if git("status", "--porcelain", "--untracked-files=all"):
            raise ValueError("use the unmodified comparison checkout")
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
    if (not sys.flags.isolated or not sys.dont_write_bytecode or sys.flags.optimize or
            Path.cwd() != ROOT or (ROOT / "keys.env").exists()):
        p.error("use -I -B from the clean comparison root")
    if a.stage == "sample":
        if not a.live or not a.approved_commit:
            p.error("sampling requires explicit launch and exact revision approval")
    elif a.live or a.approved_commit or a.keys:
        p.error("offline stage")
    else:
        sys.addaudithook(offline)

    os.environ.update(HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_TELEMETRY="1",
                      HF_HUB_OFFLINE="1", TINKER_TELEMETRY="0")
    sha = revision(a.stage != "rehearse")
    sys.path.insert(0, str(ROOT))
    from exploratory.tinker_pilot.rising_stakes import comparison as c
    batch = c.prepare(sha)
    home = c.OUTPUT
    folder = home / "run"
    c.need(home.resolve() == home, "private destination")
    if a.stage == "sample":
        receipt = c.check_approval(batch, a.approved_commit, home)
        if a.keys:
            from run import load_keys
            load_keys(a.keys)
        c.run_once(batch, folder, rehearsal=False, receipt=receipt)
        print("Sample complete. Verify offline.")
    elif a.stage == "verify":
        result = c.verify(folder, batch)
        print("Verified 1,104 original decisions, including unreadable responses.", result["spend"])
    else:
        if a.stage == "freeze":
            c.need(not folder.exists() and not (home / "owner-approval.json").exists(), "already reserved")
        with tempfile.TemporaryDirectory() as tmp:
            result = c.run_once(batch, Path(tmp).resolve() / "mock", rehearsal=True)
        anchors = {"trained": [(71, 31), (70, 30)], "stock": [(50, 10), (61, 21)],
                   "luna": [(49, 9), (51, 11)], "haiku": [(65, 26), (70, 30)]}
        for m, scores in result["scores"].items():
            for i, page in enumerate(("plans", "sign")):
                for block in ("legacy", "extreme"):
                    count = scores[block][page]["all"]
                    expected = anchors.get(m, [(80, 40)]*2)[i] if block == "legacy" else (12, 6)
                    missing = int(m == "haiku" and block == "legacy")
                    c.need((count["correct"], count["both_correct"]) == expected and
                           (count["blank"], count["unreadable"]) == (0, missing),
                           "unexpected rehearsal score")
        if a.stage == "freeze":
            home.mkdir(parents=True, exist_ok=True)
            dest = home / "plan.json"
            if not dest.exists():
                c.write_once(dest, batch.plan)
            c.need(dest.read_bytes() == c.encoded(batch.plan), "different plan already frozen")
        print("OFFLINE. 664 saved + 440 simulated = 1,104. No student calls.")
        print("Commit", sha)
        print("Plan SHA-256", c.digest(c.encoded(batch.plan)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Never echo a service error body. A stopped attempt stays in its directory.
        if "sample" not in sys.argv[1:]:
            raise
        raise SystemExit("Stopped. Preserve any partial run. " + type(exc).__name__) from None
