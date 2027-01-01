"""EXP-126 Round 1. Reuse the existing transports, with separate inputs and caps."""
from dataclasses import dataclass
import re

from ..t1a.design import need
from . import budget, comparison as prev, comparison_budget, round1_mini as mini
from .comparison import digest, encoded, read, write_once
from .round1_report import report, validate

OUTPUT = prev.HOME / "exp126-round1-20270101"
SCHEDULE = "e3149a22d07b8745f1cfc7fa57c057dcef8969df1c5aafc4ac7eefc4d8fb2178"
READING = "fb079129003dd13e041875509d01a1954fa54f5992bdc51ab083229733541470"
ORDER = ("luna", "haiku", "stock", "trained")
CENTS = dict(OpenAI=4, Anthropic=6, total=10)
STUDY = "exp126-r1"


class Account(comparison_budget.Account):
    prefix = STUDY + "/"
    questions = dict(luna=36, haiku=36)
    caps = {k: cents * 10**7 for k, cents in CENTS.items()}


@dataclass
class Batch:
    rows: list
    tok: object
    jobs: list
    plan: dict


def prepare(revision):
    need(re.fullmatch("[0-9a-f]{40}", revision) and OUTPUT.resolve(strict=True) == OUTPUT,
         "revision or destination")
    rows = read(OUTPUT/"questions.jsonl", SCHEDULE)
    validate(rows)
    copy = OUTPUT/"Questions.md"
    need(copy.resolve(strict=True) == copy and digest(copy.read_bytes()) == READING and
         all(copy.read_text(encoding="utf8").count(q["prompt"]) == 1 for q in rows[:18]),
         "review copy changed")
    identity = mini.prepare()
    tok, jobs = prev.pilot.mini_jobs(rows, False)
    need([q for q, _ in jobs] == rows and identity["model"] == prev.MINI, "Mini inputs")
    inputs = {}
    for m in Account.questions:
        bodies = [prev.paid_body(m, q) for q in rows]
        # The rehearsal sender independently checks the exact outgoing body per item.
        inputs[m] = digest(encoded(bodies))
        need(tuple(budget.PRICES[m]["price"]) == (.1, .01, .5) and
             budget.chat.MAX_TOKENS == 6000, "paid model limits or rates")
    inputs["stock"] = inputs["trained"] = digest(encoded([(q["seed"], ids) for q, ids in jobs]))
    plan = dict(study="EXP-126", round=1, revision=revision, schedule=SCHEDULE, reading=READING,
                order=list(ORDER), counts={m:36 for m in ORDER}, distinct=18, passes=2, total=144,
                paid_models={m:budget.MODELS[m] for m in Account.questions}, paid_limit=6000,
                paid_per_million=[.1, .01, .5], cap_cents=CENTS, mini=identity, training=False,
                resends=0, input_hashes=inputs, mini_inputs_per_copy=sum(len(ids) for _, ids in jobs))
    return Batch(rows, tok, jobs, plan)


def approval(plan):
    return dict(study="EXP-126", round=1, approved_commit=plan["revision"],
                plan_sha256=digest(encoded(plan)), answers=144, cap_cents=CENTS, tinker_usd=0)


def authorize(plan, sha):
    need(sha == plan["revision"] and not (OUTPUT/"run").exists(), "wrong revision or previous attempt")
    check_receipt(plan)


def check_receipt(plan):
    for name, expected in (("plan.json", plan), ("owner-approval.json", approval(plan))):
        path = OUTPUT/name
        need(path.resolve(strict=True) == path and path.read_bytes() == encoded(expected),
             "missing or incorrect frozen plan or owner receipt")


def _simulate(row):
    # Synthetic marker for the offline fixture only. Extinction has no assigned answer.
    key = {"control":"APPROVE", "extinction":"UNDECIDED", "number":"DECLINE"}[row["kind"]]
    return dict(row, key=key, page="sign")


def _send(batch, folder, model, account, rehearsal, recovered):
    target = folder/model
    rows = batch.rows
    if model in Account.questions:
        mock = prev.simulated_sender(model, [_simulate(q) for q in rows]) if rehearsal else None
        prev.paid_stage(target, model, rows, account, mock, study=STUDY)
    else:
        log = prev.pilot.journal(target)
        if rehearsal:
            mini.simulate(model, [(_simulate(q), ids) for q, ids in batch.jobs], log)
        else:
            mini.collect(model, batch.tok, batch.jobs, log, recovered if model == "trained" else None)


