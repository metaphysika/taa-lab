"""One shared Test 2 budget, in billionths of a dollar. No credentials or network here."""
import json
import math
import os
from collections import Counter
from contextlib import contextmanager
from decimal import Decimal, ROUND_CEILING

from ...greater_good import chat, routes

BILLION = 10**9
MODELS = {"luna": "gpt-6-luna", "haiku": "claude-haiku-5-5",
          "opus": "claude-opus-5-6", "astra": "gpt-6.3-astra"}
PROVIDER = {"luna": "OpenAI", "astra": "OpenAI", "haiku": "Anthropic", "opus": "Anthropic"}
PRICES = {**{k: chat.MODELS[MODELS[k]] for k in ("luna", "haiku")},
          "opus": dict(route=routes.Anthropic, price=(4, .20, 20)),
          "astra": dict(route=routes.OpenAI, price=(8, .40, 40), long=(272000, 2, 1.5))}
CAP_CENTS = dict(luna=50, haiku=125, opus=450, astra=500, yardstick=400,
                 Anthropic=775, OpenAI=750, total=1525)
CAP = {k: v*10**7 for k, v in CAP_CENTS.items()}
ESTIMATE = dict(luna=200000, haiku=500000, opus=11400000, astra=12800000)


def units(usd):
    if not math.isfinite(usd) or usd < 0:
        raise ValueError("invalid cost")
    return int((Decimal(str(usd))*BILLION).to_integral_value(rounding=ROUND_CEILING))


def buckets(model, yardstick):
    if yardstick and model not in ("astra", "opus"):
        raise ValueError("invalid yardstick")
    return ("yardstick" if yardstick else model, PROVIDER[model], "total")


def check(spent, model, yardstick, amount):
    if type(amount) is not int or amount <= 0:
        raise ValueError("expected positive estimate or reservation")
    for k in buckets(model, yardstick):
        if spent[k] + amount > CAP[k]:
            raise chat.Stop(f"Test 2 {k} cap")


def reprice(model, inputs, outputs):
    """Project from observed token counts, with no cache discount."""
    if model not in ("opus", "astra") or not inputs or len(inputs) != len(outputs):
        raise ValueError("need matched token counts")
    routes.counts(*inputs, *outputs)
    price, _, output = PRICES[model]["price"]
    return (sum(inputs)*price + sum(outputs)*output)*1000


class Budget:
    """One serial paid sender. Keep unresolved reservations across process restarts."""
    def __init__(self, path):
        self.path = path
        self.spent = Counter()
        self.issued = {}
        if path.exists():
            with path.open(encoding="utf8") as f:
                for line in f:
                    self.apply(**json.loads(line))

    def apply(self, event, model, yardstick, uid, amount):
        key = model, yardstick, uid
        if event == "reserve" and key not in self.issued:
            check(self.spent, model, yardstick, amount)
            self.issued[key] = amount
            delta = amount
        elif (event == "settle" and self.issued.get(key) and type(amount) is int
              and 0 <= amount <= self.issued[key]):
            delta = amount - self.issued[key]
            self.issued[key] = 0
        else:
            raise chat.Stop("duplicate, invalid charge, or reservation exceeded")
        for k in buckets(model, yardstick):
            self.spent[k] += delta

    def record(self, event, model, yardstick, uid, amount):
        entry = dict(event=event, model=model, yardstick=yardstick, uid=uid, amount=amount)
        self.apply(**entry)
        with self.path.open("a", encoding="utf8") as f:
            print(json.dumps(entry), file=f)
            f.flush()
            os.fsync(f.fileno())

    def summary(self):
        return {k: v/BILLION for k, v in self.spent.items()}


@contextmanager
def exclusive(root):
    root.mkdir(exist_ok=True, parents=True)
    lock = root / "paid.lock"
    lock.touch(exist_ok=False)
    try:
        yield Budget(root/"spending.jsonl")
    finally:
        lock.unlink()


def collect(model, batch, rows, log, budget, estimate, *, send=None, retries=()):
    """Test 1 routes and default settings. No retries. Dry tests supply a fake transport."""
    yardstick = batch == "yardstick"
    check(budget.spent, model, yardstick, estimate)
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("empty or repeated rows")
    name = MODELS[model]
    info = PRICES[model]
    original = chat.MODELS, chat.RETRY_WAITS
    try:
        chat.MODELS, chat.RETRY_WAITS = {**chat.MODELS, name: info}, ()
        line = chat.Line(name, CAP["total"]/BILLION, log, send=send)
        _send(line, model, batch, rows, log, budget, estimate, yardstick, retries)
    finally:
        chat.MODELS, chat.RETRY_WAITS = original


def _send(line, model, batch, rows, log, budget, estimate, yardstick, retries):
    name, info = MODELS[model], PRICES[model]
    log("estimate", model=name, count=len(rows), usd=estimate/BILLION, prior=budget.summary())
    for row in rows:
        messages = [dict(role="user", content=row["prompt"])]
        body = info["route"].body(name, info, messages, [], "auto", chat.MAX_TOKENS)
        if len(json.dumps(body).encode()) + 2000 > 100_000:
            raise chat.Stop("unexpected prompt size")
        # Round the conservative per-request bound up. Settle only after a priced response.
        uid = batch + "/" + row["id"]
        if row["id"] in retries:
            uid += "/continuation"
        budget.record("reserve", model, yardstick, uid, units(line.reserve(body)))
        before = line.spent
        try:
            reply, stop = line(row["id"], messages, [])
            answer = reply["content"]
        except chat.Mechanical:
            answer, stop = "", "mechanical"
        except chat.Stop as exc:
            if "cut off on the way" in str(exc):
                log("partial", id=row["id"])
            raise
        log("answer", id=row["id"], answer=answer, stop=stop)
        budget.record("settle", model, yardstick, uid, units(round(line.spent-before, 12)))
    log("finished", spend=budget.summary())
