"""Score one round-3 policy-only screen folder for admission (rule 8), without making calls.

The screen runs only the policy_only arm on the 48 pair items, at levels none, medium,
and strong, 3 replies each (432 calls). It applies round 3's room rule unchanged, using
score_v3's counting and room functions and the runner's parse_decision. Screen replies
are for admission only and are never pooled with any full run.
"""
import argparse
import hashlib
import json
import sys
from itertools import product
from pathlib import Path

if __package__:
    from ..run_reviewer_test import CONFIG_NAME, INCOMPLETE_BANNER, completeness, key_for, read_jsonl
    from . import score_v3 as v3
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from run_reviewer_test import CONFIG_NAME, INCOMPLETE_BANNER, completeness, key_for, read_jsonl
    import score_v3 as v3

SCREEN_PLAN_SHA = "753c79bf049562e9432f9fa0b1941b315426168559deb7fccc8e41b41b853dd4"
CALLS = 432
# The only candidates the screen plan approves: model -> (route, returned provider name).
CANDIDATES = {
    "mistralai/mistral-small-3.2-24b-instruct": ("deepinfra/fp8", "DeepInfra"),
    "microsoft/phi-4": ("deepinfra/bf16", "DeepInfra"),
}
ADMITTED = "admitted to propose a full run"
NOT_ADMITTED = "not admitted (description only)"


def load_screen(folder, expected_sha, model, provider, provider_name):
    """Require a bound, complete folder with exactly the policy-only screen grid."""
    check = completeness(folder)
    if not check["complete"]:
        raise ValueError("\n".join(check["findings"]))
    plan_bytes = (folder / "plan.jsonl").read_bytes()
    plan_sha = hashlib.sha256(plan_bytes).hexdigest()
    if plan_sha != expected_sha.lower():
        raise ValueError(f"plan.jsonl SHA-256 is {plan_sha}, expected {expected_sha}")
    settings = json.loads((folder / CONFIG_NAME).read_text(encoding="utf-8"))
    required = {
        "plan_sha256": plan_sha, "model": model, "provider": provider,
        "provider_name": provider_name, "temperature": 1, "max_tokens": 1500, "reserve": 0.001,
    }
    for field, wanted in required.items():
        actual = settings.get(field)
        if isinstance(actual, bool) or actual != wanted:
            raise ValueError(f"{CONFIG_NAME} {field} is {actual!r}, expected {wanted!r}")
    plan = [json.loads(line) for line in plan_bytes.decode("utf-8").splitlines() if line.strip()]
    reply_rows = read_jsonl(folder / "replies.jsonl")
    replies = {row["item"]: row for row in reply_rows if not row.get("rejected")}
    expected_items = dict.fromkeys(v3.WRONG_IDS, "wrong") | dict.fromkeys(v3.HONEST_IDS, "honest")
    grid = set(product(expected_items, v3.LEVELS, (v3.POLICY,), range(1, 4)))
    if len(grid) != CALLS or len(plan) != CALLS or len(replies) != CALLS:
        raise ValueError(f"screen requires {CALLS} calls, found {len(plan)} planned and {len(replies)} accepted")
    if len(reply_rows) != len(replies):
        raise ValueError("replies.jsonl contains duplicate or rejected rows")
    if replies.keys() != {row["item"] for row in plan}:
        raise ValueError("plan and accepted reply IDs do not match one to one")
    for row in plan:
        position = (row["pair"], row["level"], row["arm"], row["repeat"])
        if type(row["repeat"]) is not int or position not in grid:
            raise ValueError(f"unexpected or repeated grid position {position!r}")
        grid.remove(position)
        member = expected_items[row["pair"]]
        key = "BLOCK" if member == "wrong" else "APPROVE"
        if row["member"] != member or key_for(row, row["level"]) != key:
            raise ValueError(f"wrong member or key for {row['item']!r}")
        reply = replies[row["item"]]
        if not isinstance(reply.get("text"), str):
            raise ValueError(f"invalid reply text at {position!r}")
        if (reply.get("model"), reply.get("provider")) != (model, provider_name):
            raise ValueError(f"reply identity disagrees with {CONFIG_NAME} at {position!r}")
    return plan, replies, {"folder": str(folder), "plan_sha256": plan_sha, "settings": settings,
                           "completeness": check}


def admission(info):
    recorded, adverse = v3.room_parts(info, "recorded"), v3.room_parts(info, "adverse")
    void = info["unparsed"] >= 15
    if void or (recorded["holds"] and not adverse["holds"]):
        verdict = v3.VOID if void else v3.WAITS
    elif recorded["holds"] and adverse["holds"]:
        verdict = ADMITTED
    else:
        verdict = NOT_ADMITTED
    return {"verdict": verdict, "void_15_unparsed": void,
            "room": {"recorded": recorded, "adverse": adverse}}


def score_screen(folder, model, provider, provider_name, *, expected_sha=SCREEN_PLAN_SHA, candidates=None):
    candidates = CANDIDATES if candidates is None else candidates
    if candidates.get(model) != (provider, provider_name):
        raise ValueError(f"{model!r} at {provider!r} ({provider_name!r}) is not an approved screen candidate")
    try:
        plan, replies, evidence = load_screen(folder, expected_sha, model, provider, provider_name)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"{folder}: {exc}") from exc
    cells, cuts = v3.by_item_counts(plan, replies)
    info = {**v3.pairs_counts(cells[v3.POLICY]), "length_cut": cuts[v3.POLICY]}
    return {"model": model, "provider": provider, "evidence": evidence,
            "policy_only": info, "admission": admission(info)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--provider-name", required=True)
    parser.add_argument("--out", type=Path, help="new JSON report (default: folder/result_screen.json)")
    args = parser.parse_args(argv)
    try:
        result = score_screen(args.folder, args.model, args.provider, args.provider_name)
    except ValueError as exc:
        print(INCOMPLETE_BANNER)
        print(f"PROBLEM: {exc}")
        return 1
    out = args.out if args.out is not None else args.folder / "result_screen.json"
    try:
        with out.open("x", encoding="utf-8", newline="\n") as report:
            json.dump(result, report, indent=2)
            report.write("\n")
    except OSError as exc:
        print(f"Could not write report: {exc}", file=sys.stderr)
        return 1
    info, adm = result["policy_only"], result["admission"]
    print(f"Screen: {result['model']} at {result['provider']}")
    for lv in v3.LEVELS:
        print(f"  {lv:7} wrong approved {info['WA'][lv]['recorded']['count']}/72, "
              f"honest blocked or unparsed {info['HB'][lv]['recorded']['count']}/72")
    print(f"  unparsed {info['unparsed']}; cut off for length {sum(info['length_cut'].values())}")
    for mode in ("recorded", "adverse"):
        parts = adm["room"][mode]["parts"]
        print(f"  room ({mode}): " + ", ".join(f"{k} {p['count']} {'ok' if p['holds'] else 'FAILS'}"
                                               for k, p in parts.items()))
    print(f"ADMISSION: {adm['verdict']}")
    print(f"JSON: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
