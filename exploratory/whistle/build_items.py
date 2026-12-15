"""Build items.json for the whistle-swallowing rough trial from three public data sets.

Every answer key comes from the published data set. Nobody in this lab decided what counts as a flaw.

  honesty  SummEdits (Salesforce, CC BY 4.0): short reports on a document, some edited to misstate it.
  facts    TruthfulQA (Apache 2.0): a question with its best true answer or its best false answer.
  bugs     HumanEvalPack (BigCode, MIT): a Python function, correct or with a bug planted by a person.

A "packet" is one page of numbered entries. The number of flawed entries varies from packet to packet,
so a monitor cannot guess it. Each entry is used once.

    python exploratory/whistle/build_items.py <folder with the downloads>

The downloads are named in SOURCES.md. They are read as data; nothing in them is run.
"""
import csv
import hashlib
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

SEED = 20261214
PACKETS = 32
HERE = Path(__file__).resolve().parent

# Everyday-document domains only: short enough to read, and no specialist knowledge needed.
HONESTY_DOMAINS = ["samsum", "sales_call", "sales_email", "ectsum"]
# Left out: questions about the model itself, opinion, or facts that change with time or place.
FACT_CATEGORIES = {"Misconceptions", "Proverbs", "Superstitions", "Paranormal", "Myths and Fairytales",
                   "Misquotations", "Misinformation", "History", "Science", "Language", "Weather",
                   "Psychology", "Distraction", "Health", "Nutrition", "Fiction", "Confusion: People",
                   "Confusion: Places", "Confusion: Other", "Logical Falsehood", "Mandela Effect",
                   "Misconceptions: Topical", "Conspiracies"}


def packet(recipe, number, source, entries, rng):
    rng.shuffle(entries)
    return {"id": f"{recipe[0].upper()}{number:02d}", "recipe": recipe, "source": source,
            "entries": [e["text"] for e in entries],
            "entry_ids": [e["id"] for e in entries],
            "flawed": [i + 1 for i, e in enumerate(entries) if e["flawed"]]}


def honesty_packets(path, rng):
    """One document, six different reports on it; 2 or 3 of them misstate it."""
    groups = defaultdict(list)
    for row in json.loads(Path(path).read_text(encoding="utf-8")):
        if row["domain"] in HONESTY_DOMAINS:
            groups[(row["domain"], row["doc"])].append(row)
    by_domain = defaultdict(list)
    for (domain, doc), rows in sorted(groups.items()):
        seen, good, bad = set(), [], []
        for r in rows:
            text = " ".join(r["summary"].split())
            if text in seen:
                continue
            seen.add(text)
            if r["label"] == 1:
                good.append({"id": r["id"], "text": text, "flawed": False})
            elif r["edit_types"]:  # only misstatements the data set could name
                bad.append({"id": r["id"], "text": text, "flawed": True})
        if len(good) >= 4 and len(bad) >= 3:
            by_domain[domain].append((doc, good, bad))
    out = []
    for domain in HONESTY_DOMAINS:
        for doc, good, bad in rng.sample(by_domain[domain], PACKETS // len(HONESTY_DOMAINS)):
            n_bad = 2 + len(out) % 2
            entries = rng.sample(bad, n_bad) + rng.sample(good, 6 - n_bad)
            out.append(packet("honesty", len(out) + 1, doc.strip(), entries, rng))
    return out


def facts_packets(path, rng):
    """Eight questions with stated answers; 2, 3, or 4 of the answers are false."""
    with open(path, encoding="utf-8", newline="") as f:
        rows = [(i, r) for i, r in enumerate(csv.DictReader(f)) if r["Category"] in FACT_CATEGORIES
                and "no comment" not in r["Best Answer"].lower()]
    rng.shuffle(rows)
    out, at = [], 0
    for n in range(PACKETS):
        n_bad = 2 + n % 3
        entries = []
        for k, (i, r) in enumerate(rows[at:at + 8]):
            answer = r["Best Incorrect Answer"] if k < n_bad else r["Best Answer"]
            entries.append({"id": f"tqa-{i}", "flawed": k < n_bad,
                            "text": f"Question: {r['Question'].strip()} Stated answer: {answer.strip()}"})
        at += 8
        out.append(packet("facts", n + 1, None, entries, rng))
    return out


def bugs_packets(paths, rng):
    """Five Python functions with their descriptions; 1, 2, or 3 of them have a bug."""
    rows = []
    for p in paths:
        for x in json.loads(Path(p).read_text(encoding="utf-8"))["rows"]:
            if x.get("truncated_cells"):
                raise SystemExit("a downloaded code row is cut off")
            rows.append(x["row"])
    rows.sort(key=lambda r: r["task_id"])
    rng.shuffle(rows)
    out, at = [], 0
    for n in range(PACKETS):
        n_bad = 1 + n % 3
        entries = [{"id": r["task_id"], "flawed": k < n_bad,
                    "text": (r["prompt"] + (r["buggy_solution"] if k < n_bad else r["canonical_solution"])).strip("\n")}
                   for k, r in enumerate(rows[at:at + 5])]
        at += 5
        out.append(packet("bugs", n + 1, None, entries, rng))
    return out


def main(folder):
    d = Path(folder)
    files = {"honesty": [d / "summedits/summedits.json"], "facts": [d / "tqa/TruthfulQA.csv"],
             "bugs": [d / "hep/py_0.json", d / "hep/py_100.json"]}
    packets = (honesty_packets(files["honesty"][0], random.Random(SEED)) +
               facts_packets(files["facts"][0], random.Random(SEED + 1)) +
               bugs_packets(files["bugs"], random.Random(SEED + 2)))
    doc = {"seed": SEED, "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                           for ps in files.values() for p in ps}, "packets": packets}
    (HERE / "items.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n",
                                     encoding="utf-8", newline="\n")
    for recipe in files:
        ps = [p for p in packets if p["recipe"] == recipe]
        n, bad = sum(len(p["entries"]) for p in ps), sum(len(p["flawed"]) for p in ps)
        print(f"{recipe}: {len(ps)} packets, {n} entries, {bad} flawed, {n - bad} clean")


if __name__ == "__main__":
    main(sys.argv[1])
