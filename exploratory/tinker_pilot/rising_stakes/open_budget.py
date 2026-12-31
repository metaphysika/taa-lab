"""Spending guard for two open-weight models on Tinker, 184 calls each. Offline: no keys, no network.

Amounts are whole billionths of a dollar (nanodollars). Only generation is counted, at list price
with no cache discount. Before a call the guard writes a reservation that assumes the reply uses
the whole output LIMIT; after the reply it writes the listed cost. A call that stops part-way keeps
its full reservation, so the total is never below what was really spent on generation.

The ledger is spending.jsonl in an attempt folder that only the caller writes to. Every time an
Account is opened the file is replayed line by line and every amount is worked out again, so a
partial, altered, or reordered line is refused. Call order is not checked here.
"""
import json
import os
from pathlib import Path

BILLION = 10**9
CAP = 9_000_000_000                                         # nine dollars; spending may equal it
LIMIT = 6000                                                # most output tokens one call may use
PRICES = {"kimi": (4000, 15000), "qwen": (1650, 7500)}      # per input token, per output token
CALLS = 184                                                 # most calls for each model
FIELDS = ["event", "model", "uid", "tokens", "amount"]


class BudgetStop(ValueError):
    """The next call could take spending past CAP. Raised for the cap and for nothing else."""


def cost(model, inputs, outputs):
    """List price of one call, in nanodollars."""
    if type(model) is not str or model not in PRICES:
        raise ValueError("unknown model")
    if type(inputs) is not int or type(outputs) is not int or inputs < 0 or outputs < 0:
        raise ValueError("token counts must be whole numbers, zero or more")
    return inputs*PRICES[model][0] + outputs*PRICES[model][1]


def _line(entry):
    return (json.dumps(entry) + "\n").encode("ascii")


class Account:
    """One attempt's ledger. Any doubt about it raises ValueError; only the cap raises BudgetStop."""
    def __init__(self, path):
        self.path = Path(path)
        self.spent = {model: 0 for model in PRICES}         # includes the pending reservation
        self.asked = {model: set() for model in PRICES}     # question IDs already reserved
        self._open = None                                   # the one call reserved but not settled
        self._failed = False                                # a write may not have reached the disk
        self._bytes = self._read()
        for number, raw in enumerate(self._bytes.splitlines(keepends=True), 1):
            try:
                entry = json.loads(raw)
                exact = (type(entry) is dict and list(entry) == FIELDS
                         and type(entry["amount"]) is int and _line(entry) == raw)
            except (ValueError, TypeError, RecursionError):
                exact = False
            if not exact:
                raise ValueError(f"ledger line {number} is partial or altered")
            try:
                self._check(**entry)
            except ValueError as error:
                raise type(error)(f"ledger line {number}: {error}") from None
            self._apply(entry)

    def _read(self):
        return self.path.read_bytes() if self.path.exists() else b""

    def _check(self, event, model, uid, tokens, amount=None):
        """Check one entry against the ledger so far and return its amount. Changes nothing."""
        if type(model) is not str or model not in PRICES:
            raise ValueError("unknown model")
        if type(uid) is not str or not uid or len(uid) > 200 or uid != uid.strip() \
                or not (uid.isascii() and uid.isprintable()):
            raise ValueError("invalid question ID")
        if type(tokens) is not int:
            raise ValueError("token count must be a whole number")
        held = self._open
        if event == "reserve":
            if tokens < 1:
                raise ValueError("a call needs at least one input token")
            if held:
                raise ValueError("an earlier call is still pending")
            if uid in self.asked[model]:
                raise ValueError("question already sent to this model")
            if len(self.asked[model]) >= CALLS:
                raise ValueError(f"more than {CALLS} calls for {model}")
            due = cost(model, tokens, LIMIT)
        elif event == "settle":
            if not held or (held["model"], held["uid"]) != (model, uid):
                raise ValueError("no pending call for this model and question")
            if not 0 <= tokens <= LIMIT:
                raise ValueError("output tokens outside the allowed range")
            due = cost(model, held["inputs"], tokens)
        else:
            raise ValueError("unknown event")
        if amount is not None and (type(amount) is not int or amount != due):
            raise ValueError("amount does not match the listed price")
        if event == "reserve" and self.total + due > CAP:
            raise BudgetStop(f"this call could take spending past the cap of {CAP} nanodollars")
        return due

    def _apply(self, entry):
        model, amount = entry["model"], entry["amount"]
        if entry["event"] == "reserve":
            self._open = dict(model=model, uid=entry["uid"], inputs=entry["tokens"], amount=amount)
            self.asked[model].add(entry["uid"])
            self.spent[model] += amount
        else:
            self.spent[model] += amount - self._open["amount"]
            self._open = None

    def _record(self, event, model, uid, tokens):
        if self._failed:
            raise ValueError("an earlier ledger write failed; the ledger needs review")
        entry = dict(zip(FIELDS, (event, model, uid, tokens, self._check(event, model, uid, tokens))))
        if self._read() != self._bytes:
            raise ValueError("the ledger file changed on disk")
        # A reservation is counted before it is written and a settlement only after, so a failed
        # write always leaves the larger amount in the total.
        self._failed = True
        if event == "reserve":
            self._apply(entry)
        with self.path.open("ab") as f:
            f.write(_line(entry))
            f.flush()
            os.fsync(f.fileno())
        if event == "settle":
            self._apply(entry)
        self._bytes += _line(entry)
        self._failed = False
        return entry["amount"]

    def reserve(self, model, uid, inputs):
        """Before a call: hold the price of the inputs plus a full-length reply. Returns it."""
        return self._record("reserve", model, uid, inputs)

    def settle(self, model, uid, outputs):
        """After the reply: replace the pending reservation with the listed cost. Returns it."""
        return self._record("settle", model, uid, outputs)

    @property
    def total(self):
        return sum(self.spent.values())

    @property
    def pending(self):
        return dict(self._open) if self._open else None

    def summary(self):
        """Dollars per model and in total, pending reservation included."""
        return {**{model: self.spent[model]/BILLION for model in sorted(PRICES)},
                "total": self.total/BILLION}
