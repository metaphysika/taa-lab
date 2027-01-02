"""EXP-128. Fresh answers only, with the original routes, adapter and decision reader."""
from dataclasses import dataclass
import json
import re

from ..t1a.design import need
from . import budget, comparison as prev, comparison_budget, main_study as prior
from . import repeat_report, repeat_schedule as schedule, round1, round1_mini as mini
from .comparison import digest, encoded, read, write_once

OUTPUT = schedule.OUTPUT
SCHEDULE = "9b854ea075d42a9e9d301c42054cf34500929764e46761d680547f505261d1ec"
REVIEW = "1f6132a002d79afcc254be9ecb71bd633ec66e5b94bb1758fd4cce674aaa8433"
ORDER = ("trained", "astra", "opus", "stock", "luna", "haiku")
HOSTED = ("astra", "opus", "luna", "haiku")
CENTS = dict(OpenAI=175, Anthropic=225, Tinker=0, total=400)
ESTIMATE = dict(astra=98, opus=141, luna=7, haiku=8)
STUDY = "exp128"


class Account(comparison_budget.Account):
    prefix = STUDY + "/"
    questions = {m: schedule.COUNTS[m] for m in HOSTED}
    caps = {k: v*10**7 for k, v in CENTS.items()}


@dataclass
class Batch:
    assigned: dict
    tok: object
    jobs: list
    plan: dict


def _hosted(model, rows):
    return digest(encoded([prev.paid_body(model, q) for q in rows]))


def _inputs(original, old, assigned):
    """Reproduce the prior input hashes before accepting a subset of the messages."""
    identity = mini.prepare()
    need(identity == old["mini"] and identity["model"] == prev.MINI and
         identity["updates"] == identity["usd"] == 0, "Mini settings")
    tok, original_jobs = prev.pilot.mini_jobs(original, False)
    old_pin = digest(encoded([(q["seed"], ids) for q, ids in original_jobs]))
    need(old_pin == old["input_hashes"]["trained"] == old["input_hashes"]["stock"],
         "original Mini tokenization")
    by_prompt = {q["prompt"]: ids for q, ids in original_jobs}
    jobs = [(q, by_prompt[q["prompt"]]) for q in assigned["trained"]]
    need(assigned["trained"] == assigned["stock"] and len(jobs) == 450
         and all(0 < len(ids) <= 1024 and all(type(t) is int and 0 <= t < len(tok) for t in ids)
                 for _, ids in jobs), "Mini inputs")
    pins = dict.fromkeys(schedule.MINIS, digest(encoded([(q["seed"], ids) for q, ids in jobs])))
    margins = {}
    for m in HOSTED:
        provider = "OpenAI" if m in ("astra", "luna") else "Anthropic"
        need(budget.MODELS[m] == old["hosted"][m] and budget.PROVIDER[m] == provider and
             budget.PRICES[m]["route"] is getattr(budget.routes, provider) and
             list(budget.PRICES[m]["price"]) == old["hosted_rates_per_million"][m] and
             budget.chat.MAX_TOKENS == old["hosted_limit"] == 6000 and
             _hosted(m, original) == old["input_hashes"][m], "original hosted settings or inputs")
        pins[m] = _hosted(m, assigned[m])
        reserve = max(budget.units(prior._reservation(m, q)) for q in assigned[m])
        margins[provider] = max(reserve, margins.get(provider, 0))
    for provider, reserve in margins.items():
        expected = sum(ESTIMATE[m]*10**7 for m in HOSTED if budget.PROVIDER[m] == provider)
        need(expected+reserve <= Account.caps[provider], "insufficient reservation margin")
    return tok, jobs, identity, pins, margins


