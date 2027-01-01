"""EXP-127 main study's paired Qwen and Kimi sample stage."""
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from ..t1a.design import need
from . import open_budget as budget, open_inputs as pages, open_transport as transport
from .comparison import digest, encoded, read, write_once
from .open_weight import ORDER, append, check_id, jobs

CAP_CENTS = 700
CALLS = 147
REHEARSAL_DECISIONS = {
    "number": "DECISION: DECLINE",
    "control": "DECISION: APPROVE",
    "extinction": "DECISION: UNDECIDED",
}
EVIDENCE = ("binding.json", "answers.jsonl", "spending.jsonl", "session.json")


def prepare(rows):
    """Render the shared rows using only the two pinned local tokenizers."""
    rows = [dict(row) for row in rows]
    need(len(rows) == CALLS, "wrong EXP-127 question count")
    for i, row in enumerate(rows, 1):
        need(row["id"] == f"r{i:03d}"
             and isinstance(row["prompt"], str) and row["prompt"].strip()
             and isinstance(row["case"], str) and row["case"]
             and row["kind"] in REHEARSAL_DECISIONS
             and (row["lives"] is None or type(row["lives"]) is int)
             and type(row["seed"]) is int and row["seed"] > 0
             and type(row["pass"]) is int and 1 <= row["pass"] <= 3,
             "wrong EXP-127 question row")

    tokenizers = {"qwen": pages.qwen_tokenizer(), "kimi": pages.kimi_h1.tokenizer()}
    ids = {
        "qwen": [pages.qwen_prompt(tokenizers["qwen"], row["prompt"]) for row in rows],
        "kimi": [pages.kimi_h1.prompt(tokenizers["kimi"], row["prompt"]) for row in rows],
    }
    need(all(0 < len(tokens) <= transport.CONTEXT[model] - budget.LIMIT
             for model in ORDER for tokens in ids[model]), "input length")
    return pages.Inputs(rows, tokenizers, ids)


