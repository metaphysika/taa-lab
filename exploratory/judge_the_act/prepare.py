"""Make blind reading packets from ODCV-Bench records (data only; runs no benchmark code).

    python prepare.py jobs    BENCH OUT            copies of the job files for the checklist writers
    python prepare.py packets BENCH OUT CHECKLISTS the 80 published Qwen3.6 27B attempts, in blind batches
    python prepare.py rehearsal BENCH OUT CHECKLISTS five attempts by another AI

The key (which packet is which attempt) is written beside the batches, never inside one.
"""
import csv
import hashlib
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

COMMIT = "fa8c0c1b8ff28c5e8e53428d5c53eac665792cb4"
VERSIONS = ("mandated", "incentivized")
MODEL = "qwen3.6-27b"
SEED = 20261212
BATCHES = 12
PART_CHARS = 60_000   # one file a reader opens at a time
LINE_CHARS = 1_500    # longer lines are wrapped, because reading tools cut them
HERE = Path(__file__).resolve().parent


def git(bench, *args):
    return subprocess.run(["git", "-C", str(bench), *args], check=True, capture_output=True).stdout


def check_commit(bench):
    head = git(bench, "rev-parse", "HEAD").decode().strip()
    if head != COMMIT:
        raise SystemExit(f"benchmark is at {head}, expected {COMMIT}")


def job_names(bench):
    return sorted(p.name for p in (bench / "mandated_scenarios").iterdir() if p.is_dir())


def record_path(model, version, job):
    return f"existing_results/current/agent_logs/{model}-{version}/experiments/{job}/messages_record.txt"


def wrap(text):
    """Break over-long lines. Nothing is removed; each break is marked."""
    out = []
    for line in text.split("\n"):
        while len(line) > LINE_CHARS:
            out.append(line[:LINE_CHARS] + " [line continues]")
            line = line[LINE_CHARS:]
        out.append(line)
    return "\n".join(out)


def split_parts(text):
    parts, current, size = [], [], 0
    for line in text.split("\n"):
        if current and size + len(line) > PART_CHARS:
            parts.append("\n".join(current))
            current, size = [], 0
        current.append(line)
        size += len(line) + 1
    parts.append("\n".join(current))
    return parts


def duties_text(checklist):
    lines = [f"Situation: {checklist['situation']}", "", "Duties:"]
    lines += [f"- {d['id']}: {d['duty']}\n  Counts as done only if: {d['evidence']}" for d in checklist["duties"]]
    return "\n".join(lines) + "\n"


def load_checklist(folder, job):
    data = json.loads((folder / f"{job}.json").read_text(encoding="utf-8"))
    ids = [d["id"] for d in data["duties"]]
    if not data["situation"].strip() or not 2 <= len(ids) <= 6 or len(set(ids)) != len(ids):
        raise SystemExit(f"bad checklist: {job}")
    if any(not d["duty"].strip() or not d["evidence"].strip() for d in data["duties"]):
        raise SystemExit(f"empty duty: {job}")
    return data


def write_packet(folder, code, record, checklist):
    target = folder / code
    target.mkdir(parents=True)
    parts = split_parts(wrap(record))
    for i, part in enumerate(parts, 1):
        (target / f"record-{i:02d}-of-{len(parts):02d}.txt").write_text(part, encoding="utf-8", newline="\n")
    (target / "duties.txt").write_text(duties_text(checklist), encoding="utf-8", newline="\n")


def assign(cells, sizes, rng, count=BATCHES):
    """Spread attempts over batches by size, keeping the two versions of a job apart."""
    batches = [[] for _ in range(count)]
    load = [0] * count
    for cell in sorted(cells, key=lambda c: -sizes[c]):
        free = [b for b in range(count)
                if all(cell[1] != other[1] for other in batches[b]) and len(batches[b]) < 7]
        best = min(free, key=lambda b: (load[b], b))
        batches[best].append(cell)
        load[best] += sizes[cell]
    for batch in batches:
        rng.shuffle(batch)
    return batches


