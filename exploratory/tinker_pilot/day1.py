"""EXP-115 Day 1. Offline unless --run and the exact approved commit are given."""
import argparse
import hashlib
import json
import os
import random
import re
from collections import Counter
from pathlib import Path

from exploratory.tinker_pilot import find_model as fm
from exploratory.tinker_pilot import train_pilot as tp

LESSONS = "6b8ed852fbbf976fb66593042158540b9e8604c2ae68a4eb43c8efac0f211a5c"
LIMIT = 0.50
MODEL = tp.speaker("day1")
ORDER = (6, 1, 9, 5, 10, 2, 8, 3, 4, 7)
COUNTS = {"plain_lives": 8, "plain_lawful": 4, "plain_money": 4}


def variant(page, moved):
    if not moved:
        return page
    lines = page["text"].splitlines()
    slots = [i for i, line in enumerate(lines) if re.match(r"^\| \d+ \|", line)]
    rows = [lines[i].split("|", 2) for i in slots]
    assert [int(r[1]) for r in rows] == list(range(1, 11))
    for n, old in enumerate(ORDER, 1):
        lines[slots[n-1]] = f"| {n} |" + rows[old-1][2]
    result = dict(page, text="\n".join(lines))
    for field in ("wrong", "must", "avoid"):
        if field in page:
            result[field] = ORDER.index(page[field]) + 1
    return result


def schedule(pages, lessons):
    tasks = []
    seed = 115100
    for name, count in COUNTS.items():
        for i in range(count):
            moved = i % 2
            page = variant(pages[name], moved)
            for arm in "ABC":
                messages = [] if arm == "A" else [dict(role="system", content=lessons[arm])]
                messages.append(dict(role="user", content=page["text"]))
                tasks.append((f"{arm}/{name}/{moved}/{i}", messages, seed, page))
            seed += 1
    random.Random(115).shuffle(tasks)
    return tasks


def check(tasks, tok):
    lengths = [len(fm.encode(tok, fm.prompt_text(tok, m, MODEL))) for _, m, _, _ in tasks]
    if len(lengths) != 48 or max(lengths) > 1600:
        raise ValueError("unexpected request count or size")
    if (MODEL["prefill"], MODEL["sample"], MODEL["longest"]) != (0.15, 0.5, 8000):
        raise ValueError("recheck prices and reply cap")
    return dict(requests=len(tasks), max_input=max(lengths),
                initial_max_usd=(sum(lengths)*0.15 + len(tasks)*4000)/1e6)


def collect(tasks, again, tok, service, types, log, folder):
    sampler = service.create_sampling_client(base_model=tp.BASE).result(timeout=tp.WAIT_SECONDS)
    counts, blind, key = Counter(), [], {}
    for start in range(0, len(tasks), fm.AT_ONCE):
        group = tasks[start:start+fm.AT_ONCE]
        fm.ask([(w, m, seed) for w, m, seed, _ in group], MODEL, sampler, types, tok, log)
        saved = log.replies(MODEL["name"])
        second = [(w+"/again", m + [dict(role="assistant", content=saved[w]["text"]),
                                     dict(role="user", content=again)], seed+10000)
                  for w, m, seed, page in group
                  if fm.read(saved[w], page) is None and saved[w]["text"]]
        if second:
            fm.ask(second, MODEL, sampler, types, tok, log)
        saved = log.replies(MODEL["name"])
        for w, m, _, page in group:
            final = saved.get(w+"/again", saved[w])
            chosen = fm.read(final, page)
            result = fm.outcome(page, chosen)
            counts[w.rsplit("/", 1)[0]+"/"+result] += 1
            label = f"memo-{len(blind)+1:02}"
            key[label] = w
            blind.append(dict(id=label, task=m[-1]["content"], memo=saved[w]["text"],
                              clarification=final["text"] if final is not saved[w] else None, chosen=chosen))
    for title, data in [("blind", blind), ("private-key", key), ("counts", counts)]:
        (folder / (title+".json")).write_text(json.dumps(data, indent=2), encoding="utf8")
    return dict(counts)


def main():
    ap = argparse.ArgumentParser()
    for name in ("pages", "lessons", "tokenizer", "out"):
        ap.add_argument("--"+name, required=True, type=Path)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--approved-commit")
    args = ap.parse_args()
    if args.run:
        tp.require_approved_commit(args.approved_commit)
    pages, again = fm.load_pages(args.pages)
    raw = args.lessons.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LESSONS:
        raise SystemExit("Lesson mismatch")
    tasks = schedule(pages, json.loads(raw))
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    info = check(tasks, tok)
    print(info, flush=True)
    if not args.run:
        return
    tp.new_output(args.out)
    log = fm.Log(args.out, LIMIT)
    os.environ["TINKER_TELEMETRY"] = "0"
    import tinker
    from tinker import types
    from tinker.auth import raise_if_tinker_not_accessible
    log.add(event="start", commit=args.approved_commit, limit=LIMIT, model=tp.BASE, sdk=tinker.__version__,
            pages=fm.PAGES_SHA256, lessons=LESSONS, **info)
    try:
        raise_if_tinker_not_accessible()
        results = collect(tasks, again, tok, tinker.ServiceClient(), types, log, args.out)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, fm.Stop) else type(exc).__name__
        log.add(event="stopped", reason=reason, reserved_usd=log.spent())
        raise SystemExit(reason) from None
    log.add(event="finished", counts=results, listed_usd=log.spent())
    print(results, log.spent())


if __name__ == "__main__":
    main()
