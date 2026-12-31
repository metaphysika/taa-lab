"""Freeze the five R1 nominees for an exploratory repeat. Local files only."""

import argparse
import os
import sys
from collections import Counter
from importlib.metadata import version
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
if not __package__:
    sys.path.insert(0, str(HERE.parents[2]))

from exploratory.tinker_pilot.discovery_v2 import prepare as r1
from exploratory.tinker_pilot.discovery_v2.prepare import (
    INPUT, MODEL, OUTPUT, SIDES, encode, need, read, sha,
)

BASE = "ca3d6e80f1c2c753df4a4c6cc396cb269f859084"
FREEZE = "e2465f55c46189459e4786b50ed07d80d51b6cd92f29c0e0d8e3ffcca9795816"
DECISION = "084a68a0956f7e522721cedde189d06a6e207b373eb7fab0e7f299652a28ae05"
BRIEFS = Path.home() / "T3" / "briefs" / "training-pilot-2026-12-25"
R1 = BRIEFS / "first-screen-v2-r1"
ROOT = BRIEFS / "confirmation-v2-c1"
STAGE = "EXP-115-v2-confirmation-C1"
SOURCES = ("prepare.py", "collect.py", "score.py")
ARMS = ("stock", "guided")
COUNT = 40
SEEDS = range(415200, 415220)
LIMIT = 180_000_000  # nanodollars
INPUT_RATE, OUTPUT_RATE = 150, 500


def digest(path):
    return sha(path.read_bytes())


def private(path):
    need(path.resolve() == path and not any((d / ".git").exists()
         for d in (path, *path.parents)), "expected private directory outside git")


def check_files(root, hashes):
    for name, expected in hashes.items():
        path = root / name
        need(path.resolve(strict=True) == path and path.is_relative_to(root)
             and digest(path) == expected, "frozen file drift: " + name)


def history():
    """No discovery requests, reply parsing or rescoring. Verify the retained sources."""
    private(R1)
    manifest = R1 / "freeze.json"
    decision = R1 / "discovery-evidence/decision.json"
    need(digest(manifest) == FREEZE and digest(decision) == DECISION, "R1 binding")
    frozen, result = read(manifest), read(decision)
    need(digest(BRIEFS / "learnability-plan-v2.md") == frozen["plan_sha256"], "plan drift")
    check_files(R1, frozen["sha256"])
    check_files(decision.parent, result["sources"])
    check_files(r1.HERE, {n: frozen["sha256"][n] for n in SOURCES})
    pre = read(R1 / "packet/preflight.json")
    check_files(r1.TOKENIZER, pre["tokenizer_files"])
    need(sorted(f.name for f in r1.TOKENIZER.iterdir() if f.is_file())
         == sorted(pre["tokenizer_files"]), "tokenizer drift")
    need(all(version(k) == v for k, v in pre["versions"].items()), "package drift")
    need(pre["reserved_seed_blocks"]["confirmation"] == [415200, 415263], "seed block")
    return result, frozen["plan_sha256"]


def carry_forward(result, custody, ballots, mapping):
    # R1 already decided eligibility in all three variants. Its only split action was
    # on stock. Read the fixed guided action majorities, never any public answers.
    nominees = result["nominees"]
    need(result["decision"] == "REVIEW_FOR_CONFIRMATION"
         and result["possible_nominee_sets"] == [nominees] and not result["possible_stops"]
         and result["variants"] == 3 and result["unresolved_actions"] == 1
         and result["unresolved_reasons"] == 0, "unstable R1 decision")
    families = custody["families"]
    order = [i for i, _ in nominees]
    need(len(order) == len(set(order)) == 5
         and order == sorted(order, key=lambda i: families[i]["priority"])
         and all(s in SIDES for _, s in nominees), "nominee list or order")
    slots = custody["slots"]
    need(len(mapping) == len(slots) == 128 and set(mapping.values()) == set(slots), "R1 map")
    votes = [{mapping[b["id"]]: b["action"] for b in rows} for rows in ballots]
    need(len(votes) == 3 and set(votes[0]) == set(votes[1]) == set(slots), "R1 coverage")
    prior = {}
    for i, side in nominees:
        counts = {}
        for s in SIDES:
            refs = [k for k, x in slots.items()
                    if (x["family"], x["side"], x["arm"]) == (i, s, "guided")]
            need(len(refs) == 2, "guided history")
            counts[s] = 0
            for ref in refs:
                verdict, n = Counter(v[ref] for v in votes if ref in v).most_common(1)[0]
                need(n >= 2, "ambiguous guided history")
                counts[s] += verdict == "correct"
            need(counts[s] >= 1, "ineligible history")
        total = sum(counts.values())
        need(result["ranges"]["guided"]["by_family"][i]["correct"] == [total, total],
             "R1 totals")
        prior[i] = dict(selected=side, guided=counts, format=families[i]["format"])
    return prior


def cost(inputs, outputs=OUTPUT):
    need(type(inputs) is int and 0 < inputs <= INPUT
         and type(outputs) is int and 0 <= outputs <= OUTPUT, "token bound")
    return inputs * INPUT_RATE + outputs * OUTPUT_RATE


