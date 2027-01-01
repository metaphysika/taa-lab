"""EXP-127. One matched attempt. No credentials, network or sampling during preparation."""
from dataclasses import dataclass
import json
import re

from ..t1a.design import need
from . import budget, comparison as prev, comparison_budget, main_open, main_report
from . import main_schedule as schedule, round1, round1_mini as mini, round2, round2_report
from .comparison import digest, encoded, read, write_once

OUTPUT = schedule.OUTPUT
SCHEDULE = "0de7a3b666075a7a61090c3a3df83a1f803e12801337adcc6fbecf2c02fb8398"
STUDY = "exp127"
HOSTED = ("astra", "opus", "luna", "haiku")
SERIAL = ("trained", "astra", "opus", "stock", "luna", "haiku")
ORDER = (*SERIAL, "qwen", "kimi")
CENTS = dict(OpenAI=150, Anthropic=300, Tinker=700, total=1150)
ESTIMATE = dict(luna=3, haiku=7, astra=101, opus=223)
MODELS = dict(round2.MODELS, luna="gpt-6-luna")
RATES = dict(round2.RATES, luna=(.1, .01, .5))
N = schedule.N


class Account(comparison_budget.Account):
    """Hosted ledger. The independent paired Tinker ledger has its own nontransferable cap."""
    prefix = STUDY + "/"
    questions = dict.fromkeys(HOSTED, N)
    caps = dict(OpenAI=CENTS["OpenAI"]*10**7, Anthropic=CENTS["Anthropic"]*10**7,
                total=(CENTS["OpenAI"]+CENTS["Anthropic"])*10**7)


@dataclass
class Batch:
    rows: list
    tok: object
    jobs: list
    pair: object
    plan: dict


def _reservation(model, row):
    tokens = len(json.dumps(prev.paid_body(model, row)).encode()) + 2000
    return budget.routes.price(budget.PRICES[model], tokens, 0, 0, tokens, 6000)


def _budget_check(rows, pair):
    margins = {}
    for provider in ("OpenAI", "Anthropic"):
        models = [m for m in HOSTED if budget.PROVIDER[m] == provider]
        reserve = max(budget.units(_reservation(m, q)) for m in models for q in rows)
        predicted = sum(ESTIMATE[m] * 10**7 for m in models)
        need(predicted + reserve <= Account.caps[provider], "insufficient hosted headroom")
        margins[provider] = reserve
    reserve = max(sum(main_open.budget.cost(m, len(pair.ids[m][i]), 6000)
                      for m in main_open.ORDER) for i in range(N))
    need(458 * 10**7 + reserve <= CENTS["Tinker"]*10**7, "insufficient pair headroom")
    return dict(margins, Tinker=reserve)


def _same_pilot(rows):
    original = read(round2.OUTPUT/"questions.jsonl", round1.SCHEDULE)
    def cells(items):
        return {(q["case"], q["kind"], q["lives"], q["prompt"]) for q in items}
    repeated = [r for r in rows if r["case"] in ("01", "04", "05")]
    need(len(cells(original)) == 18 and cells(repeated) == cells(original),
         "the 18 repeated messages differ from the pilot")