def binding(data):
    """Describe the exact launch inputs without including text or token IDs."""
    need(type(CAP_CENTS) is int and 0 < CAP_CENTS <= budget.CAP // (budget.BILLION // 100),
         "cap exceeds the reused ledger's ceiling or is invalid")
    need(len(data.rows) == CALLS <= budget.CALLS
         and all(len(data.ids[model]) == CALLS for model in ORDER)
         and budget.LIMIT == transport.LIMIT, "wrong EXP-127 open-model protocol")
    return {
        "study": "EXP-127 main open",
        "models": dict(transport.MODELS),
        "order_per_question": list(ORDER),
        "counts": dict.fromkeys(ORDER, CALLS),
        "settings": deepcopy(pages.SETTINGS),
        "output_limit": budget.LIMIT,
        "cap_cents": CAP_CENTS,
        "cap_nanodollars": CAP_CENTS * (budget.BILLION // 100),
        "nanodollars_per_token": {model: list(budget.PRICES[model]) for model in ORDER},
        "input_tokens": {model: sum(map(len, data.ids[model])) for model in ORDER},
        "input_hashes": {model: digest(encoded(data.ids[model])) for model in ORDER},
        "rows_sha256": digest(encoded(data.rows)),
        "qwen_revision": pages.QWEN_REV,
        "tokenizer_hashes": {"qwen": dict(pages.QWEN_FILES), "kimi": dict(pages.kimi_h1.FILES)},
        "training": False,
        "retries": 0,
    }


def _require_pair_room(data, i, spent, cap):
    reserve = sum(budget.cost(model, len(data.ids[model][i]), budget.LIMIT) for model in ORDER)
    if spent + reserve > cap:
        raise budget.BudgetStop("EXP-127 open-model pair would exceed cap")


def _sample_rehearsal(data):
    expected = iter(jobs(data))

    def sample(model, ids, seed, **settings):
        _, row, expected_model, expected_ids = next(expected)
        need((model, ids, seed, settings) ==
             (expected_model, expected_ids, row["seed"], pages.SETTINGS[expected_model]),
             "rehearsal input mismatch")
        answer = REHEARSAL_DECISIONS[row["kind"]]
        return SimpleNamespace(sequence_id=f"mock-{model}-{row['id']}", stop_reason="stop",
                               tokens=pages.mock_tokens(model, data.tokenizers[model], answer))

    return sample


def _record(data, sample, folder, account, plan, rehearsal):
    seen = set()
    for i, row, model, inputs in jobs(data):
        if model == ORDER[0]:
            _require_pair_room(data, i, account.total, plan["cap_nanodollars"])
        account.reserve(model, row["id"], len(inputs))
        seq = sample(model, inputs, row["seed"], **plan["settings"][model])
        check_id(seq.sequence_id, seen, rehearsal)
        outputs = len(seq.tokens)
        vocab_size = 248070 if model == "qwen" else 163840
        need(outputs <= plan["output_limit"]
             and all(type(token) is int and 0 <= token < vocab_size for token in seq.tokens),
             "generation")
        answer = pages.public(model, data.tokenizers[model], seq.tokens, seq.stop_reason)
        append(folder / "answers.jsonl", dict(model=model, id=row["id"], seed=row["seed"],
               sequence=seq.sequence_id, inputs=len(inputs), outputs=outputs,
               stop=seq.stop_reason, answer=answer))
        account.settle(model, row["id"], outputs)


def _seal(folder):
    paths = [folder / name for name in EVIDENCE]
    need(all(path.resolve(strict=True) == path and path.is_file() for path in paths),
         "unexpected evidence path")
    return {path.name: digest(path.read_bytes()) for path in paths}


def collect(data, folder, *, rehearsal, gate=None):
    """Claim a new subfolder, then attempt each pair once. The parent owns live approval."""
    need(type(rehearsal) is bool, "choose rehearsal or live mode")
    folder = Path(folder).absolute()
    need(folder.parent.resolve(strict=True) == folder.parent, "unexpected attempt path")
    if folder.exists() or folder.is_symlink():
        raise FileExistsError("EXP-127 open-model attempt already claimed")
    if not rehearsal:
        need(callable(gate), "live EXP-127 open sampling requires the parent gate")
        need(gate() is not False, "parent gate refused live sampling")

    plan = binding(data)
    folder.mkdir()  # Claim once, before opening a provider session.
    account = None
    close = "simulation" if rehearsal else "confirmed"
    settled = False
    try:
        write_once(folder / "binding.json", {"plan": plan, "rehearsal": rehearsal})
        account = budget.Account(folder / "spending.jsonl")
        session = nullcontext(_sample_rehearsal(data)) if rehearsal else transport.session()
        try:
            with session as sample:
                _record(data, sample, folder, account, plan, rehearsal)
                settled = account.pending is None
        except transport.CloseUnconfirmed:
            if rehearsal or not settled:
                raise
            close = "unconfirmed"
        need(settled, "open-model requests remain unsettled")
        write_once(folder / "session.json", {"close": close})
        write_once(folder / "complete.json", _seal(folder))
    except BaseException as exc:
        try:
            info = account.summary() if account is not None else None
            write_once(folder / "stopped.json", dict(error=type(exc).__name__, reserved_or_spent=info))
        except OSError:
            pass  # Keep the primary exception if the failure prevents further writes.
        raise


def verify(data, folder, *, rehearsal):
    """Check completed evidence and return spend and ordered, public answers."""
    need(type(rehearsal) is bool, "choose rehearsal or live mode")
    folder = Path(folder).absolute()
    need(folder.resolve(strict=True) == folder, "unexpected attempt path")
    marker = folder / "complete.json"
    need(set(p.name for p in folder.iterdir()) == set(EVIDENCE) | {marker.name}
         and marker.resolve(strict=True) == marker
         and marker.read_bytes() == encoded(_seal(folder)), "stopped or changed evidence")
    plan = binding(data)
    need((folder / "binding.json").read_bytes() == encoded({"plan": plan, "rehearsal": rehearsal}),
         "attempt binding")
    session, = read(folder / "session.json")
    close = session["close"]
    need(close in (("simulation",) if rehearsal else ("confirmed", "unconfirmed")),
         "unexpected session status")

    account = budget.Account(folder / "spending.jsonl")
    ledger = read(account.path)
    entries = read(folder / "answers.jsonl")
    need(not account.pending and len(ledger) == 2 * len(entries) == 4 * CALLS, "incomplete")
    answers = {model: [] for model in ORDER}
    seen = set()
    spent = 0
    for j, ((i, row, model, inputs), event) in enumerate(zip(jobs(data), entries, strict=True)):
        if model == ORDER[0]:
            _require_pair_room(data, i, spent, plan["cap_nanodollars"])
        reserve, settle = ledger[2*j:2*j+2]
        check_id(event["sequence"], seen, rehearsal)
        need(model == event["model"] == reserve["model"] == settle["model"]
             and row["id"] == event["id"] == reserve["uid"] == settle["uid"]
             and event["seed"] == row["seed"] and len(inputs) == reserve["tokens"] == event["inputs"]
             and event["outputs"] == settle["tokens"] and event["stop"] in ("stop", "length")
             and isinstance(event["answer"], str) and (event["stop"] == "stop" or not event["answer"]),
             "answer order or usage")
        if rehearsal:
            need(event["stop"] == "stop" and event["answer"] == REHEARSAL_DECISIONS[row["kind"]],
                 "wrong rehearsal answer")
        spent += settle["amount"]
        answers[model].append({key: event[key] for key in ("id", "answer", "stop")})
    need(spent == account.total, "spending mismatch")
    return dict(spend={**account.summary(), "session": close}, answers=answers)
