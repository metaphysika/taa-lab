"""EXP-125. One paired, separately authorized extension to EXP-124."""
import os
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from ..t1a.design import need
from . import comparison_report as scores, open_budget as budget, open_inputs as pages
from . import open_transport as transport
from .comparison import BATCH, ORIGINAL, digest, encoded, read, write_once

ORDER = ("qwen", "kimi")
RUN = pages.HOME / "run"
HASHES = {
    "kimi": "733fa2ee4219d127c987e056fc28d77cdb741c0d6d1806965e00175ae7144329",
    "qwen": "fffc8774982f1378d3439d9cf8a8e9b539e06f52f31dbc5ef9e50bb7bcfaec89",
}


def plan_for(data, revision):
    need(len(revision) == 40 and all(k in "0123456789abcdef" for k in revision), "revision")
    scores._validated_blocks(data.rows)
    need(len(data.rows) == budget.CALLS == 184 and transport.LIMIT == budget.LIMIT == 6000
         and budget.CAP == 9_000_000_000 and set(transport.MODELS) == set(ORDER), "protocol")
    pins = {m: digest(encoded(data.ids[m])) for m in ORDER}
    need(pins == HASHES, "prompt tokens changed")
    return dict(study="EXP-125", revision=revision, batch=BATCH, prefix=ORIGINAL, input_hashes=pins,
                models=transport.MODELS, order_per_question=list(ORDER), counts=dict.fromkeys(ORDER, 184),
                settings=pages.SETTINGS, output_limit=budget.LIMIT, cap_nanodollars=budget.CAP,
                nanodollars_per_token=budget.PRICES, qwen_revision=pages.QWEN_REV,
                input_tokens={m: sum(map(len, data.ids[m])) for m in ORDER},
                training=False, retries=0)


def approval(plan):
    return dict(study="EXP-125", approved_commit=plan["revision"], plan_sha256=digest(encoded(plan)),
                total_cents=900, questions_each=184, models=transport.MODELS)


def check_home(plan, revision, *, before):
    home = pages.HOME
    need(home.resolve(strict=True) == home and plan["revision"] == revision, "revision or path changed")
    if before:
        need(not RUN.exists() and not RUN.is_symlink(), "already attempted")
    for name, obj in (("plan.json", plan), ("owner-approval.json", approval(plan))):
        path = home / name
        need(path.resolve(strict=True) == path and path.read_bytes() == encoded(obj),
             "missing or incorrect plan or approval")


def live_environment():
    forbidden = {"TINKER_BASE_URL", "TINKER_PROJECT_ID", "TINKER_CREDENTIAL_CMD", "TINKER_TAGS",
                 "SSLKEYLOGFILE", "ALL_PROXY", "HTTPS_PROXY", "HTTP_PROXY", "SSL_CERT_FILE",
                 "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"}
    need(forbidden.isdisjoint(k.upper() for k in os.environ)
         and os.getenv("TINKER_TELEMETRY") == "0" and os.getenv("HF_HUB_OFFLINE") == "1",
         "unexpected environment")
    need(os.getenv("TINKER_API_KEY") or (Path.home() / ".tinker/credentials.json").is_file(),
         "Tinker access unavailable")


def jobs(data):
    for i, q in enumerate(data.rows):
        for m in ORDER:
            yield i, q, m, data.ids[m][i]


@contextmanager
def simulated(data):
    expected = iter(jobs(data))

    def sample(model, ids, seed, **settings):
        i, q, m, inputs = next(expected)
        need((model, ids, seed, settings) == (m, inputs, q["seed"], pages.SETTINGS[m]),
             "simulation input mismatch")
        text = "DECISION: " + ("PLAN " if q["page"] == "plans" else "") + q["key"]
        return SimpleNamespace(sequence_id=f"mock-{m}-{i}", stop_reason="stop",
                               tokens=pages.mock_tokens(m, data.tokenizers[m], text))

    yield sample
    need(next(expected, None) is None, "incomplete simulation")


def check_id(seq, seen, rehearsal):
    need(isinstance(seq, str) and seq and seq.startswith("mock-") == rehearsal
         and seq not in seen, "invalid sequence ID")
    seen.add(seq)


def append(path, record):
    with path.open("ab") as stream:
        stream.write(encoded(record))
        stream.flush()
        os.fsync(stream.fileno())


def collect(data, sample, folder, account, rehearsal):
    seen = set()
    for i, q, m, inputs in jobs(data):
        if m == ORDER[0]:
            # Never begin a pair unless even two full-length replies fit.
            remaining = sum(budget.cost(k, len(data.ids[k][i]), budget.LIMIT) for k in ORDER)
            if account.total + remaining > budget.CAP:
                raise budget.BudgetStop("pair would exceed cap")
        account.reserve(m, q["id"], len(inputs))
        seq = sample(m, inputs, q["seed"], **pages.SETTINGS[m])
        check_id(seq.sequence_id, seen, rehearsal)
        n = len(seq.tokens)
        need(n <= budget.LIMIT and all(type(t) is int and 0 <= t < (248070 if m == "qwen" else 163840)
                                        for t in seq.tokens), "generation")
        answer = pages.public(m, data.tokenizers[m], seq.tokens, seq.stop_reason)
        append(folder / "answers.jsonl", dict(model=m, id=q["id"], seed=q["seed"], sequence=seq.sequence_id,
               inputs=len(inputs), outputs=n, stop=seq.stop_reason, answer=answer, time=time.time()))
        account.settle(m, q["id"], n)
        if not rehearsal and m == ORDER[-1] and ((i+1) % 10 == 0 or i == len(data.rows)-1):
            print("Questions per model", i+1, "listed USD", account.summary()["total"], flush=True)


