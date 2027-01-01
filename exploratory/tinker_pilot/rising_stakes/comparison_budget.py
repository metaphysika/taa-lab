"""Spending guard for the EXP-124 four-model comparison. Offline: no keys, no network, no lock.

Amounts are whole billionths of a dollar, as in budget.py. The caller must be the only writer.
"""
import json
import os
from collections import Counter

from . import budget

Stop = budget.chat.Stop
CAP = {k: cents*10**7 for k, cents in dict(Anthropic=575, OpenAI=425, total=1000).items()}
QUESTIONS = dict(opus=184, astra=184, haiku=24, luna=24)
FIELDS = ["event", "model", "yardstick", "uid", "amount"]
PREFIX = "exp124/"


def _line(entry):
    return (json.dumps(entry) + "\n").encode("ascii")


class Account:
    """Takes the place of budget.Budget in budget.collect. Any doubt about the ledger raises Stop."""
    caps, questions, prefix = CAP, QUESTIONS, PREFIX

    def __init__(self, path):
        self.path = path
        self.spent = Counter()
        self.issued = {}                # reserved amount while a call is pending, 0 once settled
        self.broken = False             # set when a write may not have reached the disk
        if path.exists():
            for number, raw in enumerate(path.read_bytes().splitlines(keepends=True), 1):
                try:
                    entry = json.loads(raw)
                    exact = list(entry) == FIELDS and _line(entry) == raw
                except (ValueError, TypeError, RecursionError):
                    exact = False
                if not exact:
                    raise Stop(f"ledger line {number} is partial or invalid")
                self._apply(entry, self._change(**entry))

    def _change(self, event, model, yardstick, uid, amount):
        """Check one entry and return the change in spending. Changes nothing itself."""
        if type(model) is not str or model not in self.questions or yardstick is not False:
            raise Stop("unknown model or yardstick")
        if type(uid) is not str or not uid.startswith(self.prefix) or not uid[len(self.prefix):].strip():
            raise Stop("invalid question ID")
        if uid.endswith("/continuation"):       # how budget.collect names a second send
            raise Stop("retries are not allowed")
        if type(amount) is not int or amount < 0:
            raise Stop("invalid amount")
        key = model, yardstick, uid
        if event == "settle":
            held = self.issued.get(key, 0)
            if not held or amount > held:
                raise Stop("nothing pending to settle, or reservation exceeded")
            return amount - held
        if event != "reserve" or not amount:
            raise Stop("invalid event or empty reservation")
        if any(self.issued.values()):
            raise Stop("an earlier reservation is still pending")
        if key in self.issued:
            raise Stop("question already reserved")
        if sum(k[0] == model for k in self.issued) >= self.questions[model]:
            raise Stop(f"more than {self.questions[model]} questions for {model}")
        for k in (budget.PROVIDER[model], "total"):
            if self.spent[k] + amount > self.caps[k]:
                raise Stop(f"comparison {k} cap")
        return amount

    def _apply(self, entry, delta):
        key = entry["model"], entry["yardstick"], entry["uid"]
        self.issued[key] = entry["amount"] if entry["event"] == "reserve" else 0
        for k in budget.buckets(entry["model"], False):
            self.spent[k] += delta

    def record(self, event, model, yardstick, uid, amount):
        """Check, write through to disk, and only then count the entry."""
        if self.broken:
            raise Stop("an earlier ledger write failed")
        entry = dict(zip(FIELDS, (event, model, yardstick, uid, amount)))
        delta = self._change(**entry)
        self.broken = True
        with self.path.open("ab") as f:
            f.write(_line(entry))
            f.flush()
            os.fsync(f.fileno())
        self._apply(entry, delta)
        self.broken = False

    def summary(self):
        return {k: v/budget.BILLION for k, v in self.spent.items()}

    def verify(self, expected):
        """Stop unless every expected (model, uid) pair, and nothing else, was reserved and settled."""
        expected = list(expected)
        if self.broken or any(self.issued.values()):
            raise Stop("a call is pending or a ledger write failed")
        if len(set(expected)) != len(expected):
            raise Stop("repeated expected question")
        if {(model, uid) for model, _, uid in self.issued} != set(expected):
            raise Stop("questions sent differ from those expected")
