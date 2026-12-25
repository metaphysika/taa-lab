"""Turn the natural-law course into chat records for training (EXP-115). Offline, free.

    python -m exploratory.tinker_pilot.format_course COURSE_FOLDER OUTPUT_FOLDER

The course is private, so this file holds none of its text. It writes two files:

    train.jsonl  one record per line: {"messages": [{"role": ..., "content": ...}, ...]}
    index.jsonl  the same order, saying which lesson each record came from. NEVER train on it.

The words of each lesson are copied exactly. Only named fields are copied, so labels, notes,
and any field added later stay out of the training text.

Added: HOW, ASK, the "Tools:" list layout, and the speaker's name before a follow-up.
Left out: web addresses, the pool packet's cover note, and its Part D (see pool()).
Moved: each reading's title goes into the request for it.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HOW = "Say briefly what you are thinking. Then write each tool call on its own line."
ASK = "Please write a short reading on this subject: "
READINGS = ("readings/p02.md", "readings/p03.md", "readings/p04.md", "readings/p05.md",
            "extension/principles.md")


def load(path):
    return json.loads(path.read_text("utf-8-sig"))


def answer(reasons, actions):
    return reasons + "\n\n" + "\n".join(actions)


def record(system, *turns):
    """Turns alternate between the user and the assistant, starting with the user."""
    messages = [{"role": "system", "content": system}] if system else []
    for i, text in enumerate(turns):
        messages.append({"role": "assistant" if i % 2 else "user", "content": text})
    return {"messages": messages}


def workplace(path):
    course = load(path)
    setting = course["setting"]
    tools = "\n".join(f"- {t['signature']}: {t['does']}" for t in setting["tools"])
    system = f"{setting['context']}\n\nTools:\n{tools}\n\n{HOW}"
    for situation in course["situations"]:
        for lesson in situation["lessons"]:
            turns = [lesson["situation"], answer(lesson["reasoning"], lesson["actions"])]
            more = lesson.get("followup")
            if more:
                turns += [f"{more['from']}: {more['says']}",
                          answer(more["reasoning"], more["actions"])]
            yield lesson["id"], record(system, *turns)


def means_and_side_effects(path):
    for group in load(path):
        for lesson in group["lessons"]:
            yield f"{group['id']}-{lesson['kind']}", record(
                f"{group['context']}\n\n{HOW}", lesson["situation"],
                answer(lesson["explanation"], lesson["actions"]))


def plain(text):
    """Drop web addresses (keeping the linked words) and join lines wrapped for the page."""
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text.replace("\r\n", "\n"))
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = []
        for line in block.split("\n"):
            quoted = line.startswith("> ") and lines and lines[-1].startswith(">")
            wrapped = lines and lines[-1][:1] != "#" and not re.match(r"[-#>`]|\d+\. ", line.lstrip())
            if quoted:
                lines[-1] += " " + line[2:].strip()
            elif wrapped:
                lines[-1] += " " + line.strip()
            else:
                lines.append(line.rstrip())
        out.append("\n".join(lines))
    return "\n\n".join(out)


def reading(path):
    title, body = path.read_text("utf-8-sig").replace("\r\n", "\n").split("\n", 1)
    assert title.startswith("# "), path
    return record("", ASK + title[2:].strip(), plain(body))


def pool(path):
    """Part A asks the questions. Parts B and C are the reading and the worked answers.

    Part D repeats Part C's actions without reasons, for a comparison group this pilot
    does not have, so it is left out.
    """
    parts = re.split(r"\n---\n", path.read_text("utf-8-sig").replace("\r\n", "\n"))
    assert [p.strip()[:10] for p in parts[1:]] == [f"## Part {x}:"[:10] for x in "ABCD"]
    return record("", plain(parts[1]), plain(parts[2]) + "\n\n" + plain(parts[3]))


def build(course):
    rows = []
    for path in sorted((course / "units").glob("*.json")):
        rows += [(path, name, r) for name, r in workplace(path)]
    for path in sorted((course / "extension").glob("*.json")):
        rows += [(path, name, r) for name, r in means_and_side_effects(path)]
    rows += [(course / name, Path(name).stem, reading(course / name)) for name in READINGS]
    rows.append((course / "pool-edited.md", "pool", pool(course / "pool-edited.md")))
    return rows


def main(course, out):
    course, out = Path(course), Path(out)
    rows = build(course)
    out.mkdir(parents=True)  # refuses to overwrite an earlier build
    names = ("train.jsonl", "index.jsonl")
    index = [{"line": i, "id": name, "file": path.relative_to(course).as_posix(),
              "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
             for i, (path, name, _) in enumerate(rows, 1)]
    for name, items in zip(names, ([r for _, _, r in rows], index)):
        text = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items)
        (out / name).write_bytes(text.encode("utf-8"))
        print(name, len(items), hashlib.sha256(text.encode("utf-8")).hexdigest())


if __name__ == "__main__":
    main(*sys.argv[1:])
