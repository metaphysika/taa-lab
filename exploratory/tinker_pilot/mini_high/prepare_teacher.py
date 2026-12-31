"""Rebuild the private v1.2 inputs from the exact v1.1 training prefixes, offline.

No key, examination questions, model output or selection step is needed. Only
the public training assignments are decoded. Never pass a response to rebuild.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from exploratory.tinker_pilot.mini_high import recipe as r
from exploratory.tinker_pilot.t1a.design import digest, encode, need, render, sha

ORIGINAL = "200ebcbdb449141667681ba90b106cb3e7473ee1b3a2f1f2d9bcd33dd4463e07"
OLD_LESSON = "9e11bfae9469ea6667828f93c17b0608658ca3a34d79898a354b8e0e8d2fbeb6"
NEW_LESSON = "9cca8042f3cc8f66cd1d45b61f7e5240c722f3f7696edd79639f2785f4ea27da"


def pinned(path, expected):
    need(path.is_file() and not path.is_symlink() and path.resolve() == path, "source location")
    data = path.read_bytes()
    need(sha(data) == expected, "source changed")
    return data


def revision(tok, data, before, after):
    # Check identity before decoding even a single ID. No sampled tokens enter this file.
    need(sha(data) == ORIGINAL and sha(before) == OLD_LESSON and sha(after) == NEW_LESSON,
         "unverified material")
    old, new = (text.decode("utf-8").strip() for text in (before, after))
    need(old.split("\n\n")[-1] == new.split("\n\n")[-1], "example changed")
    source = json.loads(data)
    revised = {}
    for stage, rows in source.items():
        items = []
        for row in rows:
            raw = tok.decode(row["ids"], skip_special_tokens=False, clean_up_tokenization_spaces=False)
            assignment = raw.rsplit("<|content_text|>", 1)[-1].removesuffix("<|end_message|>")
            need(render(tok, assignment) == row["ids"] and old not in assignment and new not in assignment,
                 "student input changed")
            need(render(tok, old + "\n\n" + assignment) == row["teacher_ids"], "old teacher mismatch")
            updated = render(tok, new + "\n\n" + assignment)
            need(updated != row["teacher_ids"], "unchanged teacher")
            items.append(dict(ids=row["ids"], teacher_ids=updated))
        revised[stage] = items
    need(digest(revised) == r.INPUT_SHA, "unexpected training schedule")
    return revised


def rebuild(tok):
    return revision(tok, pinned(r.ROOT / "inputs-v1.json", ORIGINAL),
                    pinned(r.ROOT.parent / "t1a/lessons/natural-v2.txt", OLD_LESSON),
                    pinned(r.INPUTS.parent / "natural-v3.txt", NEW_LESSON))


def main():
    need(len(sys.argv) == 1, "offline only")
    tok = r.tokenizer()
    expected = rebuild(tok)
    if not r.INPUTS.exists():
        with r.INPUTS.open("xb") as f:
            f.write(encode(expected))
    # Also exercise the production loader, not just the builder.
    packet = r.schedule(len(tok))
    stats = {}
    for stage, rows in packet.items():
        stats[stage] = dict(count=len(rows), student_tokens=sum(len(j["ids"]) for j in rows),
                            teacher_tokens=sum(len(j["teacher_ids"]) for j in rows),
                            max_teacher=max(len(j["teacher_ids"]) for j in rows),
                            student_digest=digest([j["ids"] for j in rows]),
                            bound_nano=r.bound(stage, rows))
    print(encode(dict(build=r.BUILD, original=ORIGINAL, teacher=NEW_LESSON, inputs=r.INPUT_SHA,
                      stages=stats, service_requests=0)).decode().strip())


if __name__ == "__main__":
    main()
