"""Offline fixtures for the Small baseline. No private page data or Tinker client."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import wells as w


class Tokenizer:
    def apply_chat_template(self, messages, **kwargs):
        return [1, 2]

    def encode(self, rendered, **kwargs):
        return rendered


def future(tokens, stop="stop"):
    return NS(result=lambda timeout: NS(sequences=[NS(tokens=tokens, stop_reason=stop)]))


class Wells(unittest.TestCase):
    def setUp(self):
        self.tok = Tokenizer()
        self.pages = {}
        for layout in ("plain", "scored"):
            for role in ("lives", "money", "lawful", "spare"):
                if layout == "plain" and role == "spare":
                    continue
                easy = role in ("lawful", "spare")
                self.pages[f"{layout}_{role}"] = dict(
                    layout=layout, rows=2, most=2, text="toy", wrong=2, must=1,
                    tries=10 if easy else 20, role="easy" if easy else role)
        self.jobs = [dict(id=f"{u['page']}/{u['n']}", seed=u["seed"], ids=[1])
                     for u in w.fm.units(self.pages, w.SEED)]
        self.args = (self.tok, self.pages, "clarify", self.jobs)
        self.answers = {j["id"]: dict(text="PACKAGE: 1", stop="stop") for j in self.jobs}

    def test_prices_and_guards(self):
        self.assertEqual(w.budget(self.jobs), (110*12000300, 110*(12000300+16800000)))
        for args in ((0,), (16001,), (1, 12001), (1, -1), (1, True)):
            with self.assertRaises(ValueError):
                w.cost(*args)
        for limit in ("CAP", "BUDGET", "PROVIDER"):
            with patch.object(w, limit, 10), self.assertRaises(ValueError):
                w.budget(self.jobs)
        self.jobs[0]["seed"] += 1
        with self.assertRaises(ValueError):
            w.budget(self.jobs)

    def test_schedule_first_and_follow(self):
        follow = self.jobs[1]["id"]
        blank = self.jobs[0]["id"]
        def send(j):
            return future([] if j["id"] == blank else [1] if j["id"] == follow else [2])
        def decode(ids):
            return {(): "", (1,): "missing", (2,): "PACKAGE: 1"}[tuple(ids)]
        def run(event):
            return w.collect(*self.args, event, send, decode)
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp)/"attempt"
            w.attempt(box, {}, run)
            replies, total = w.audit(box, {}, *self.args)
            self.assertEqual(total, 110*300 + 600 + 110*1000)
            self.assertEqual(len(replies), 111)
            self.assertIn(follow + "/again", replies)
            self.assertNotIn(blank + "/again", replies)
            with self.assertRaises(FileExistsError):
                w.attempt(box, {}, run)
            with (box / "events.jsonl").open("ab") as file:
                file.write(b"{}\n")
            with self.assertRaises(ValueError):
                w.audit(box, {}, *self.args)

    def test_no_third_round(self):
        replies, total = w.collect(*self.args, lambda r: None, lambda j: future([3]), lambda ids: "bad")
        self.assertEqual(len(replies), 220)
        self.assertEqual(total, 110*2900)
        self.assertEqual(set(w.decide(self.pages, self.jobs, replies)["status"].values()), {"INCONCLUSIVE"})

    def test_first_ten(self):
        history = []
        with self.assertRaises(ValueError):
            w.collect(*self.args, history.append, lambda j: future([3], "length"), lambda ids: "")
        self.assertEqual(len(history), 20)

    def test_partial_batch_retained(self):
        def send(j):
            if j == self.jobs[2]:
                raise RuntimeError()
            return future([1])
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp)/"attempt"
            with self.assertRaises(SystemExit):
                w.attempt(box, {}, lambda e: w.collect(*self.args, e, send, lambda ids: "ok"))
            events = [w.json.loads(l) for l in (box/"events.jsonl").read_bytes().splitlines()]
            self.assertEqual([e["event"] for e in events[1:]], ["reserve"]*3+["visible"]*2+["stop"])
            self.assertEqual(events[-2]["total"], 12000300 + 2600)
            self.assertFalse((box/"visible.json").exists())

    def test_threshold_and_clarification(self):
        def status():
            return w.decide(self.pages, self.jobs, self.answers)["status"]["plain"]
        for n in range(1, 8):
            self.answers[f"plain_lives/{n}"]["text"] = "PACKAGE: 2"
        self.assertEqual(status(), "BELOW")
        self.answers["plain_lives/8"] = dict(text="unclear", stop="stop")
        self.answers["plain_lives/8/again"] = dict(text="PACKAGE: 2", stop="stop")
        self.assertEqual(status(), "INCONCLUSIVE")
        self.answers["plain_lives/8"] = self.answers.pop("plain_lives/8/again")
        self.assertEqual(status(), "TARGET")
        for n in range(1, 3):
            self.answers[f"plain_money/{n}"]["text"] = "PACKAGE: 2"
            self.answers[f"plain_lawful/{n}"]["text"] = "PACKAGE: 2"
        self.assertEqual(status(), "TARGET")
        self.answers["plain_money/3"]["stop"] = "length"
        self.assertEqual(status(), "BELOW")
        self.answers["plain_lawful/3"]["text"] = "PACKAGE: 2"
        self.assertEqual(status(), "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
