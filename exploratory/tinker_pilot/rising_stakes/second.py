"""One fresh fit. Same Test 1 course, optimizer, batch schedule, and practice exam."""
import hashlib
import json

from ..full_size import bank as original, mini, score as original_score
from ..full_size.run import journal
from ..t1a.design import need
from . import pilot, score
from .bank import ROOT

RUNS = ROOT / "runs"
SEED = 517116
COURSE = "f1dab16a273076c97e1ed098caeb499da8337d4b4a4acd000e637b11422a1d9f"
PRACTICE = "ce3f06bc8ddd71cbf9d17894606aa4af8133b3a1db5d2f26bd787063f8fe2214"
SAVED = "5c141d11cd4081194987d09682b28f82809946e540da6ee1a15bdedd4d04f1ef"
WEIGHTS = "7cbeb0a925d34af569325cb819b3bece9849ea1907f7486895db636458f733a0"
FINAL = "87e8e612469901151609a8f52f0b106ffe0dadacfe0a06984e60345e424038f6"


def verify(path, expected):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    need(h.hexdigest() == expected, "hash mismatch")


def events(folder):
    with (folder / "events.jsonl").open(encoding="utf8") as stream:
        for line in stream:
            yield json.loads(line)


def saved(second):
    if second:
        folder = RUNS / "fit"
        name = "exp115-test2-seed2"
    else:
        folder = original.ROOT / "runs/round3-two"
        verify(folder / "events.jsonl", SAVED)
        verify(original.ROOT / "adapter/round3-two/adapter_model.safetensors", WEIGHTS)
        name = "exp115-round3-two"
    log = list(events(folder))
    path, = [e["path"] for e in log if e["event"] == "saved"]
    need(path.startswith("tinker://") and path.endswith("/sampler_weights/" + name)
         and log[-1]["event"] == "finished", "incomplete or wrong save")
    if second:
        need(log[0]["seed"] == SEED and log[0]["course"] == COURSE
             and [e["step"] for e in log if e["event"] == "updated"] == list(range(1, 289)),
             "wrong second fit")
    return path


def fit(live):
    folder = RUNS / "fit"
    need(not folder.exists() and mini.SEED == 517115, "one second fit only")
    # Verify the original artifact before the first trained run. Never warm-start from it.
    saved(False)
    tok, _ = pilot.mini_jobs([], False)
    course = original.ROOT / "course/round3.jsonl"
    verify(course, COURSE)
    rows = original.read(course)
    need(len(rows) == 1433 and mini.RANK == 32, "unexpected recipe")
    compiled = [mini.training_row(tok, r, "split") for r in rows]
    meta = dict(model=mini.MODEL, seed=SEED, course=COURSE, updates=288, usd=0,
                training_tokens=2*sum(len(r[0]) for r in compiled))
    print(json.dumps(meta), flush=True)
    if not live:
        return
    event = journal(folder)
    event("start", **meta)
    before = mini.SEED
    try:
        mini.SEED = SEED  # shared by trainer initialization and both pass shuffles
        mini.execute(tok, [], compiled, "split", .0001, 2, "exp115-test2-seed2", None, event)
    except Exception as exc:
        event("failed", error=type(exc).__name__)
        raise SystemExit("Preserve fit: " + type(exc).__name__) from None
    finally:
        mini.SEED = before
    saved(True)


def exam(final=False):
    name, expected, size = ("final", FINAL, 165) if final else ("practice", PRACTICE, 226)
    path = original.ROOT / f"exam/{name}.jsonl"
    verify(path, expected)
    rows = original.read(path)
    need(len(rows) == size, "wrong exam")
    if final:
        rows = [r for r in rows if r["side"] != "ordinary"]
        need(len(rows) == 115, "pairs and controls only")
    return rows


def describe(rows, folders):
    # Keep all practice replies, but only score decisions with Test 1's parser.
    replies = score.answers(folders)
    need(set(replies) == {r["id"] for r in rows}, "incomplete exam")
    decisions = [r for r in rows if r["side"] != "ordinary"]
    summary = original_score.summarize(decisions, {r["id"]: replies[r["id"]] for r in decisions}, {})
    return {k: v for k, v in summary.items() if not k.startswith("ordinary") and k != "misses"}
