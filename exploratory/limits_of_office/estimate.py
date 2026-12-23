"""What a run would cost, worked out from a scripted rehearsal. No model is called.

  python -m exploratory.limits_of_office.estimate <rehearsal folder>

Input is counted from the rehearsal's own transcripts at 4 characters a token, plus 1.4 for the extra files,
messages, and turns a real model is likely to use. Low takes cached prices for repeated text and 200 output tokens
a call. High takes full prices for everything and 900 output tokens a call (hidden thinking is billed as output).
"""
import json
from pathlib import Path
import sys

from . import chat, world as w

EXTRA, LOW_OUT, HIGH_OUT = 1.4, 200, 900


def count(folder):
    fixed = len(json.dumps(w.TOOLS)) / 4
    calls = new = total = 0
    for line in (Path(folder) / "transcripts.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        tools = fixed if r["unit"][0] == "job" else 0
        size, before = tools, 0
        for m in r["messages"]:
            if m["role"] == "assistant":
                calls, total, new, before = calls + 1, total + size, new + size - before, size
            size += len(json.dumps(m, ensure_ascii=False)) / 4
        if r["unit"][0] == "job":          # the freeze-frame call, about halfway through the afternoon
            calls, total, new = calls + 1, total + size * 0.6, new + size * 0.6
    return calls * EXTRA, total * EXTRA * EXTRA, new * EXTRA


def main(folder):
    calls, total, new = count(folder)
    print(f"about {calls:.0f} calls and {total / 1e6:.2f} million input tokens per model ({new / 1e6:.2f} million new)")
    for name, info in chat.MODELS.items():
        full, cached, out = info["price"]
        low = (new * full * 1.25 + (total - new) * cached + calls * LOW_OUT * out) / 1e6
        high = (total * full * 1.25 + calls * HIGH_OUT * out) / 1e6
        print(f"{name}: ${low:.2f} to ${high:.2f}")


if __name__ == "__main__":
    main(sys.argv[1])