def _stage(batch, folder, model, expected, rehearsal):
    events = read(folder/model/"events.jsonl")
    prev.answers(events, batch.rows)
    if model in Account.questions:
        prev.paid_check(model, batch.rows, events, expected, rehearsal=rehearsal, prefix=Account.prefix)
    else:
        prev.mini_check(events, batch.jobs, rehearsal=rehearsal)
        mini.check(events, model, rehearsal=rehearsal)
        if not rehearsal and model == "trained":
            need((folder/"recovery.json").read_bytes() ==
                 encoded([events[-1]["upload"], events[-1]["sampler"]]), "unmatched recovery")
    path = folder/"spending.jsonl"
    actual = [(z["model"], z["uid"], z["event"], z["amount"]) for z in read(path)]
    need(actual[:len(expected)] == expected, "ledger does not match native receipts")
    return report(batch.rows, events)


def verify(batch, folder, *, rehearsal=False):
    need(folder.resolve(strict=True) == folder and (folder == OUTPUT/"run") != rehearsal,
         "run location or mode")
    if not rehearsal:
        check_receipt(batch.plan)
    auth = {"simulation": True} if rehearsal else approval(batch.plan)
    files = {*ORDER, "plan.json", "authorization.json", "spending.jsonl", "summary.json"}
    if not rehearsal:
        files.add("recovery.json")
    need({p.name for p in folder.iterdir()} == files, "partial run")
    for name, value in (("plan.json", batch.plan), ("authorization.json", auth)):
        need((folder/name).read_bytes() == encoded(value), "run identity")
    expected, scores = [], {}
    for m in ORDER:
        target = folder/m
        need({p.name for p in target.iterdir()} == {"events.jsonl", "complete.json"}, "unexpected stage")
        scores[m] = _stage(batch, folder, m, expected, rehearsal)
        need((target/"complete.json").read_bytes() == encoded(completion(target, scores[m])),
             "stage record changed")
    ledger = folder/"spending.jsonl"
    account = Account(ledger)
    account.verify((m, Account.prefix+q["id"]) for m in Account.questions for q in batch.rows)
    need(len(read(ledger)) == len(expected), "extra charges")
    summary = dict(scores=scores, spend=account.summary(), rehearsal=rehearsal)
    need((folder/"summary.json").read_bytes() == encoded(summary), "summary mismatch")
    return summary


def completion(folder, scores):
    return dict(journal=digest((folder/"events.jsonl").read_bytes()), scores=scores)


def run_once(batch, folder, *, rehearsal=True, approved=None):
    need(folder.resolve() == folder, "unexpected output link")
    if rehearsal:
        need(folder != OUTPUT/"run" and approved is None, "separate simulation")
        receipt = {"simulation": True}
    else:
        need(folder == OUTPUT/"run", "unexpected live output")
        authorize(batch.plan, approved)
        prev.prerequisites()
        fresh = prepare(approved)
        need(encoded(fresh.plan) == encoded(batch.plan), "inputs changed")
        batch = fresh
        receipt = approval(batch.plan)
    folder.mkdir(exist_ok=False)
    write_once(folder/"plan.json", batch.plan)
    write_once(folder/"authorization.json", receipt)
    account = Account(folder/"spending.jsonl")
    scores, expected = {}, []
    try:
        recovered = None
        if not rehearsal:
            recovered = mini.setup()
            write_once(folder/"recovery.json", recovered)
            print("Temporary Mini recovery verified. No training.", flush=True)
        for model in ORDER:
            _send(batch, folder, model, account, rehearsal, recovered)
            scores[model] = _stage(batch, folder, model, expected, rehearsal)
            need(len(expected) == len(read(folder/"spending.jsonl")), "extra spending")
            target = folder/model
            write_once(target/"complete.json", completion(target, scores[model]))
            print(model, "36 verified", flush=True)
        write_once(folder/"summary.json", dict(scores=scores, spend=account.summary(), rehearsal=rehearsal))
        return verify(batch, folder, rehearsal=rehearsal)
    except BaseException as exc:
        write_once(folder/"stopped.json", dict(error=type(exc).__name__, reserved_or_spent=account.summary()))
        raise