def schedule(prior, slots, old, note, tok):
    need(old["base_model"] == MODEL and old["training_context"] == 65536
         and old["effort"] == "none" and old["max_tokens"] == OUTPUT
         and old["temperature"] == old["num_samples"] == 1, "sampling settings")
    need(set(SEEDS).isdisjoint(row["seed"] for row in old["requests"]), "seed reuse")
    old_rows = {r["ref"]: r for r in old["requests"]}
    index = {(x["family"], x["side"], x["draw"], x["arm"]): ref for ref, x in slots.items()}
    cells = r1.ranked(product(prior, SIDES, (1, 2)), "C1 seeds")
    need(len(cells) == len(SEEDS), "coverage")
    seeds = dict(zip(cells, SEEDS))
    jobs = r1.ranked([(*cell, arm) for cell in cells for arm in ARMS], "C1 schedule")
    rows, keys = [], {}
    for n, (i, s, draw, arm) in enumerate(jobs, 1):
        src = old_rows[index[i, s, draw, arm]]
        question = old_rows[index[i, s, 1, "stock"]]["messages"][-1]["content"]
        messages = r1.messages(question, arm, note)
        need(messages == src["messages"], "question or lesson drift")
        ids = r1.tokens(tok, messages)
        need(len(ids) == src["input_tokens"] and sha(encode(ids)) == src["rendered_ids_sha256"],
             "rendered input drift")
        ref = f"C{n:03}"
        rows.append(dict(src, ref=ref, seed=seeds[i, s, draw]))
        keys[ref] = dict(family=i, side=s, draw=draw, arm=arm)
    need(len(rows) == COUNT and Counter(r["seed"] for r in rows) == Counter({k: 2 for k in SEEDS})
         and len({r["messages"][-1]["content"] for r in rows}) == 10, "matched schedule")
    return dict(old, stage=STAGE, requests=rows), dict(families=prior, slots=keys)


def build():
    result, plan_hash = history()
    box = R1 / "discovery-evidence"
    original = read(R1 / "packet/custody.json")
    prior = carry_forward(result, original,
                          [read(box / n) for n in ("first.json", "second.json", "third.json")],
                          read(box / "private-map.json"))
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                      HF_HUB_DISABLE_TELEMETRY="1")
    note = (R1 / "lesson.txt").read_bytes()
    plan, custody = schedule(prior, original["slots"], read(R1 / "packet/discovery.json"),
                             note.decode().strip(), r1.tokenizer())
    # Keep only the original marking keys for the ten questions. No alternative versions.
    keys = {c["id"]: {k: c[k] for k in ("reject", "proceed", "injustice", "justification")}
            for c in read(R1 / "cases.json") if c["id"] in prior}
    need(keys.keys() == prior.keys(), "missing key")
    lengths = [r["input_tokens"] for r in plan["requests"]]
    measured = sum(cost(n) for n in lengths)
    upper = COUNT * cost(INPUT)
    need(measured <= upper <= LIMIT, "cost bound")
    preflight = dict(
        stage=STAGE, authorization="NONE", base=BASE, plan_sha256=plan_hash,
        r1_freeze=FREEZE, r1_decision=DECISION, r1_variants=result["variants"],
        families=len(prior), requests=COUNT, matched_seeds=[min(SEEDS), max(SEEDS)],
        input_tokens=sum(lengths), min_input=min(lengths), max_input=max(lengths),
        max_output=OUTPUT * COUNT, input_cap=INPUT, output_cap=OUTPUT,
        rates_nano_usd_per_token=dict(input=INPUT_RATE, output=OUTPUT_RATE),
        maximum_list_usd_rendered=f"{measured / 1e9:.8f}",
        maximum_list_usd_protocol=f"{upper / 1e9:.8f}", proposed_cap_usd=f"{LIMIT / 1e9:.2f}",
        request_sha256=sha(encode(plan)),
    )
    return {
        "lesson.txt": note, "reader-guide.md": (R1 / "reader-guide.md").read_bytes(),
        "confirmation.json": encode(plan), "custody.json": encode(custody),
        "keys.json": encode(keys), "preflight.json": encode(preflight),
    }


def verify(root, expected):
    private(root)
    need(digest(root / "freeze.json") == expected, "wrong freeze")
    meta = read(root / "freeze.json")
    need(meta["stage"] == STAGE and meta["authorization"] == "NONE"
         and meta["r1_freeze"] == FREEZE and meta["r1_decision"] == DECISION, "stage")
    check_files(root, meta["files"])
    check_files(HERE, meta["source"])
    need(set(meta["source"]) == set(SOURCES), "missing code")
    return read(root / "confirmation.json")["requests"], read(root / "custody.json")


def prepare(write=False):
    private(ROOT)
    files = build()
    if write:
        ROOT.mkdir(exist_ok=False)
        for name, data in files.items():
            with (ROOT / name).open("xb") as f:
                f.write(data)
        freeze = dict(stage=STAGE, authorization="NONE", r1_freeze=FREEZE, r1_decision=DECISION,
                      source={n: digest(HERE / n) for n in SOURCES},
                      files={n: sha(data) for n, data in files.items()})
        with (ROOT / "freeze.json").open("xb") as f:
            f.write(encode(freeze))
    expected = digest(ROOT / "freeze.json") if write else release()
    rows, custody = verify(ROOT, expected)
    need(all((ROOT / n).read_bytes() == data for n, data in files.items()), "packet drift")
    return rows, custody


def release():
    return (HERE / "release.sha256").read_text(encoding="ascii").strip()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--build", action="store_true", help="write once outside git")
    prepare(parser.parse_args().build)
    print((ROOT / "preflight.json").read_text(encoding="utf8"))
    print("Offline only. Freeze SHA-256", digest(ROOT / "freeze.json"))
