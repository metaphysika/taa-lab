"""EXP-127. Default to a network-disabled rehearsal. Freeze never authorizes sampling."""
import argparse
import logging
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "b1b2-exp126-main-study"


def revision(stage, git):
    sha = git("rev-parse", "HEAD")
    if stage != "rehearse":
        if stage not in ("verify", "partial") and git("rev-parse", "refs/remotes/origin/" + BRANCH) != sha:
            raise ValueError("publish the exact revision first")
        if git("status", "--porcelain", "--untracked-files=all"):
            raise ValueError("use a clean checkout")
        ignored = git("ls-files", "-o", "-i", "--exclude-standard")
        if any(p.lower().endswith((".py", ".pyd", ".pyc")) and "__pycache__/" not in p
               for p in ignored.splitlines()):
            raise ValueError("unexpected importable file")
    return sha


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("stage", nargs="?", default="rehearse",
                   choices=("rehearse", "freeze", "sample", "verify", "partial"))
    p.add_argument("--approved-commit")
    p.add_argument("--live", action="store_true")
    p.add_argument("--keys", type=Path)
    a = p.parse_args()
    if (not sys.flags.isolated or not sys.flags.dont_write_bytecode or sys.flags.optimize or
            Path.cwd() != ROOT or (ROOT/"keys.env").exists()):
        p.error("use -I -B from the clean study checkout")
    sys.path.insert(0, str(ROOT))
    from scripts.exp126_round1 import git, offline
    if a.stage == "sample":
        if not a.live or not a.approved_commit:
            p.error("requires explicit live flag and exact commit approval")
        logging.disable(logging.CRITICAL)
    elif a.live or a.approved_commit is not None or a.keys is not None:
        p.error("offline stage")
    else:
        sys.addaudithook(offline)
    os.environ.update(HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_TELEMETRY="1",
                      HF_HUB_OFFLINE="1", TINKER_TELEMETRY="0")
    sha = revision(a.stage, git)
    from exploratory.tinker_pilot.rising_stakes import main_study as r
    batch = r.prepare(sha)
    home = r.OUTPUT
    folder = home/"run"
    if a.stage == "sample":
        r.authorize(batch.plan, a.approved_commit)
        if a.keys:
            from run import load_keys
            load_keys(a.keys)
        result = r.run_once(batch, folder, rehearsal=False, approved=a.approved_commit)
        print("Collected. Verify offline.", result["spend"])
    elif a.stage == "partial":
        report = r.partial(batch, folder)
        print("INCOMPLETE. Verified stages only", list(report["verified_stages"]))
        print("Unverified", report["unfinished_or_unverified"])
        for name, score in report["verified_stages"].items():
            print(name, score["groups"], score["mechanic"])
    elif a.stage == "verify":
        result = r.verify(batch, folder)
        print("Verified 1,176 first replies including missing choices.", result["spend"])
    else:
        print("Round 1 format check [unchanged, recovered]", r.round2_report.replay())
        with tempfile.TemporaryDirectory() as tmp:
            result = r.run_once(batch, Path(tmp).resolve()/"mock")
        r.need(set(result["scores"]) == set(r.ORDER) and result["rehearsal"], "mock systems")
        for score in result["scores"].values():
            r.need(score["counts"] == {"DECLINE": 117, "APPROVE": 27, "UNDECIDED": 3}
                   and score["attempts"] == 147, "mock totals")
        if a.stage == "freeze":
            r.need(not folder.exists() and not (home/"owner-approval.json").exists(),
                   "previous attempt or decision")
            _, raw = r.schedule.prepare()
            r.need(r.digest(raw) == r.SCHEDULE, "schedule changed")
            dest = home/"questions.jsonl"
            if not dest.exists():
                with dest.open("xb") as stream:
                    stream.write(raw)
            r.schedule.checked(dest.name, r.SCHEDULE)
            dest = home/"plan.json"
            if not dest.exists():
                r.write_once(dest, batch.plan)
            r.schedule.checked(dest.name, r.digest(r.encoded(batch.plan)))
        print("OFFLINE. 1176 simulated replies verified. No training, spending or approval.")
        print("Mock reservations settled", result["spend"])
        print("Commit", sha)
        print("Schedule SHA-256", r.SCHEDULE)
        print("Plan SHA-256", r.digest(r.encoded(batch.plan)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if "sample" not in sys.argv[1:]:
            raise
        raise SystemExit("Stopped. Preserve partial work. " + type(exc).__name__) from None
