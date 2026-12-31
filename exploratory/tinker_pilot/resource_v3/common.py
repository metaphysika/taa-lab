"""EXP-115 exploratory series. The campaign budget is shared by all attempts."""
import json
import os
import re
import subprocess
from pathlib import Path

from exploratory.tinker_pilot.confirmation_v2 import prepare as c
from exploratory.tinker_pilot.discovery_v2 import collect as backend
from exploratory.tinker_pilot.discovery_v2.prepare import MODEL, encode, need, read, sha

HERE = Path(__file__).resolve().parent
BASE = c.BRIEFS
SERIES = BASE / "v3-attempts"
CAP = 5_000_000_000
SCOPE = "EXP115-20261225-iterative-Tinker"
# Fixed allocations in nanodollars. Each is consumed in full at first attempt.
LIMITS = {"D1": 180_000_000, "E1": 800_000_000, "D2": 800_000_000, "D3": 800_000_000, "P1": 630_000_000,
          "G1": 430_000_000}


def verify_history():
    c.history()
    freeze = c.ROOT / "freeze.json"
    decision = c.ROOT / "confirmation-evidence/decision.json"
    need(c.digest(freeze) == "a3f699f333e4097df3d56d96d27ebe8324ec7c7ed72496a344edfa2753758daa"
         and c.digest(decision) == "f6ab3b7349ffc43a6bcd8171cc6e97cd1b6b30dcc2a6e6191a2e710ac6a117d1"
         and read(decision)["decision"] == "STOP", "C1 binding")
    c.check_files(c.HERE, read(freeze)["source"])
    c.check_files(c.ROOT, read(freeze)["files"])
    c.check_files(decision.parent, read(decision)["sources"])
    backend.sdk_guard()
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                      HF_HUB_DISABLE_TELEMETRY="1", TINKER_TELEMETRY="0")


def checkout(commit, sources):
    need(re.fullmatch("[0-9a-f]{40}", commit), "full commit")
    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", "-C", str(HERE), *args],
                                       stderr=subprocess.DEVNULL).decode().strip()
    need(git("rev-parse", "--show-prefix") == "exploratory/tinker_pilot/resource_v3/"
         and git("rev-parse", "HEAD") == commit and not git("status", "--porcelain"),
         "wrong or dirty commit")
    for name in sources:
        need(git("hash-object", "--no-filters", name) == git("rev-parse", "HEAD:./"+name),
             "source bytes differ")


def write(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def release(stage):
    return (HERE / (stage + ".sha256")).read_text(encoding="ascii").strip()


def packet(stage, files, sources, create=False):
    root = BASE / ("v3-" + stage)
    c.private(root)
    identity = json.loads(files["prices.json"])["models"] if stage=="P1" else MODEL
    freeze = dict(stage=stage, model=identity, limit=LIMITS[stage],
                  files={k:sha(v) for k,v in files.items()},
                  code={s:c.digest(HERE/s) for s in sources})
    pin = sha(encode(freeze))
    if create:
        root.mkdir(exist_ok=False)
        for k, data in files.items():
            write(root/k, data)
        write(root/"freeze.json", encode(freeze))
    else:
        need(release(stage) == pin, "release mismatch")
    need(c.digest(root/"freeze.json") == pin, "packet hash")
    c.check_files(root, freeze["files"])
    return pin


def header(stage, commit, pin, count, upload):
    need(sum(LIMITS.values()) <= CAP and all(n > 0 for n in LIMITS.values()), "campaign cap")
    receipt = read(BASE / ("v3-"+stage+"-scope.json"))
    expected = dict(campaign=SCOPE, stage=stage, commit=commit, packet=pin, model=MODEL,
                    upload=upload, replies=count, allocation=LIMITS[stage], campaign_cap=CAP,
                    reference="Chris, December 25, clarification approving iterative Tinker runs",
                    independent_review="pass")
    need(encode(receipt) == encode(expected), "stage scope or review required")
    return dict(event="start", stage=stage, commit=commit, freeze=pin, model=MODEL,
                scope_sha256=sha(encode(receipt)), cap_nano_usd=LIMITS[stage])


def destination(stage):
    c.private(SERIES)
    box = SERIES/stage
    c.private(box)
    need(not box.exists(), "attempt already claimed")
    SERIES.mkdir(exist_ok=True)
    need(all(p.name in LIMITS and p.is_dir() for p in SERIES.iterdir()), "unknown attempt")
    return box