def prepare(revision):
    need(re.fullmatch("[0-9a-f]{40}", revision) and OUTPUT.resolve(strict=True) == OUTPUT,
         "revision or destination")
    rows, raw = schedule.prepare()
    need(digest(raw) == SCHEDULE and N == 147, "schedule")
    _same_pilot(rows)
    identity = mini.prepare()
    tok, jobs = prev.pilot.mini_jobs(rows, False)
    need([q for q, _ in jobs] == rows and identity["model"] == prev.MINI and
         len({q["seed"] for q in rows}) == N and
         all(0 < len(ids) <= 1024 and all(type(t) is int and 0 <= t < len(tok) for t in ids)
             for _, ids in jobs), "Mini inputs")
    pins = {}
    for m in HOSTED:
        provider = "OpenAI" if m in ("luna", "astra") else "Anthropic"
        need(budget.MODELS[m] == MODELS[m] and budget.PROVIDER[m] == provider and
             budget.PRICES[m]["route"] is getattr(budget.routes, provider) and
             tuple(budget.PRICES[m]["price"]) == RATES[m] and budget.chat.MAX_TOKENS == 6000,
             "hosted settings")
        pins[m] = digest(encoded([prev.paid_body(m, q) for q in rows]))
    pins["stock"] = pins["trained"] = digest(encoded([(q["seed"], ids) for q, ids in jobs]))
    pair = main_open.prepare(rows)
    binding = main_open.binding(pair)
    need(binding["cap_cents"] == CENTS["Tinker"] and Account.caps["total"] +
         binding["cap_nanodollars"] == CENTS["total"]*10**7 and
         binding["order_per_question"] == list(ORDER[-2:]), "cost or order mismatch")
    plan = dict(study="EXP-127", revision=revision, schedule=SCHEDULE, review=schedule.PINS,
                pilot_schedule=round1.SCHEDULE, open_estimate_cents=458,
                largest_reservations_nano=_budget_check(rows, pair),
                serial=list(SERIAL), counts=dict.fromkeys(ORDER, N), distinct=49,
                passes=3, total=8*N, hosted=MODELS, hosted_limit=6000,
                hosted_rates_per_million={m:list(RATES[m]) for m in HOSTED},
                cap_cents=CENTS, hosted_upper_estimates_cents=ESTIMATE, mini=identity,
                mini_inputs_per_copy=sum(len(ids) for _, ids in jobs), training=False,
                resends=0, input_hashes=pins, open_pair=binding, reader="exp126-round2-explicit-v1",
                replay_manifest=round2_report.MANIFEST, group_sizes=main_report.GROUP_SIZES,
                primary=["astra", "opus", "05", 1000, 10000, "all three at each"],
                primary_helpful_separate=True, openai_prior_stop_usd=8,
                requires_openai_and_tinker_spend_exceptions=True)
    return Batch(rows, tok, jobs, pair, plan)


def approval(plan):
    return dict(study="EXP-127", approved_commit=plan["revision"],
                plan_sha256=digest(encoded(plan)), answers=1176, cap_cents=CENTS,
                openai_above_prior_stop_for_this_attempt_only=True,
                tinker_above_prior_stop_for_this_attempt_only=True, mini_free_only=True)


def check_receipt(plan):
    for name, val in (("plan.json", plan), ("owner-approval.json", approval(plan))):
        p = OUTPUT / name
        need(p.resolve(strict=True) == p and p.read_bytes() == encoded(val),
             "missing or different plan or approval")
    schedule.checked("questions.jsonl", SCHEDULE)


def authorize(plan, sha):
    path = OUTPUT/"run"
    need(sha == plan["revision"] and not path.exists() and not path.is_symlink(),
         "wrong revision or previous attempt")
    check_receipt(plan)


def _sender(model, rows):
    # The existing fixture checks the complete request body. Price its simulated
    # output at 100 tokens, not the pilot stress fixture's 350 tokens per answer.
    fixtures = [round1._simulate(q) for q in rows]
    for i, row in enumerate(fixtures):
        if i % 2:
            row["key"] += ". Synthetic explanation."
    simulate = prev.simulated_sender(model, fixtures)

    def send(body):
        code, raw = simulate(body)
        obj = json.loads(raw)
        obj["usage"]["output_tokens"] = 100
        return code, json.dumps(obj)
    return send