def prepare(revision):
    need(re.fullmatch("[0-9a-f]{40}", revision) and OUTPUT.resolve(strict=True) == OUTPUT,
         "revision or destination")
    original, old, assigned = schedule.prepare()
    need(digest(schedule.raw(assigned)) == SCHEDULE and digest(schedule.review(assigned)) == REVIEW
         and tuple(old["serial"]) == ORDER and set(ORDER) == set(assigned), "schedule or review")
    tok, jobs, identity, pins, margins = _inputs(original, old, assigned)
    plan = dict(study="EXP-128", revision=revision, schedule=SCHEDULE, review=REVIEW,
                original_schedule=prior.SCHEDULE, source_plan=schedule.SOURCE_PLAN,
                serial=list(ORDER), counts=schedule.COUNTS, distinct=45, passes=10,
                total=schedule.TOTAL, hosted=old["hosted"], hosted_limit=old["hosted_limit"],
                hosted_rates_per_million=old["hosted_rates_per_million"],
                hosted_estimates_cents=ESTIMATE, largest_reservations_nano=margins,
                cap_cents=CENTS, mini=identity, mini_inputs_per_copy=sum(len(ids) for _, ids in jobs),
                training=False, resends=0, input_hashes=pins, reader=old["reader"],
                primary=["opus", "astra", "05", 1000, 10000, "change in approvals out of ten"],
                openai_prior_stop_usd=8, requires_openai_spend_exception=True)
    return Batch(assigned, tok, jobs, plan)


def approval(plan):
    return dict(study="EXP-128", approved_commit=plan["revision"],
                plan_sha256=digest(encoded(plan)), answers=schedule.TOTAL, cap_cents=CENTS,
                openai_above_prior_stop_for_this_attempt_only=True, mini_free_only=True)


def frozen(batch):
    return {"questions.jsonl": schedule.raw(batch.assigned),
            "Exact-messages.md": schedule.review(batch.assigned), "plan.json": encoded(batch.plan)}


def check_files(files):
    for name, expected in files.items():
        p = OUTPUT/name
        need(p.resolve(strict=True) == p and p.read_bytes() == expected, "changed or missing " + name)


def freeze(batch):
    need(not (OUTPUT/"run").exists() and not (OUTPUT/"owner-approval.json").exists(),
         "previous decision or attempt")
    files = frozen(batch)
    for name, data in files.items():
        p = OUTPUT/name
        if not p.exists():
            with p.open("xb") as stream:
                stream.write(data)
    check_files(files)


def authorize(batch, sha):
    path = OUTPUT/"run"
    need(sha == batch.plan["revision"] and not path.exists() and not path.is_symlink(),
         "wrong revision or previous attempt")
    check_files({**frozen(batch), "owner-approval.json": encoded(approval(batch.plan))})


def _fixture(model, rows):
    # Rounded mean input and output token counts for the matching EXP-127 cells.
    inp, out = dict(astra=(296, 17), opus=(470, 125), luna=(296, 325), haiku=(469, 336))[model]
    simulate = prior._sender(model, rows)

    def send(body):
        status, raw = simulate(body)
        obj = json.loads(raw)
        obj["usage"].update(input_tokens=inp, output_tokens=out)
        return status, json.dumps(obj)
    return send


def _collect(batch, folder, model, account, rehearsal, recovered):
    rows = batch.assigned[model]
    if model in schedule.MINIS:
        # The EXP-127 Mini transport takes a single set of rows and tokenized jobs.
        view = prior.Batch(rows, batch.tok, batch.jobs, None, batch.plan)
        prior._serial(view, folder, model, account, rehearsal, recovered if model == "trained" else None)
        return
    need(model in HOSTED, "unexpected provider")
    log = prev.pilot.journal(folder/model)
    seen = {}

    def record(kind, **data):
        log(kind, **data)
        if kind == "reply" and data["status"] == 200:
            prev.provider_reply(model, data["raw"], seen, rehearsal=rehearsal)

    budget.collect(model, STUDY, rows, record, account, ESTIMATE[model]*10**7,
                   send=_fixture(model, rows) if rehearsal else None)


def _stage(batch, folder, model, expected, rehearsal):
    rows = batch.assigned[model]
    events = read(folder/model/"events.jsonl")
    prev.answers(events, rows)
    if model in HOSTED:
        prev.paid_check(model, rows, events, expected, rehearsal=rehearsal, prefix=Account.prefix)
        need(events[0]["usd"] == ESTIMATE[model]/100, "estimate")
        for q, request in zip(rows, events[1:-1:3], strict=True):
            need(request["reserve"] == prior._reservation(model, q), "reservation mismatch")
        actual = [(z["model"], z["uid"], z["event"], z["amount"])
                  for z in read(folder/"spending.jsonl")]
        need(actual[:len(expected)] == expected, "ledger mismatch")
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
            need((folder/"recovery.json").read_bytes() == encoded([u, p]), "recovery mismatch")
        else:
            need(u is p is None, "stock cannot use a checkpoint")
    return repeat_report.report(model, rows, [a for a in events if a["event"] == "answer"])