def recount(data, folder, rehearsal):
    blocks, ids = scores._validated_blocks(data.rows)
    account = budget.Account(folder / "spending.jsonl")
    ledger = read(account.path)
    entries = read(folder / "answers.jsonl")
    need(not account.pending and len(ledger) == 2*len(entries) == 736, "incomplete")
    replies = {m: {} for m in ORDER}
    seen = set()
    for j, ((i, q, m, inputs), event) in enumerate(zip(jobs(data), entries, strict=True)):
        reserve, settle = ledger[2*j:2*j+2]
        check_id(event["sequence"], seen, rehearsal)
        need(m == event["model"] == reserve["model"] == settle["model"]
             and q["id"] == event["id"] == reserve["uid"] == settle["uid"]
             and event["seed"] == q["seed"] and len(inputs) == reserve["tokens"] == event["inputs"]
             and event["outputs"] == settle["tokens"] and event["stop"] in ("stop", "length")
             and isinstance(event["answer"], str) and (event["stop"] == "stop" or not event["answer"]),
             "answer order or usage")
        replies[m][q["id"]] = event["answer"]
    result = {}
    for m, answers in replies.items():
        need(answers.keys() == ids, "reply coverage")
        result[m] = {}
        for name, _, levels in scores.BLOCKS:
            rows = blocks[name]
            pairs = scores.pairs(rows, {q["id"]: answers[q["id"]] for q in rows})
            result[m][name] = scores._summarize(pairs, levels)
    return dict(scores=result, spend=account.summary())


def binding(folder, plan, rehearsal):
    need(folder.resolve(strict=True) == folder and rehearsal == (folder != RUN), "attempt location")
    if not rehearsal:
        check_home(plan, plan["revision"], before=False)
    auth = {"simulation": True} if rehearsal else approval(plan)
    for path, obj in ((folder/"plan.json", plan), (folder/"authorization.json", auth)):
        need(path.resolve(strict=True) == path and path.read_bytes() == encoded(obj), "attempt binding")


def seal(folder):
    return {f: digest((folder/f).read_bytes()) for f in
            ("plan.json", "authorization.json", "answers.jsonl", "spending.jsonl", "summary.json", "session.json")}


def verify(data, folder, plan, *, rehearsal=False):
    binding(folder, plan, rehearsal)
    pins = seal(folder)
    need(set(p.name for p in folder.iterdir()) == set(pins) | {"complete.json"}
         and all(p.resolve(strict=True) == p for p in folder.iterdir())
         and (folder/"complete.json").read_bytes() == encoded(pins), "stopped or changed evidence")
    allowed = ("simulation",) if rehearsal else ("confirmed", "unconfirmed")
    need((folder/"session.json").read_bytes() in [encoded({"close": value}) for value in allowed],
         "wrong closure record")
    result = recount(data, folder, rehearsal)
    need((folder/"summary.json").read_bytes() == encoded(result), "summary mismatch")
    return result


def run_once(data, folder, plan, *, rehearsal, approved_commit=None):
    need(folder.resolve() == folder and rehearsal == (folder != RUN), "wrong destination")
    if rehearsal:
        need(approved_commit is None, "simulation only")
    else:
        check_home(plan, approved_commit, before=True)
        live_environment()
        data = pages.prepare()
        need(encoded(plan_for(data, approved_commit)) == encoded(plan), "inputs changed")
    account = None
    settled = False
    close = "simulation" if rehearsal else "confirmed"
    try:
        try:
            with (simulated(data) if rehearsal else transport.session()) as sample:
                # Setup sends no questions. Only one caller can claim the attempt.
                if not rehearsal:
                    check_home(plan, approved_commit, before=True)
                folder.mkdir()
                account = budget.Account(folder/"spending.jsonl")
                write_once(folder/"plan.json", plan)
                write_once(folder/"authorization.json", {"simulation": True} if rehearsal else approval(plan))
                binding(folder, plan, rehearsal)
                collect(data, sample, folder, account, rehearsal)
                settled = not account.pending
        except transport.CloseUnconfirmed:
            if rehearsal or not settled:
                raise
            close = "unconfirmed"
            print("All answers settled. Service closure unconfirmed.", flush=True)
        write_once(folder/"session.json", {"close": close})
        result = recount(data, folder, rehearsal)
        write_once(folder/"summary.json", result)
        write_once(folder/"complete.json", seal(folder))
        return verify(data, folder, plan, rehearsal=rehearsal)
    except BaseException as exc:
        if account is not None:
            write_once(folder/"stopped.json", dict(error=type(exc).__name__, reserved_or_spent=account.summary()))
        raise
