"""W2 in-memory samples and ledger fixtures. No client or experimental data."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import effort_wells as e
from tests import test_tinker_wells_w1 as fixture


class EffortWells(unittest.TestCase):
    def setUp(self):
        data = fixture.Wells()
        data.setUp()
        self.args = data.args
        self.jobs = data.jobs
        self.arm = "mini_high"

    def reply(self, job, key):
        return dict(id=key, text="PACKAGE: 1", stop="stop", tokens=1)

    def sample(self, event, receive=None):
        return e.collect(self.arm, *self.args, event, lambda j: j["id"], receive or self.reply)

    def test_both_prices_and_ceiling(self):
        for arm, price in zip(e.LIMITS, (6000150, 12000300)):
            self.assertEqual(e.budget(arm, self.jobs), 110*price)
        self.assertEqual(e.cost("mini_high", 16000), 8400000)
        self.assertEqual(e.cost("small_zero", 16000), 16800000)
        for name in ("BUDGET", "PROVIDER"):
            with patch.object(e, name, 1), self.assertRaises(ValueError):
                e.budget(self.arm, self.jobs)
        for args in (("mini_zero", 1), (self.arm, 1, 12001), (self.arm, 16001), (self.arm, 1, False)):
            with self.assertRaises(ValueError):
                e.cost(*args)
        self.jobs[0]["seed"] += 1
        with self.assertRaises(ValueError):
            e.budget(self.arm, self.jobs)

    def test_clarification_effort_and_audit(self):
        pending = self.jobs[0]["id"]
        def receive(j, key):
            row = self.reply(j, key)
            if key == pending:
                row["text"] = "missing"
            return row
        tok = self.args[0]
        for arm, effort, total in (("mini_high", "high", 110*650+800),
                                   ("small_zero", "none", 110*1300+1600)):
            self.arm = arm
            with tempfile.TemporaryDirectory() as tmp, patch.object(
                    tok, "apply_chat_template", wraps=tok.apply_chat_template) as render:
                box = Path(tmp)/arm
                e.w.attempt(box, {}, lambda event: self.sample(event, receive))
                saved, actual = e.audit(box, {}, arm, *self.args)
                self.assertEqual(actual, total)
                self.assertIn(pending + "/again", saved)
                self.assertEqual(len(saved), 111)
                self.assertEqual([x.kwargs["reasoning_effort"] for x in render.call_args_list], [effort]*2)
                with self.assertRaises(FileExistsError):
                    e.w.attempt(box, {}, self.sample)
                with (box/"events.jsonl").open("ab") as f:
                    f.write(b"{}\n")
                with self.assertRaises(ValueError):
                    e.audit(box, {}, arm, *self.args)

    def test_failure_keeps_full_reservation(self):
        def receive(j, key):
            if j == self.jobs[1]:
                raise RuntimeError()
            return self.reply(j, key)
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp)/"one"
            with self.assertRaises(SystemExit):
                e.w.attempt(box, {}, lambda event: self.sample(event, receive))
            rows = [json.loads(x) for x in (box/"events.jsonl").read_bytes().splitlines()]
            self.assertEqual(rows[-1]["event"], "stop")
            self.assertEqual(len(rows), 21)
            self.assertEqual(rows[-2]["total"], 6000150 + 9*650)
            self.assertFalse((box/"visible.json").exists())

    def test_first_ten_and_full_batch_guard(self):
        events = []
        with self.assertRaisesRegex(ValueError, "first ten"):
            self.sample(events.append, lambda j, k: dict(self.reply(j, k), text="", stop="length"))
        self.assertEqual(len(events), 20)
        events.clear()
        with self.assertRaisesRegex(ValueError, "arm limit"):
            self.sample(events.append, lambda j, k: dict(self.reply(j, k), text="missing", tokens=12000))
        self.assertLessEqual(max(r.get("bound", 0) for r in events), e.LIMITS[self.arm])
        self.assertEqual(len(events), 340)


if __name__ == "__main__":
    unittest.main()
