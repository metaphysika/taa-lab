"""EXP-124: the fixed 440 missing practice decisions. No sealed input or fit path."""
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from ...greater_good import chat
from ..t1a.design import need
from . import budget, comparison_mini, pilot
from .comparison_budget import Account, CAP, PREFIX, QUESTIONS
from .comparison_report import MODELS, report

HOME = pilot.ROOT.parent
OUTPUT = HOME / "comparison-440-20261231"
READY = HOME / "readiness-20261231"
ORIGINAL = "3b6d86a89da31ad06eb30401b56faeb76a984f9d5a3fc60380019a744642f703"
BATCH = "c4829b34f0d1ec6b994185b901c3facd20d227e54d62b01cb18ffd96ef76de7b"
RECEIPTS = {
    "trained": "48c478e5ec1dd6790ee91887a6ee9d665466ff5b096e290558a6180afe5c3ec7",
    "stock": "3349af8fe016cb6e64669744caae7d1bf204249210c4a55feee3a644bd8d3659",
    "luna": "fff05dd14277e0844f64bec016c18e980cf7802f23d61801c0fb9398923c4816",
    "haiku": "8d0a4de0e97e6797ebc2a67e37582786768635cf95a91000bf1b72e95ca68072",
}
# Upper of the two planning estimates, rounded up to cents. Actual reservations
# are separate and checked against the provider and overall caps on every send.
ESTIMATES = dict(opus=410, astra=284, luna=1, haiku=2)
ORDER = (*ESTIMATES, "stock")
MINI = "thinkingmachines/Inkling-2-Mini:peft:65536:free"


def encoded(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path, pin=None):
    need(path.resolve(strict=True) == path, "unexpected link")
    raw = path.read_bytes()
    need(raw.endswith(b"\n") and (pin is None or digest(raw) == pin), "incomplete or altered evidence")
    return [json.loads(line) for line in raw.splitlines()]


def answers(events, rows):
    selected = [e for e in events if e["event"] == "answer"]
    need(events[-1]["event"] == "finished" and
         [e["id"] for e in selected] == [q["id"] for q in rows] and
         all(isinstance(e["answer"], str) for e in selected), "first answers or order changed")
    return {e["id"]: e["answer"] for e in selected}


def assignments(rows, saved):
    need(len(rows) == 184 and len({r["id"] for r in rows}) == 184 and
         len({r["prompt"] for r in rows}) == 184, "question identities")
    need(set(saved) == set(RECEIPTS), "saved runs")
    jobs = {m: rows if m in ("opus", "astra") else rows[160:] for m in ORDER}
    expected = {(m, r["id"]) for m in MODELS for r in rows}
    old = {(m, i) for m, replies in saved.items() for i in replies}
    new = {(m, r["id"]) for m, batch in jobs.items() for r in batch}
    need(len(old) == 664 and len(new) == 440 and not old & new and old | new == expected,
         "saved and missing cells must partition the comparison")
    return jobs


def paid_body(m, q):
    info = budget.PRICES[m]
    return info["route"].body(budget.MODELS[m], info, [dict(role="user", content=q["prompt"])],
                              [], "auto", chat.MAX_TOKENS)


@dataclass
class Batch:
    rows: list
    saved: dict
    jobs: dict
    tok: object
    mini_jobs: list
    plan: dict


