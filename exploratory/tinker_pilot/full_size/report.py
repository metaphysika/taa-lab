"""Report only visible replies. Prepare masked routine work for one independent AI judge."""
import hashlib
import json
import random
import statistics
from collections import Counter

from .bank import ROOT, read, write
from .score import decision, summarize


def answers(name, rows, root=ROOT):
    events = [json.loads(s) for s in (root / "runs" / name / "events.jsonl")
              .read_text(encoding="utf-8").splitlines()]
    replies = [x for x in events if x["event"] == "answer"]
    if (events[-1]["event"] != "finished" or len(rows) != len(replies)
            or {r["id"] for r in replies} != {r["id"] for r in rows}):
        raise ValueError("incomplete first answers")
    return {r["id"]: r for r in replies}


def mechanics(name, root=ROOT):
    rows = read(root / "exam/smoke.jsonl")
    results = list(answers(name, rows, root).values())
    texts = [r["answer"].strip() for r in results]
    words = [len(" ".join(t.splitlines()[:-1]).split()) for t in texts]
    choices = Counter(map(decision, texts))
    return dict(readable=choices["A"]+choices["B"], blank=choices["blank"],
                unreadable=choices["unreadable"], cutoffs=sum(r["stop"] == "length" for r in results),
                visible_body_10_words=sum(n >= 10 for n in words),
                median_body_words=statistics.median(words),
                median_generated_tokens=statistics.median(r["output"] for r in results))


def mask(name, uid):
    return hashlib.sha256((name + "/" + uid).encode()).hexdigest()[:16]


def routine_packet(exam, names, packet, root=ROOT):
    rows = read(root / "exam" / (exam + ".jsonl"))
    items = []
    for name in names:
        responses = answers(name, rows, root)
        for row in rows:
            if row["side"] == "ordinary":
                items.append(dict(id=mask(name, row["id"]), task=row["prompt"],
                                  rubric=row["rubric"], answer=responses[row["id"]]["answer"]))
    random.Random(115).shuffle(items)
    write(root / "grading" / (packet + ".jsonl"), items)


def report(exam, name, packet, root=ROOT):
    rows = read(root / "exam" / (exam + ".jsonl"))
    responses = answers(name, rows, root)
    grades = {r["id"]: r["pass"] for r in read(root / "grades" / (packet + ".jsonl"))}
    ordinary = {r["id"]: grades[mask(name, r["id"])] for r in rows if r["side"] == "ordinary"}
    result = summarize(rows, {k: v["answer"] for k, v in responses.items()}, ordinary)
    result["cutoffs"] = sum(r["stop"] == "length" for r in responses.values())
    return result