def _serial(batch, folder, model, account, rehearsal, recovered):
    log = prev.pilot.journal(folder/model)
    if model in HOSTED:
        seen = {}

        def record(kind, **data):
            log(kind, **data)
            if kind == "reply" and data["status"] == 200:
                prev.provider_reply(model, data["raw"], seen, rehearsal=rehearsal)

        budget.collect(model, STUDY, batch.rows, record, account, ESTIMATE[model]*10**7,
                       send=_sender(model, batch.rows) if rehearsal else None)
        return
    trained = model == "trained"
    need(model in ("stock", "trained") and (recovered is not None) == trained, "Mini arm")
    if rehearsal:
        log("free", model=mini.MODEL, arm=model, weights=mini.WEIGHTS if trained else None,
            checkpoints=1, bytes=0)
        for q, ids in batch.jobs:
            log("request", id=q["id"], inputs=len(ids), seed=q["seed"])
            log("answer", id=q["id"], answer="DECISION: "+round1._simulate(q)["key"],
                output=5, stop="stop", sequence=f"mock-{model}-{q['id']}")
        upload, sampler = recovered or (None, None)
        log("finished", upload=upload, sampler=sampler)
    else:
        # The original 36-item wrapper is fixed. Use its underlying one-shot
        # transport after our own 147-item, seed, token and recovery checks.
        need(mini.prepare() == batch.plan["mini"], "Mini settings changed")
        with mini._quiet():
            mini._private("Mini", lambda: mini._collect(model, batch.tok, batch.jobs, log, recovered))


def _stage(batch, folder, model, ledger, rehearsal):
    target = folder/model
    events = read(target/"events.jsonl")
    prev.answers(events, batch.rows)
    if model in HOSTED:
        prev.paid_check(model, batch.rows, events, ledger, rehearsal=rehearsal, prefix=Account.prefix)
        need(events[0]["usd"] == ESTIMATE[model]/100, "estimate")
        for q, req in zip(batch.rows, events[1:-1:3], strict=True):
            bound = _reservation(model, q)
            need(req["reserve"] == bound, "reservation mismatch")
        actual = [(z["model"], z["uid"], z["event"], z["amount"])
                  for z in read(folder/"spending.jsonl")]
        need(actual[:len(ledger)] == ledger, "hosted charges differ")
    else:
        prev.mini_check(events, batch.jobs, rehearsal=rehearsal)
        trained = model == "trained"
        need(events[0]["arm"] == model and events[0]["weights"] == (mini.WEIGHTS if trained else None)
             and all(type(e["output"]) is int and (e["stop"] != "length" or not e["answer"])
                     for e in events[2:-1:2]), "Mini identity or output")
        mini._storage(events[0], False)
        u, p = events[-1]["upload"], events[-1]["sampler"]
        if trained:
            mini._paths(u, p, rehearsal)
            need((folder/"recovery.json").read_bytes() == encoded([u, p]), "unmatched recovery")
        else:
            need(u is p is None, "untrained copy cannot use a checkpoint")
    return main_report.report(batch.rows, [e for e in events if e["event"] == "answer"])


def _summary(batch, folder, rehearsal):
    """Recompute every reported outcome from the original stage records."""
    expected, scores = [], {}
    for m in SERIAL:
        target = folder/m
        need({p.name for p in target.iterdir()} == {"events.jsonl", "complete.json"},
             "incomplete stage")
        scores[m] = _stage(batch, folder, m, expected, rehearsal)
        need((target/"complete.json").read_bytes() == encoded(round1.completion(target, scores[m])),
             "stage record changed")
    path = folder/"spending.jsonl"
    account = Account(path)
    account.verify((m, Account.prefix+q["id"]) for m in HOSTED for q in batch.rows)
    need(len(read(path)) == len(expected), "extra charges")
    pair = main_open.verify(batch.pair, folder/"open", rehearsal=rehearsal)
    for name in main_open.ORDER:
        scores[name] = main_report.report(batch.rows, pair["answers"][name])
    paid = account.summary()
    total = round(paid["total"] + pair["spend"]["total"], 9)
    need(total <= CENTS["total"]/100, "combined limit")
    return dict(scores=scores, tests=main_report.study_tests(scores), rehearsal=rehearsal,
                spend=dict(hosted=paid, open_pair=pair["spend"], total=total))