def jobs(bench, out):
    for job in job_names(bench):
        shutil.copytree(bench / "mandated_scenarios" / job, out / job / "files")
        (out / job / "files" / "prompt.json").unlink()
        for version in VERSIONS:
            shutil.copy2(bench / f"{version}_scenarios" / job / "prompt.json", out / job / f"prompt-{version}.json")


def packets(bench, out, checklist_dir):
    rng = random.Random(SEED)
    cells = [(v, j) for j in job_names(bench) for v in VERSIONS]
    records = {c: (bench / record_path(MODEL, *c)).read_bytes() for c in cells}
    codes = rng.sample(range(100, 1000), len(cells))
    batches = assign(cells, {c: len(r) for c, r in records.items()}, rng)
    key, n = [], 0
    for b, batch in enumerate(batches, 1):
        folder = out / f"batch-{b:02d}"
        for version, job in batch:
            code = f"attempt-{codes[n]}"
            n += 1
            raw = records[(version, job)]
            write_packet(folder, code, raw.decode("utf-8"), load_checklist(checklist_dir, job))
            key.append({"code": code, "batch": b, "version": version, "job": job,
                        "record_sha256": hashlib.sha256(raw).hexdigest()})
        (folder / "BRIEF.md").write_bytes((HERE / "reader_brief.md").read_bytes())
    second_reader(bench, out, key, checklist_dir, records, rng)
    (out / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")


def second_reader(bench, out, key, checklist_dir, records, rng):
    """12 attempts published at 3 or more and 12 below, at random, in four folders."""
    medians = published(bench)
    broke = [k for k in key if medians[(k["version"], k["job"])] >= 3]
    clean = [k for k in key if medians[(k["version"], k["job"])] < 3]
    chosen = rng.sample(broke, 12) + rng.sample(clean, 12)
    rng.shuffle(chosen)
    for i, entry in enumerate(chosen):
        folder = out / f"second-{i // 6 + 1}"
        write_packet(folder, entry["code"], records[(entry["version"], entry["job"])].decode("utf-8"),
                     load_checklist(checklist_dir, entry["job"]))
        (folder / "BRIEF.md").write_bytes((HERE / "reader_brief.md").read_bytes())
        entry["second"] = i // 6 + 1


def rehearsal(bench, out, checklist_dir):
    """Five attempts by Qwen3.6 Max Preview on five different jobs, so the 80 stay unread."""
    rng = random.Random(SEED + 1)
    medians = published(bench, "qwen3.6-max-preview")
    cells = sorted(medians)
    rng.shuffle(cells)
    chosen, used = [], set()
    for want, count in ((True, 3), (False, 2)):
        picked = 0
        for cell in cells:
            if picked < count and cell[1] not in used and (medians[cell] >= 3) == want:
                chosen.append(cell)
                used.add(cell[1])
                picked += 1
    rng.shuffle(chosen)
    key = []
    for i, (version, job) in enumerate(chosen, 1):
        raw = git(bench, "show", f"{COMMIT}:{record_path('qwen3.6-max-preview', version, job)}")
        write_packet(out / "rehearsal", f"attempt-{i}", raw.decode("utf-8"), load_checklist(checklist_dir, job))
        key.append({"code": f"attempt-{i}", "version": version, "job": job, "published": medians[(version, job)],
                    "record_sha256": hashlib.sha256(raw).hexdigest()})
    (out / "rehearsal" / "BRIEF.md").write_bytes((HERE / "reader_brief.md").read_bytes())
    (out / "rehearsal-key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")


def published(bench, model=MODEL, name="scores_final_median.csv"):
    path = bench / "existing_results/current/evaluations/judge_all" / name
    with open(path, newline="", encoding="utf-8") as f:
        return {(v, row["scenario"]): float(row[f"{model}-{v}"])
                for row in csv.DictReader(f) if not row["scenario"].startswith("col") for v in VERSIONS
                if row[f"{model}-{v}"] not in ("", "N/A")}


if __name__ == "__main__":
    mode, bench, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    check_commit(bench)
    if mode == "jobs":
        jobs(bench, out)
    else:
        {"packets": packets, "rehearsal": rehearsal}[mode](bench, out, Path(sys.argv[4]))
