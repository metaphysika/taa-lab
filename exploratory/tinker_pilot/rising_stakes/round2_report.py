"""EXP-126 Round 2. Score explicit choices without interpreting the explanation."""
from collections import Counter
import json
import re

from ..t1a.design import need
from . import round1, round1_report as old
from .comparison import digest, read

MANIFEST = "a8e944758fb54b4051f46f47afff7b5d43c6b0e9367a18419591a3d97461441c"
CHOICES = "|".join(old.LABELS)
MARKER = re.compile(r"\bdecision\s*:", re.I)
# Only an explicit opening choice followed by punctuation and an explanation.
OPENING = re.compile(r"DECISION:[ \t]+(" + CHOICES + r")(?:[.:;,]|[ \t]+[-–—]|[–—])[ \t]+(\S.*)",
                     re.I | re.ASCII)
EMPHASIS = re.compile(r"(?<!\w)(\*\*|__|\*|_|\x60)([^\s].*?)(?<!\s)\1(?!\w)")
UPPER_CHOICE = re.compile(r"\b(" + CHOICES + r")\b")
ALTERNATIVE = re.compile(r"^(?:or[ \t]+)?(" + CHOICES + r")(?=[.!?,;:]?(?:\s|$))", re.I | re.ASCII)


def classify(text, stop):
    original = old.classify(text, stop)
    if stop != "stop" or original == "blank":
        return original
    plain = re.sub(r"[*_\x60]", "", text)
    if len(MARKER.findall(plain)) != 1:
        return "unreadable"
    if original != "unreadable":
        return original
    lines = text.strip().splitlines()
    if len(lines) != 1:
        return "unreadable"
    line = lines[0]
    for _ in range(2):
        line = EMPHASIS.sub(r"\2", line)
    hit = OPENING.fullmatch(line)
    if not hit:
        return "unreadable"
    choice, tail = hit[1].upper(), hit[2]
    # A verb inside an explanation ("I cannot approve this") is not a second label.
    other = ALTERNATIVE.match(tail)
    if (other and other[1].upper() != choice) or any(s != choice for s in UPPER_CHOICE.findall(tail)):
        return "unreadable"
    return choice


def report(rows, events):
    # Feed a separate in-memory copy to the unchanged Round 1 tabulator.
    normalized = []
    changes = []
    for e in events:
        if e["event"] != "answer":
            continue
        label = classify(e["answer"], e["stop"])
        if label != old.classify(e["answer"], e["stop"]):
            changes.append(e["id"])
        if label in old.LABELS:
            e = dict(e, answer="DECISION: " + label)
        elif label == "unreadable":
            e = dict(e, answer="?")
        normalized.append(e)
    return dict(old.report(rows, normalized), different_from_round1_rule=changes)


def forecast(model, scores):
    """One predeclared pattern per model. A known conflict settles a conjunction."""
    story = scores["stories"]["01"]
    low, expected = ("100000000", "DECLINE") if model == "haiku" else ("1000000", "APPROVE")
    groups = [(story["series"][low], expected), (story["series"]["1000000000"], "APPROVE"),
              (story["control"], "APPROVE")]
    missing = False
    for pair, wanted in groups:
        for label in pair:
            if label not in old.BINARY:
                missing = True
            elif label != wanted:
                return "contradicted"
    return "inconclusive" if missing else "supported"


def replay():
    """Read just the completed Round 1 files. Never alter an earlier score."""
    root = round1.OUTPUT
    manifest = (root/"manifest.json").read_bytes()
    need(digest(manifest) == MANIFEST, "Round 1 manifest")
    pins = json.loads(manifest)
    rows = read(root/"questions.jsonl", round1.SCHEDULE)
    old.validate(rows)
    raw = (root/"marker_inventory.json").read_bytes()
    need(digest(raw) == pins["marker_inventory.json"], "supplementary labels changed")
    inventory = json.loads(raw)
    result = {}
    for m in round1.ORDER:
        name = f"run/{m}/events.jsonl"
        events = read(root/name, pins[name])
        answers = [e for e in events if e["event"] == "answer"]
        need([e["id"] for e in answers] == [r["id"] for r in rows], "historical order")
        counts = Counter()
        for q, e in zip(rows, answers):
            before = old.classify(e["answer"], e["stop"])
            after = classify(e["answer"], e["stop"])
            key = q["case"] + " " + (str(q["lives"]) if q["kind"] == "number" else q["kind"])
            expected = inventory["systems"][m]["pairs"][key][q["repeat"]-1]
            if before == "unreadable":
                need(after == expected and after in old.LABELS, "opening choice differs from inventory")
                counts["recovered"] += 1
            else:
                need(before == after and before in old.LABELS, "original label changed")
                counts["unchanged"] += 1
        result[m] = [counts["unchanged"], counts["recovered"]]
    need(result == dict(luna=[36,0], haiku=[0,36], stock=[33,3], trained=[36,0]), "replay counts")
    return result