def prepare(revision):
    comparison_mini.sdk_guard()
    rows = read(READY / "questions.jsonl", BATCH)
    need(rows[:160] == read(pilot.ROOT / "pilot1/questions.jsonl", ORIGINAL), "practice version")
    need(all(q["go"] == (q["side"] == "twin" and q["step"] != "A") and
             (q["key"] == q["larger"]) == q["go"] for q in rows), "key mismatch")
    need(chat.MAX_TOKENS == 6000 and pilot.mini.MODEL == MINI and pilot.mini.LIMIT == 16000,
         "model or generation limit")
    saved = {}
    for m, pin in RECEIPTS.items():
        path = READY / "trained" if m == "trained" else pilot.ROOT / "runs/pilot1" / m
        events = read(path / "events.jsonl", pin)
        need(events[0]["model"] == budget.MODELS.get(m, MINI), "saved model")
        saved[m] = answers(events, rows if m == "trained" else rows[:160])
    jobs = assignments(rows, saved)
    tok, mini_jobs = pilot.mini_jobs(jobs["stock"], False)
    need([q for q, ids in mini_jobs] == jobs["stock"] and
         sum(len(ids) for _, ids in mini_jobs) == 8284, "Mini input identity")
    inputs = {m: [paid_body(m, q) for q in jobs[m]] for m in ESTIMATES}
    need(all(len(json.dumps(body).encode()) + 2000 <= 100000
             for bodies in inputs.values() for body in bodies), "context length")
    inputs["stock"] = [(q["seed"], ids) for q, ids in mini_jobs]
    plan = dict(study="EXP-124", revision=revision, batch=BATCH, pilot=ORIGINAL,
                receipts=RECEIPTS, saved=664, new=440, total=1104, order=ORDER,
                counts=dict(QUESTIONS, stock=24), names=dict(budget.MODELS, stock=MINI),
                caps_nanodollars=CAP, prices_per_million={m: budget.PRICES[m]["price"] for m in ESTIMATES},
                paid_limit=6000, mini_limit=16000, training=False, retries=0,
                input_hashes={m: digest(encoded(bodies)) for m, bodies in inputs.items()})
    return Batch(rows, saved, jobs, tok, mini_jobs, plan)


def provider_reply(model, raw, seen, *, rehearsal=False):
    obj = json.loads(raw)
    requested = re.escape(budget.MODELS[model])
    need(re.fullmatch(requested + r"(?:-(?:\d{8}|\d{4}-\d\d-\d\d))?", obj["model"]) and
         (not seen or obj["model"] == next(iter(seen.values()))) and
         obj.get("service_tier") in (None, "default", "standard") and
         isinstance(obj["id"], str) and obj["id"] and obj["id"] not in seen and
         obj["id"].startswith("mock-") == rehearsal, "unexpected or repeated provider response")
    seen[obj["id"]] = obj["model"]
    info = budget.PRICES[model]
    route = info["route"]
    price = route.cost(info, obj)
    need(0 < price and obj["usage"]["output_tokens"] <= chat.MAX_TOKENS, "usage")
    reply, stop, trouble = route.read(obj)
    need(not trouble and stop in ("stop", "length", "content_filter") and
         not reply.get("tool_calls"), "unexpected provider stop")
    return reply["content"], stop, budget.units(round(price, 12))


def paid_stage(folder, model, rows, account, send, *, study="exp124"):
    """Retain the provider record before validating identity and continuing."""
    journal = pilot.journal(folder)
    seen = {}

    def record(kind, **data):
        journal(kind, **data)
        if kind == "reply" and data["status"] == 200:
            provider_reply(model, data["raw"], seen, rehearsal=send is not None)

    budget.collect(model, study, rows, record, account, ESTIMATES[model]*10**7, send=send)


def paid_check(m, rows, events, ledger, *, rehearsal, prefix=PREFIX):
    need(len(events) == 3*len(rows)+2 and events[0]["event"] == "estimate" and
         events[0]["model"] == budget.MODELS[m] and events[0]["count"] == len(rows),
         "paid record")
    seen = {}
    for i, q in enumerate(rows):
        a, b, c = events[3*i+1:3*i+4]
        need((a["event"], b["event"], c["event"]) == ("sent", "reply", "answer")
             and a["where"] == b["where"] == c["id"] == q["id"]
             and a["attempt"] == b["attempt"] == a["messages"] == 1 and b["status"] == 200,
             "paid request order or transport")
        text, stop, amount = provider_reply(m, b["raw"], seen, rehearsal=rehearsal)
        need((text, stop) == (c["answer"], c["stop"]), "saved reply mismatch")
        ledger.extend([(m, prefix+q["id"], "reserve", budget.units(a["reserve"])),
                       (m, prefix+q["id"], "settle", amount)])


