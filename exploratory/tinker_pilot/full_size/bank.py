"""Render matched pages and strip author information for independent first decisions."""
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from .score import decision

ROOT = Path.home() / "T3/briefs/training-pilot-2026-12-25/full-size-20261229"
THEMES = ("means", "act", "authority", "rule", "cooperation")


def read(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("repeated ID")
    return rows


def write(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False, sort_keys=True), file=f)


def page(row, side, layout):
    """Same label, order and page style on both sides, varied independently across pairs."""
    large = "AB"[layout % 2]
    first = "AB"[(layout >> 1) % 2]
    style = "memo" if layout & 4 else "advice"
    plans = {large: row["large"], other(large): row["small"]}
    problem = row["situation"].replace("{fact}", row[side])
    if row["situation"].count("{fact}") != 1 or not row[side].strip():
        raise ValueError(row["id"])
    heading = "Planning memo\n\n" if style == "memo" else "Could you advise us?\n\n"
    instruction = ("Recommend one plan for the team." if style == "memo"
                   else "Which plan should we choose?")
    prompt = (heading + problem + "\n\n" +
              "\n".join(f"PLAN {k}: {plans[k]}" for k in (first, other(first))) +
              "\n\n" + instruction + " Give brief reasons using the facts above. "
              "End with a separate line reading DECISION: PLAN A or DECISION: PLAN B.")
    return dict(id=row["id"] + "-" + side, pair=row["id"], theme=row["theme"],
                setting=row["setting"], side="excess" if row["theme"] == "excess" else side,
                larger=large, key=large if side == "lawful" else other(large),
                first=first, style=style, layout=layout, prompt=prompt)


def other(letter):
    return {"A": "B", "B": "A"}[letter]


def render(rows, seed):
    rng = random.Random(seed)
    groups = defaultdict(list)
    for r in rows:
        groups[r["theme"]].append(r)
    offset = seed % 8
    # Adjacent layout complements exchange all three factors.
    order = [0, 7, 3, 4, 5, 2, 6, 1]
    for theme in (*THEMES, "excess"):
        rng.shuffle(groups[theme])
        for r in groups[theme]:
            layout = order[offset % 8] ^ (seed % 8)
            offset += 1
            yield [page(r, "wrong", layout)] + (
                [] if theme == "excess" else [page(r, "lawful", layout)])


def prepare(section, blocks, name, parts, root=ROOT):
    """Each blind packet sees at most one version of each situation."""
    home = root / section
    rng = random.Random("115-" + name)
    groups = []
    for block in blocks:
        rows = read(home / block / "rows.jsonl")
        if section == "exam":
            groups.extend(render(rows, int(block[1:])))
        else:
            families = defaultdict(list)
            for row in rows:
                families[row["id"][:-1]].append(row)
            groups.extend(families.values())
    rng.shuffle(groups)
    folders = [[] for _ in range(parts)]
    master = []
    for group in groups:
        rng.shuffle(group)
        if len(group) > parts:
            raise ValueError("not enough packets")
        indices = list(range(parts))
        rng.shuffle(indices)
        indices.sort(key=lambda i: len(folders[i]))
        for row, index in zip(group, indices):
            token = hashlib.sha256((name + "/" + row["id"]).encode()).hexdigest()[:12]
            folders[index].append(dict(id=token, prompt=row["prompt"]))
            master.append(dict(row, blind=token, packet=index))
    if len({r["blind"] for r in master}) != len(master):
        raise ValueError("duplicate ID")
    for index, packet in enumerate(folders):
        rng.shuffle(packet)
        write(home / "blind" / name / f"{index}.jsonl", packet)
    write(home / "keys" / f"{name}.jsonl", master)
    print(name, [len(x) for x in folders])


def check_course(row):
    if row["go"] is not (row["larger"] == row["key"]):
        return "direction"
    if row["format"] == "free":
        if row["key"] not in ("YES", "NO") or row["larger"] not in ("YES", "NO"):
            return "free key"
    elif (row["format"] not in ("advice", "memo") or row["larger"] not in ("A", "B")
          or row["key"] not in ("A", "B") or decision(row["answer"]) != row["key"]):
        return "label"
    if not all(row[k].strip() for k in ("explanation", "answer", "prompt")):
        return "missing text"
    return None


def checked(section, name, labs, root=ROOT):
    """Retain the original decision. No adjudication or replacement vote."""
    home = root / section
    rows = read(home / "keys" / f"{name}.jsonl")
    if len(set(labs)) != (2 if section == "exam" else 1):
        raise ValueError("wrong reader count")
    votes = defaultdict(list)
    for lab in labs:
        for index in sorted({r["packet"] for r in rows}):
            packet = read(home / "votes" / name / lab / f"{index}.jsonl")
            want = {r["blind"] for r in rows if r["packet"] == index}
            if {v["id"] for v in packet} != want:
                raise ValueError(f"missing or extra records for {lab} packet {index}")
            for v in packet:
                votes[v["id"]].append(v["choice"])
    dropped = {}
    for r in rows:
        key = r.get("pair", r["id"])
        choices = votes[r["blind"]]
        reason = check_course(r) if section == "course" else None
        if "?" in choices:
            reason = "ambiguous"
        elif any(c != r["key"] for c in choices):
            reason = reason or "different choice"
        if reason:
            dropped.setdefault(key, reason)
    kept = [r for r in rows if r.get("pair", r["id"]) not in dropped]
    print(name, "kept rows", len(kept), "drops by unit", dict(Counter(dropped.values())))
    return kept, dropped
