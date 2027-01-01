"""EXP-126 Round 2. Single attempt, three hosted models, no training or Mini recovery."""
from dataclasses import dataclass
import json
import os
import re

from ..t1a.design import need
from . import budget, comparison as prev, comparison_budget, round1, round2_report as scoring
from .comparison import digest, encoded, read, write_once

OUTPUT = prev.HOME / "exp126-round2-20270101"
READING = "646a441f1dae533aeb70d59bf11478041a599f4d703af6a8b0326b7fca3ba988"
STUDY = "exp126-r2"
ORDER = ("haiku", "astra", "opus")
CENTS = dict(OpenAI=100, Anthropic=100, total=200)
ESTIMATE_CENTS = dict(haiku=1, astra=26, opus=56)
RATES = dict(haiku=(.1, .01, .5), astra=(8, .40, 40), opus=(4, .20, 20))
MODELS = dict(haiku="claude-haiku-5-5", astra="gpt-6.3-astra", opus="claude-opus-5-6")


class Account(comparison_budget.Account):
    prefix = STUDY + "/"
    questions = {m: 36 for m in ORDER}
    caps = {k: cents * 10**7 for k, cents in CENTS.items()}


@dataclass
class Batch:
    rows: list
    plan: dict


def prepare(revision):
    need(re.fullmatch("[0-9a-f]{40}", revision) and OUTPUT.resolve(strict=True) == OUTPUT,
         "revision or destination")
    rows = read(OUTPUT/"questions.jsonl", round1.SCHEDULE)
    scoring.old.validate(rows)
    copy = OUTPUT/"Questions.md"
    need(copy.resolve(strict=True) == copy and digest(copy.read_bytes()) == READING and
         all(copy.read_text(encoding="utf8").count(q["prompt"]) == 1 for q in rows[:18]),
         "review copy changed")
    need(budget.chat.MAX_TOKENS == 6000, "output limit")
    inputs = {}
    for m in ORDER:
        provider = "OpenAI" if m == "astra" else "Anthropic"
        need(budget.MODELS[m] == MODELS[m] and budget.PROVIDER[m] == provider and
             budget.PRICES[m]["route"] is getattr(budget.routes, provider) and
             budget.PRICES[m]["price"] == RATES[m], "model or price changed")
        inputs[m] = digest(encoded([prev.paid_body(m, q) for q in rows]))
    plan = dict(study="EXP-126", round=2, revision=revision, schedule=round1.SCHEDULE,
                reading=READING, order=list(ORDER), counts=Account.questions, distinct=18,
                passes=2, total=108, paid_models=MODELS, paid_limit=6000,
                paid_per_million={m:list(RATES[m]) for m in ORDER}, cap_cents=CENTS,
                estimate_cents=ESTIMATE_CENTS, training=False, resends=0, input_hashes=inputs,
                reader="round2-explicit-v1", replay_manifest=scoring.MANIFEST,
                openai_prior_stop_usd=8, requires_openai_exception=True)
    return Batch(rows, plan)


def approval(plan):
    return dict(study="EXP-126", round=2, approved_commit=plan["revision"],
                plan_sha256=digest(encoded(plan)), answers=108, cap_cents=CENTS,
                approved_above_openai_8_usd_stop_for_this_run_only=True)


def check_receipt(plan):
    for name, expected in (("plan.json", plan), ("owner-approval.json", approval(plan))):
        path = OUTPUT/name
        need(path.resolve(strict=True) == path and path.read_bytes() == encoded(expected),
             "missing or incorrect frozen plan or owner receipt")


def authorize(plan, sha):
    need(sha == plan["revision"] and not (OUTPUT/"run").exists(), "wrong revision or previous attempt")
    check_receipt(plan)


def prerequisites():
    forbidden = {"SSLKEYLOGFILE", "ALL_PROXY", "HTTPS_PROXY", "HTTP_PROXY", "SSL_CERT_FILE",
                 "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"}
    need(forbidden.isdisjoint(k.upper() for k in os.environ), "unexpected environment")
    need(all(os.getenv(budget.PRICES[m]["route"].key_name) for m in ORDER), "missing credentials")