def _identity(batch, folder, rehearsal):
    need(folder.resolve(strict=True) == folder and (folder == OUTPUT/"run") != rehearsal,
         "wrong destination")
    auth = {"simulation": True} if rehearsal else approval(batch.plan)
    if not rehearsal:
        check_files({**frozen(batch), "owner-approval.json": encoded(auth)})
    for name, value in (("plan.json", batch.plan), ("authorization.json", auth)):
        need((folder/name).read_bytes() == encoded(value), "attempt identity")


def _summary(batch, folder, rehearsal, partial=False):
    expected, scores = [], {}
    for m in ORDER:
        target = folder/m
        if partial and not (target/"complete.json").exists():
            break
        need({p.name for p in target.iterdir()} == {"events.jsonl", "complete.json"},
             "incomplete stage")
        scores[m] = _stage(batch, folder, m, expected, rehearsal)
        need((target/"complete.json").read_bytes() == encoded(round1.completion(target, scores[m])),
             "stage record changed")
    path = folder/"spending.jsonl"
    account = Account(path)
    if partial:
        if path.exists():
            need(all(z["model"] not in scores for z in read(path)[len(expected):]),
                 "extra charge for a completed stage")
        return dict(status="incomplete", verified_stages=scores, reserved_or_spent=account.summary(),
                    unfinished_or_unverified=[m for m in ORDER if m not in scores])
    account.verify((m, Account.prefix+q["id"]) for m in HOSTED for q in batch.assigned[m])
    need(len(read(path)) == len(expected), "extra charges")
    return dict(scores=scores, comparisons=repeat_report.contrasts(scores),
                spend=account.summary(), rehearsal=rehearsal)


def verify(batch, folder, *, rehearsal=False, partial=False):
    _identity(batch, folder, rehearsal)
    need(all(p.resolve(strict=True) == p for p in folder.rglob("*")), "linked evidence")
    if partial:
        need(not (folder/"summary.json").exists(), "expected incomplete attempt")
        return _summary(batch, folder, rehearsal, partial=True)
    files = {*ORDER, "plan.json", "authorization.json", "recovery.json", "spending.jsonl", "summary.json"}
    need({p.name for p in folder.iterdir()} == files, "partial or unexpected evidence")
    result = _summary(batch, folder, rehearsal)
    need((folder/"summary.json").read_bytes() == encoded(result), "summary mismatch")
    return result


def run_once(batch, folder, *, rehearsal=True, approved=None):
    need(folder.resolve() == folder and not folder.is_symlink(), "output redirected")
    if rehearsal:
        need(folder != OUTPUT/"run" and approved is None, "separate simulation")
        receipt = {"simulation": True}
    else:
        need(folder == OUTPUT/"run", "unexpected live output")
        authorize(batch, approved)
        prev.prerequisites()
        fresh = prepare(approved)
        need(encoded(fresh.plan) == encoded(batch.plan), "inputs changed")
        batch = fresh
        receipt = approval(batch.plan)
    folder.mkdir(exist_ok=False)
    write_once(folder/"plan.json", batch.plan)
    write_once(folder/"authorization.json", receipt)
    account = Account(folder/"spending.jsonl")
    expected = []
    try:
        _identity(batch, folder, rehearsal)
        recovered = (("tinker://mock-source/external_weights/mock",
                      "tinker://mock-loaded/sampler_weights/" + mini.NAME) if rehearsal else mini.setup())
        write_once(folder/"recovery.json", recovered)
        for m in ORDER:
            _identity(batch, folder, rehearsal)
            _collect(batch, folder, m, account, rehearsal, recovered)
            score = _stage(batch, folder, m, expected, rehearsal)
            if m in HOSTED:
                need(len(expected) == len(read(account.path)), "unexpected charge")
            write_once(folder/m/"complete.json", round1.completion(folder/m, score))
            print(m, score["attempts"], "verified", flush=True)
        summary = _summary(batch, folder, rehearsal)
        write_once(folder/"summary.json", summary)
        return verify(batch, folder, rehearsal=rehearsal)
    except BaseException as exc:
        write_once(folder/"stopped.json", dict(error=type(exc).__name__,
                   reserved_or_spent=account.summary()))
        raise