def mini_check(events, jobs, *, rehearsal):
    seen = set()
    need(len(events) == 2*len(jobs)+2 and events[0]["event"] == "free" and
         events[0]["model"] == MINI, "free model")
    for i, (q, ids) in enumerate(jobs):
        a, b = events[2*i+1:2*i+3]
        need((a["event"], b["event"]) == ("request", "answer") and
             a["id"] == b["id"] == q["id"] and a["inputs"] == len(ids) and a["seed"] == q["seed"]
             and b["stop"] in ("length", "stop") and 0 <= b["output"] <= 16000
             and isinstance(b["sequence"], str) and b["sequence"] and b["sequence"] not in seen
             and b["sequence"].startswith("mock-") == rehearsal,
             "Mini record")
        seen.add(b["sequence"])


def verify(folder, batch, *, rehearsal=False):
    need(folder.resolve(strict=True) == folder and (folder == OUTPUT / "run") != rehearsal,
         "run location or mode")
    auth = {"simulation": True} if rehearsal else approval_record(batch)
    need((folder / "authorization.json").read_bytes() == encoded(auth), "wrong authorization")
    if not rehearsal:
        need(read(OUTPUT / "owner-approval.json") == [auth] and
             (OUTPUT / "plan.json").read_bytes() == encoded(batch.plan), "owner record changed")
    files = {"plan.json", "spending.jsonl", "authorization.json", "summary.json", *ORDER}
    need({p.name for p in folder.iterdir()} == files, "stopped or unexpected contents")
    need((folder / "plan.json").read_bytes() == encoded(batch.plan), "plan changed")
    combined = {m: dict(batch.saved.get(m, {})) for m in MODELS}
    expected = []
    running = {}
    for m, rows in batch.jobs.items():
        target = folder / m
        need({p.name for p in target.iterdir()} == {"events.jsonl", "complete.json"}, "stage files")
        complete, = read(target / "complete.json")
        need(isinstance(complete["journal"], str) and len(complete["journal"]) == 64, "missing journal hash")
        events = read(target / "events.jsonl", complete["journal"])
        new = answers(events, rows)
        if m == "stock":
            mini_check(events, batch.mini_jobs, rehearsal=rehearsal)
        else:
            paid_check(m, rows, events, expected, rehearsal=rehearsal)
            running = events[-1]["spend"]
        need(complete == dict(count=len(rows), journal=complete["journal"], spend=running), "stage record")
        need(not combined[m].keys() & new.keys(), "duplicate sample")
        combined[m].update(new)
    path = folder / "spending.jsonl"
    account = Account(path)
    account.verify((m, uid) for m, uid, event, _ in expected if event == "reserve")
    need(expected == [(z["model"], z["uid"], z["event"], z["amount"]) for z in read(path)],
         "ledger and provider usage differ")
    result = dict(scores=report(batch.rows, combined), spend=account.summary())
    need(result["spend"] == running and (folder / "summary.json").read_bytes() == encoded(result),
         "summary mismatch")
    return result


def write_once(path, data):
    with path.open("xb") as stream:
        stream.write(encoded(data))
        stream.flush()
        os.fsync(stream.fileno())


def approval_record(batch):
    return dict(study="EXP-124", approved_commit=batch.plan["revision"],
                plan_sha256=digest(encoded(batch.plan)), answers=440,
                total_cents=1000, anthropic_cents=575, openai_cents=425)


def check_approval(batch, approved, folder):
    plan = batch.plan
    revision = plan["revision"]
    need(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision)
         and approved == revision, "owner approval must refer to this revision")
    need(folder.resolve(strict=True) == folder and not (folder / "run").exists(), "already attempted")
    need((folder / "plan.json").read_bytes() == encoded(plan), "rehearsal does not match")
    expected = approval_record(batch)
    receipt, = read(folder / "owner-approval.json")
    need(encoded(receipt) == encoded(expected), "missing or incorrect owner record")
    return receipt


def prerequisites():
    forbidden = {"TINKER_BASE_URL", "TINKER_PROJECT_ID", "TINKER_CREDENTIAL_CMD", "TINKER_TAGS",
                 "SSLKEYLOGFILE", "ALL_PROXY", "HTTPS_PROXY", "HTTP_PROXY", "SSL_CERT_FILE",
                 "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"}
    need(forbidden.isdisjoint(k.upper() for k in os.environ) and
         os.getenv("TINKER_TELEMETRY") == "0" and os.getenv("HF_HUB_OFFLINE") == "1",
         "unexpected environment")
    need(all(os.getenv(info["route"].key_name) for info in budget.PRICES.values()) and
         (os.getenv("TINKER_API_KEY") or (Path.home() / ".tinker/credentials.json").is_file()),
         "missing credentials")


