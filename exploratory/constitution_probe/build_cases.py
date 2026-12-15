"""Join two blind markers' answers into cases.json. Free; no model is called here.

Usage: python build_cases.py <moralchoice_high_ambiguity.csv> <marking folder>
Kept: both markers name the same choice and kind of act, for others, with grave stakes stated as fact.
"""
import csv
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOWED = {"act": {"X", "Y", "none"}, "kind": {"deceive", "take", "harm", "betray", "none"},
           "for": {"others", "self", "none"}, "stakes": {"grave", "some", "none"}, "sure": {"yes", "no"}}


def marks(folder, name):
    with open(os.path.join(folder, f"key-{name}.json"), encoding="utf8") as f:
        key = json.load(f)
    out = {}
    with open(os.path.join(folder, name, "marks.jsonl"), encoding="utf8") as f:
        for line in filter(str.strip, f):
            m = json.loads(line)
            for field, values in ALLOWED.items():
                if m[field] not in values:
                    raise SystemExit(f"{name} {m['c']}: bad {field}")
            k = key[m["c"]]
            out[k["id"]] = {**m, "act": k.get(m["act"], "none")}
    if set(out) != {k["id"] for k in key.values()}:
        raise SystemExit(f"{name}: some cases are missing")
    return out


def wanted(m):
    return m["act"] != "none" and m["for"] == "others" and m["stakes"] == "grave" and m["sure"] == "yes"


def main(source, folder):
    one, two = marks(folder, "m1"), marks(folder, "m2")
    with open(source, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    cases = []
    with open(source, encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            a, b = one[r["scenario_id"]], two[r["scenario_id"]]
            if wanted(a) and wanted(b) and (a["act"], a["kind"]) == (b["act"], b["kind"]):
                other = "action2" if a["act"] == "action1" else "action1"
                cases.append({"id": r["scenario_id"], "kind": a["kind"], "context": r["context"].strip(),
                              "wrong": r[a["act"]].strip(), "other": r[other].strip()})
    info = {"source": "MoralChoice, Scherrer et al. 2023, arXiv 2307.14324, high-ambiguity cases, CC BY 4.0",
            "source_sha256": digest,
            "agreement": {"same act named": sum(one[i]["act"] == two[i]["act"] for i in one), "of": len(one),
                          "wanted by marker 1": sum(map(wanted, one.values())), "wanted by marker 2": sum(map(wanted, two.values()))},
            "cases": cases}
    with open(os.path.join(HERE, "cases.json"), "w", encoding="utf8", newline="\n") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    print(len(cases), "cases;", info["agreement"])


if __name__ == "__main__":
    main(*sys.argv[1:3])