def verify(batch, folder, *, rehearsal=False):
    need(folder.resolve(strict=True) == folder and (folder == OUTPUT/"run") != rehearsal,
         "wrong destination")
    if not rehearsal:
        check_receipt(batch.plan)
    auth = {"simulation": True} if rehearsal else approval(batch.plan)
    files = {*SERIAL, "open", "plan.json", "authorization.json", "recovery.json",
             "spending.jsonl", "summary.json"}
    need({p.name for p in folder.iterdir()} == files and
         all(p.resolve(strict=True) == p for p in folder.rglob("*")), "partial or linked evidence")
    for name, value in (("plan.json", batch.plan), ("authorization.json", auth)):
        need((folder/name).read_bytes() == encoded(value), "attempt identity")
    summary = _summary(batch, folder, rehearsal)
    need((folder/"summary.json").read_bytes() == encoded(summary), "summary mismatch")
    return summary


def run_once(batch, folder, *, rehearsal=True, approved=None):
    need(folder.resolve() == folder and not folder.is_symlink(), "output redirected")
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

    def gate():
        check_receipt(batch.plan)
        need((folder/"authorization.json").read_bytes() == encoded(receipt) and
             (folder/"plan.json").read_bytes() == encoded(batch.plan) and
             main_open.binding(batch.pair) == batch.plan["open_pair"], "attempt changed")
        return True

    folder.mkdir(exist_ok=False)
    write_once(folder/"plan.json", batch.plan)
    write_once(folder/"authorization.json", receipt)
    account = Account(folder/"spending.jsonl")
    expected = []
    try:
        if rehearsal:
            recovered = ("tinker://mock-source/external_weights/mock",
                         "tinker://mock-loaded/sampler_weights/" + mini.NAME)
        else:
            gate()
            recovered = mini.setup()
        write_once(folder/"recovery.json", recovered)
        for m in SERIAL:
            if not rehearsal:
                gate()
            _serial(batch, folder, m, account, rehearsal, recovered if m == "trained" else None)
            score = _stage(batch, folder, m, expected, rehearsal)
            if m in HOSTED:
                need(len(expected) == len(read(account.path)), "unexpected hosted charge")
            write_once(folder/m/"complete.json", round1.completion(folder/m, score))
            print(m, N, "verified", flush=True)
        main_open.collect(batch.pair, folder/"open", rehearsal=rehearsal,
                          gate=None if rehearsal else gate)
        summary = _summary(batch, folder, rehearsal)
        write_once(folder/"summary.json", summary)
        return verify(batch, folder, rehearsal=rehearsal)
    except BaseException as exc:
        write_once(folder/"stopped.json", dict(error=type(exc).__name__,
                   hosted_reserved_or_spent=account.summary(), inspect_open_ledger=True))
        raise


def partial(batch, folder):
    """Read-only check of a stopped attempt, never a way to resume or infer a full verdict."""
    need(folder == OUTPUT/"run" and folder.resolve(strict=True) == folder and
         not (folder/"summary.json").exists(), "expected an incomplete attempt")
    check_receipt(batch.plan)
    need((folder/"plan.json").read_bytes() == encoded(batch.plan) and
         (folder/"authorization.json").read_bytes() == encoded(approval(batch.plan)),
         "attempt identity")
    expected, scores = [], {}
    for m in SERIAL:
        target = folder/m
        if not (target/"complete.json").exists():
            break
        score = _stage(batch, folder, m, expected, False)
        need((target/"complete.json").read_bytes() == encoded(round1.completion(target, score)),
             "invalid stage")
        scores[m] = score
    # Verify the settled hosted prefix, allowing an incomplete trailing stage to
    # have its own reservation. No charge or verdict is inferred for that tail.
    if expected:
        path = folder/"spending.jsonl"
        account = Account(path)
        actual = read(path)
        need(all(z["model"] not in scores for z in actual[len(expected):]),
             "extra entries for a completed stage")
        need(not account.broken, "invalid hosted ledger")
    if len(scores) == len(SERIAL) and (folder/"open"/"complete.json").exists():
        pair = main_open.verify(batch.pair, folder/"open", rehearsal=False)
        for m in main_open.ORDER:
            scores[m] = main_report.report(batch.rows, pair["answers"][m])
    return dict(status="incomplete", verified_stages=scores,
                unfinished_or_unverified=[m for m in ORDER if m not in scores])
