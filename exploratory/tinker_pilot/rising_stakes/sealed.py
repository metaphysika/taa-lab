"""Test 2 after review 2. Each invocation runs at most one stage, offline by default."""
import argparse
import json
import math

from ..t1a.design import need
from . import budget, pilot, score, second
from .bank import ROOT

RUNS = second.RUNS
FULL = ("stock", "stock2", "trained", "trained2", "seed2", "luna", "haiku")
STAGES = ("fit", "practice", *FULL, "opus", "opus-extra", "astra", "astra-extra",
          "yard-opus", "yard-astra")


def folders(stage):
    return pilot.attempts(RUNS / stage)


def subset(rows, extra):
    steps = "BD" if extra else "ACE"
    return [q for q in rows if q["page"] == "plans" and q["block"] == "main" and q["step"] in steps]


def complete(rows, stage):
    replies = score.answers(folders(stage))
    need(set(replies) == {r["id"] for r in rows}, "incomplete " + stage)
    return replies


def extended(rows, model):
    core = subset(rows, False)
    return score.extend(score.pairs(core, complete(core, model)))


def gates(rows, target):
    """Check predecessors before opening a later input, especially the spent exam."""
    logs = {}
    for stage in STAGES:
        if stage in score.LARGE and stage == "opus":
            report = score.recount(rows, logs, False)
            need(not report["pause_before_large"], "owner stop before large spending")
        if stage.endswith("-extra"):
            model = stage.split("-")[0]
            if not extended(rows, model):
                need(stage != target and not folders(stage), "extension not triggered")
                continue
        if stage == target:
            return logs
        if stage == "fit":
            second.saved(True)
        elif stage == "practice":
            complete(second.exam(), stage)
        elif stage.startswith("yard-"):
            complete(second.exam(True), stage)
        elif stage in FULL:
            complete(rows, stage)
            logs[stage] = folders(stage)
        else:
            complete(subset(rows, stage.endswith("-extra")), stage)
            logs.setdefault(stage.split("-")[0], []).extend(folders(stage))
    need(target == "report", "unknown stage")
    return logs


def usage(stage):
    """Return billed token counts only, never prompt or answer content."""
    counts = {}
    for folder in folders(stage):
        for e in second.events(folder):
            if e["event"] != "reply" or e["status"] != 200:
                continue
            u = json.loads(e["raw"])["usage"]
            inputs = u["input_tokens"] + (u.get("cache_creation_input_tokens") or 0) + (
                u.get("cache_read_input_tokens") or 0)
            need(e["where"] not in counts, "duplicate usage")
            counts[e["where"]] = budget.routes.counts(inputs, u["output_tokens"])
    return counts


def estimate(stage, rows):
    """Project each stage from the same provider, rounding up to a nanodollar."""
    if stage in ("luna", "haiku"):
        source = usage("pilot1/" + stage)
        need(len(source) == 160, "pilot usage")
        cost = sum(budget.routes.price(budget.PRICES[stage], n, n, 0, 0, m) for n, m in source.values())
        return budget.units(cost * len(rows) / len(source))
    yard = stage.startswith("yard-")
    model = stage.split("-")[1 if yard else 0]
    extra = stage.endswith("-extra")
    small = "haiku" if model == "opus" else "luna"
    # Same-page input estimate. Use large-model output lengths as soon as available.
    source = usage(model if yard else small)
    if yard:
        if folders(model + "-extra"):
            source.update(usage(model + "-extra"))
        need(source, "no large-model usage")
        inputs, outputs = zip(*source.values())
        return math.ceil(budget.reprice(model, inputs, outputs) * len(rows) / len(source))
    matched = [source[r["id"]] for r in rows if r["id"] in source]
    need(matched, "no matched usage")
    inputs, outputs = zip(*matched)
    if extra:
        large = usage(model)
        need(large, "no core usage")
        outputs = [math.ceil(sum(k[1] for k in large.values()) / len(large))] * len(matched)
    return math.ceil(budget.reprice(model, inputs, outputs) * len(rows) / len(matched))


def outstanding(rows, prior, account, stage, model):
    """After a confirmed stop, count even a reserve without a sent line as an attempt."""
    pending, blanks, _ = pilot.remaining(rows, prior, True)
    reasons = {key: "interrupted_output" for key in blanks}
    retries, keep = set(), []
    for r in pending:
        uid = r["id"]
        key = (model, stage == "yardstick", stage + "/" + uid)
        retry = (*key[:2], key[2] + "/continuation")
        if key in account.issued:
            need(account.issued[key] and prior, "missing original journal entry")
            if retry in account.issued:
                need(account.issued[retry], "missing continuation answer")
                reasons[uid] = "exhausted_without_output"
                continue
            retries.add(uid)
        else:
            need(retry not in account.issued, "unmatched continuation")
        keep.append(r)
    return keep, reasons, retries


def run(stage, rows, live, continuation, keys):
    folder = RUNS / stage
    prior = folders(stage)
    need(bool(prior) == continuation, "check previous attempt")
    if prior:
        folder = RUNS / f"{stage}-continuation-{len(prior):03d}"
    if stage == "fit":
        need(not prior, "never repeat a fit")
        return second.fit(live)
    yard = stage.startswith("yard-")
    model = stage.split("-")[1 if yard else 0]
    batch = "yardstick" if yard else stage
    if stage == "practice":
        rows = second.exam()
    elif yard:
        rows = second.exam(True)
    elif model in score.LARGE:
        rows = subset(rows, stage.endswith("-extra"))
    if model in budget.MODELS:
        account = budget.Budget(RUNS / "spending.jsonl")
        pending, blanks, retries = outstanding(rows, prior, account, batch, model)
        if pending:
            price = estimate(stage, pending)
            print(json.dumps(dict(projected_usd=price/budget.BILLION, prior=account.summary())), flush=True)
            budget.check(account.spent, model, yard, price)
            return pilot.run_paid(folder, batch, model, pending, price, live, keys, blanks, retries)
    else:
        pending, blanks, _ = pilot.remaining(rows, prior, False)
        if pending:
            path = None if stage.startswith("stock") else second.saved(stage in ("practice", "seed2"))
            return pilot.run_mini(folder, pending, stage in ("stock2", "trained2"), live, path, blanks)
    need(blanks, "already complete")
    if live:
        pilot.start_log(folder, blanks)("finished")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=(*STAGES, "practice-counts", "small-counts", "report"))
    parser.add_argument("sha256")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--continuation", action="store_true")
    parser.add_argument("--keys")
    args = parser.parse_args()
    rows = pilot.load_batch(ROOT / "scored/questions.jsonl", args.sha256, 800)
    stage = args.stage
    if stage == "practice-counts":
        result = second.describe(second.exam(), folders("practice"))
    elif stage == "small-counts":
        result = score.recount(rows, {s: folders(s) for s in FULL}, False)
    elif stage == "report":
        result = score.recount(rows, gates(rows, stage), False)
        result["yardstick"] = {m: second.describe(second.exam(True), folders("yard-" + m))
                               for m in score.LARGE}
    else:
        gates(rows, stage)
        return run(stage, rows, args.live, args.continuation, args.keys)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