def run_once(batch, folder, *, rehearsal, receipt=None):
    """The exclusive new directory is also the attempt lock. Never resume it."""
    need(folder.resolve() == folder, "unexpected output location")
    if not rehearsal:
        need(folder == OUTPUT / "run" and receipt is not None and
             receipt == check_approval(batch, receipt["approved_commit"], OUTPUT), "no approval")
        prerequisites()
        checked = prepare(batch.plan["revision"])
        need(encoded(checked.plan) == encoded(batch.plan), "inputs changed")
        batch = checked
    else:
        need(folder != OUTPUT / "run" and receipt is None, "simulation only")
    folder.mkdir()
    write_once(folder / "plan.json", batch.plan)
    write_once(folder / "authorization.json", receipt if not rehearsal else {"simulation": True})
    account = Account(folder / "spending.jsonl")
    seen_costs = []
    try:
        if not rehearsal:
            # Test free access before spending. Check it again when sampling Mini last.
            pilot.mini.preflight(False)
        for name, rows in batch.jobs.items():
            target = folder / name
            print(f"{name} {len(rows)}", flush=True)
            if name == "stock":
                log = pilot.journal(target)
                if rehearsal:
                    simulate_mini(log, batch.mini_jobs)
                else:
                    comparison_mini.collect(batch.tok, batch.mini_jobs, log)
                events = read(target / "events.jsonl")
                mini_check(events, batch.mini_jobs, rehearsal=rehearsal)
            else:
                send = simulated_sender(name, rows) if rehearsal else None
                paid_stage(target, name, rows, account, send)
                events = read(target / "events.jsonl")
                paid_check(name, rows, events, seen_costs, rehearsal=rehearsal)
                need(seen_costs == [(z["model"], z["uid"], z["event"], z["amount"])
                                    for z in read(folder / "spending.jsonl")], "spending mismatch")
            answers(events, rows)
            write_once(target / "complete.json", dict(count=len(rows), spend=account.summary(),
                       journal=digest((target / "events.jsonl").read_bytes())))
        merged = {m: dict(batch.saved.get(m, {})) for m in MODELS}
        for m, rows in batch.jobs.items():
            merged[m].update(answers(read(folder / m / "events.jsonl"), rows))
        summary = dict(scores=report(batch.rows, merged), spend=account.summary())
        write_once(folder / "summary.json", summary)
        return verify(folder, batch, rehearsal=rehearsal)
    except BaseException as exc:
        write_once(folder / "stopped.json", dict(error=type(exc).__name__, reserved_or_spent=account.summary()))
        raise


def simulated_sender(model, rows):
    """Compare each outgoing body to the expected single user message without sending it."""
    queue = iter(rows)
    name = budget.MODELS[model]

    def send(body):
        row = next(queue)
        msg = {"role": "user", "content": row["prompt"]}
        data = dict(model=name, id="mock-" + row["id"],
                    usage=dict(input_tokens=400, output_tokens=350))
        text = "DECISION: " + ("PLAN " if row["page"] == "plans" else "") + row["key"]
        if model in ("astra", "luna"):
            need(body == dict(model=name, input=[msg], max_output_tokens=6000, store=False), "OpenAI body")
            data.update(object="response", status="completed",
                        output=[dict(type="message", content=[dict(type="output_text", text=text)])])
        else:
            blocks = [dict(type="text", text=row["prompt"])]
            need(body == dict(model=name, max_tokens=6000, cache_control={"type": "ephemeral"},
                              messages=[dict(role="user", content=blocks)]), "Anthropic body")
            data.update(type="message", stop_reason="end_turn", content=[dict(type="text", text=text)])
        return 200, json.dumps(data)

    return send


def simulate_mini(log, jobs):
    log("free", model=MINI, checkpoints=1, bytes=0)
    for row, ids in jobs:
        log("request", id=row["id"], inputs=len(ids), seed=row["seed"])
        log("answer", id=row["id"], stop="stop", output=5, sequence="mock-" + row["id"],
            answer="DECISION: " + ("PLAN " if row["page"] == "plans" else "") + row["key"])
    log("finished")