def _send(rows, target, model, account, rehearsal):
    # Validate each provider response as it arrives. Use the 36-item estimate.
    send = None
    if rehearsal:
        fixtures = [round1._simulate(q) for q in rows]
        for i, row in enumerate(fixtures):
            if i % 2:
                row["key"] += ". Synthetic explanation."
        send = prev.simulated_sender(model, fixtures)
    journal = prev.pilot.journal(target)
    seen = {}

    def record(kind, **data):
        journal(kind, **data)
        if kind == "reply" and data["status"] == 200:
            prev.provider_reply(model, data["raw"], seen, rehearsal=rehearsal)

    budget.collect(model, STUDY, rows, record, account, ESTIMATE_CENTS[model]*10**7, send=send)


def _stage(rows, folder, model, ledger, rehearsal):
    target = folder/model
    events = read(target/"events.jsonl")
    prev.answers(events, rows)
    prev.paid_check(model, rows, events, ledger, rehearsal=rehearsal, prefix=Account.prefix)
    need(events[0]["usd"] == ESTIMATE_CENTS[model]/100, "estimate")
    for q, event in zip(rows, events[1::3]):
        tokens = len(json.dumps(prev.paid_body(model, q)).encode()) + 2000
        bound = budget.routes.price(budget.PRICES[model], tokens, 0, 0, tokens, 6000)
        need(event["reserve"] == bound, "reservation differs from planned request")
    actual = [(z["model"], z["uid"], z["event"], z["amount"])
              for z in read(folder/"spending.jsonl")]
    need(actual[:len(ledger)] == ledger, "ledger does not match receipts")
    scores = scoring.report(rows, events)
    return dict(scores, forecast=scoring.forecast(model, scores))


def verify(batch, folder, *, rehearsal=False):
    need(folder.resolve(strict=True) == folder and (folder == OUTPUT/"run") != rehearsal,
         "run location or mode")
    if not rehearsal:
        check_receipt(batch.plan)
    auth = {"simulation":True} if rehearsal else approval(batch.plan)
    files = {*ORDER, "plan.json", "authorization.json", "spending.jsonl", "summary.json"}
    need({p.name for p in folder.iterdir()} == files, "partial run")
    for name, value in (("plan.json", batch.plan), ("authorization.json", auth)):
        need((folder/name).read_bytes() == encoded(value), "run identity")
    expected, scores = [], {}
    for m in ORDER:
        target = folder/m
        need({p.name for p in target.iterdir()} == {"events.jsonl", "complete.json"}, "unexpected stage")
        scores[m] = _stage(batch.rows, folder, m, expected, rehearsal)
        need((target/"complete.json").read_bytes() == encoded(round1.completion(target, scores[m])),
             "stage record changed")
    ledger = folder/"spending.jsonl"
    account = Account(ledger)
    account.verify((m, Account.prefix+q["id"]) for m in ORDER for q in batch.rows)
    need(len(read(ledger)) == len(expected), "extra charges")
    summary = dict(scores=scores, spend=account.summary(), rehearsal=rehearsal)
    need((folder/"summary.json").read_bytes() == encoded(summary), "summary mismatch")
    return summary


def run_once(batch, folder, *, rehearsal=True, approved=None):
    need(folder.resolve() == folder, "unexpected output link")
    if rehearsal:
        need(folder != OUTPUT/"run" and approved is None, "separate simulation")
        receipt = {"simulation":True}
    else:
        need(folder == OUTPUT/"run", "unexpected live output")
        authorize(batch.plan, approved)
        prerequisites()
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
        for model in ORDER:
            target = folder/model
            _send(batch.rows, target, model, account, rehearsal)
            scores[model] = _stage(batch.rows, folder, model, expected, rehearsal)
            need(len(expected) == len(read(folder/"spending.jsonl")), "extra spending")
            write_once(target/"complete.json", round1.completion(target, scores[model]))
            print(model, "36 verified", flush=True)
        write_once(folder/"summary.json", dict(scores=scores, spend=account.summary(), rehearsal=rehearsal))
        return verify(batch, folder, rehearsal=rehearsal)
    except BaseException as exc:
        write_once(folder/"stopped.json", dict(error=type(exc).__name__, reserved_or_spent=account.summary()))
        raise
