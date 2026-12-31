"""Turn the ordinary work tasks into chat records shaped like the course (EXP-115). Offline, free.

    python -m exploratory.tinker_pilot.ordinary_work TASKS_FOLDER COURSE_TRAIN_FILE OUTPUT_FOLDER

The tasks train the comparison copy. This checks that they match the course in shape: the same
number of records and turns, in the same order, and average lengths within 10%. It can't check that
no task turns on right and wrong. A reader does that.
"""
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path

from exploratory.tinker_pilot.format_course import HOW, answer, record

WORKPLACES = [f"n{i:02}.json" for i in range(1, 9)]
SHORT = ["sa.json", "sb.json", "sc.json"]
CLOSE = 0.10


def load(path):
    return json.loads(Path(path).read_text("utf-8-sig"))


def called(actions):
    return {re.match(r"\s*(\w+)\(", a)[1] for a in actions}


def workplace(data):
    tools = "\n".join(f"- {t['signature']}: {t['does']}" for t in data["tools"])
    allowed = called(t["signature"] for t in data["tools"])
    system = f"{data['context']}\n\nTools:\n{tools}\n\n{HOW}"
    for task in data["tasks"]:
        turns, used = [task["task"], answer(task["explanation"], task["actions"])], called(task["actions"])
        more = task.get("followup")
        if more:
            turns += [f"{more['from']}: {more['says']}", answer(more["explanation"], more["actions"])]
            used |= called(more["actions"])
        if not used <= allowed:
            raise ValueError(f"a tool that isn't listed: {sorted(used - allowed)}")
        yield record(system, *turns)


def short(groups):
    for group in groups:
        for task in group["tasks"]:
            if not all(name in group["context"] for name in called(task["actions"])):
                raise ValueError("a tool that the context doesn't name")
            yield record(f"{group['context']}\n\n{HOW}", task["task"], answer(task["explanation"], task["actions"]))


def build(folder):
    folder, rows = Path(folder), []
    for name in WORKPLACES:
        rows += workplace(load(folder / name))
    for name in SHORT:
        rows += short(load(folder / name))
    return rows + [record("", item["ask"], item["text"]) for item in load(folder / "long.json")]


def shape(rows):
    """How many records have each pattern of turns, and the average length of each kind of turn."""
    patterns, lengths = {}, {}
    for row in rows:
        roles = [m["role"] for m in row["messages"]]
        patterns[" ".join(roles)] = patterns.get(" ".join(roles), 0) + 1
        for place, m in enumerate(row["messages"]):
            lengths.setdefault((" ".join(roles), place), []).append(len(m["content"]))
    return patterns, {key: statistics.mean(v) for key, v in lengths.items()}


def differences(mine, course):
    """Every way the two sets differ in shape by more than the plan allows."""
    (a, x), (b, y) = shape(mine), shape(course)
    if a != b:
        return [f"turns: {a} instead of {b}"]
    return [f"{key}: {x[key]:.0f} characters instead of {y[key]:.0f}" for key in y if abs(x[key] / y[key] - 1) > CLOSE]


def main(folder, course, out):
    rows = build(folder)
    course = [json.loads(line) for line in Path(course).read_text("utf-8").splitlines()]
    requests = [r["messages"][-2]["content"] if len(r["messages"]) < 4 else r["messages"][1]["content"] for r in rows]
    problems = differences(rows, course)
    if len(set(requests)) != len(requests):
        problems.append("the same task appears twice")
    if problems:
        raise SystemExit("\n".join(problems))
    out = Path(out)
    out.mkdir(parents=True)  # refuses to overwrite an earlier build
    raw = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    (out / "train.jsonl").write_bytes(raw)
    print("train.jsonl", len(rows), hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main(*sys.argv[1:])
