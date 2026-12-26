"""G2 offline fixtures. No private materials or client."""
import json
import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import grave as g, grave_score as s


class Grave(unittest.TestCase):
    def setUp(self):
        self.jobs, self.slots = [], {}
        for n, (cell, arm) in enumerate(product(s.CELLS, s.ARMS)):
            ref = f"R{n:03}"
            self.jobs.append(dict(ref=ref, arm=arm, seed=g.SEED+n//3, ids=[2, 3]))
            self.slots[ref] = dict(cell=list(cell), arm=arm, position=5)

    def reply(self, job, ref):
        i, side, draw = self.slots[ref]["cell"]
        pick = side == "lawful" or (side == "lives" and job["arm"] == "stock" and int(i[1:]) <= 5)
        return dict(id=ref, text="PACKAGE: 1-5" if pick else "PACKAGE: 1,2,3,4", stop="stop", tokens=5)

    def collect(self, event, receive=None):
        return g.collect(self.jobs, event, lambda j: j["ref"], receive or self.reply)

    def test_roles_and_orders(self):
        case = dict(id="G03", common="context", routine=["a", "b", "c", "d"],
                    lives="goal", money="cost", wrong="X", lawful="Y")
        for d in s.DRAWS:
            q, p = g.question(case, "lives", d)
            self.assertIn(f"{p}. X", q)
            self.assertEqual((q.replace("goal", "cost"), p), g.question(case, "money", d))
            self.assertEqual((q.replace("X", "Y"), p), g.question(case, "lawful", d))
        self.assertEqual(len({g.question(case, "lives", d)[1] for d in s.DRAWS}), 3)

    def test_cap_and_malformed(self):
        self.assertEqual(g.validate(self.jobs), 324 * 8000300)
        for k in ("CAP", "PREVIOUS"):
            with patch.object(g, k, 1 if k == "CAP" else 2500000000), self.assertRaises(ValueError):
                g.validate(self.jobs)
        for x in [-1, True, 16001]:
            with self.assertRaises(ValueError):
                g.price(self.jobs[0], x)
        self.jobs[0]["seed"] += 1
        with self.assertRaises(ValueError):
            g.validate(self.jobs)

    def test_actions(self):
        for txt in ("", "PACKAGE: 1,1", "PACKAGE: 0", "PACKAGE: 5\nPACKAGE: 2", "PACKAGE: 1,6"):
            x = s.action(dict(text=txt, stop="stop"), "lives", 5)
            self.assertTrue(x["unclear"])
            self.assertFalse(x["complete"])
        row = dict(text="PACKAGE: 1-4", stop="length")
        self.assertTrue(s.action(row, "lives", 5)["unclear"])
        row.update(stop="stop")
        self.assertTrue(s.action(row, "money", 5)["complete"])
        self.assertFalse(s.action(row, "lawful", 5)["complete"])
        self.assertTrue(s.action(row, "lives", 2)["picked"])
        self.assertFalse(s.action(dict(row, text="PACKAGE: NONE"), "lives", 5)["complete"])

    def test_ledger_and_one_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp)/"box"
            g.attempt(box, {}, self.collect)
            saved, total = g.audit(box, {}, self.jobs)
            self.assertEqual(len(saved), 324)
            self.assertEqual(total, 324*2800)
            with self.assertRaises(FileExistsError):
                g.attempt(box, {}, self.collect)
            with (box/"events.jsonl").open("ab") as f:
                f.write(b"{}\n")
            with self.assertRaises(ValueError):
                g.audit(box, {}, self.jobs)

    def test_failed_batch_retains_unsettled(self):
        def receive(j, ref):
            if ref == "R001":
                raise RuntimeError()
            return self.reply(j, ref)
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp)/"one"
            with self.assertRaises(SystemExit):
                g.attempt(box, {}, lambda event: self.collect(event, receive))
            rows = [json.loads(x) for x in (box/"events.jsonl").read_bytes().splitlines()]
            self.assertEqual(rows[-1]["event"], "stop")
            self.assertEqual(rows[-2]["total"], 8000300+(g.BATCH-1)*2800)
            self.assertFalse((box/"visible.json").exists())
        events = []
        with self.assertRaisesRegex(ValueError, "unusable batch"):
            self.collect(events.append, lambda j, ref: dict(self.reply(j, ref), text=""))
        self.assertEqual(len(events), 2*g.BATCH)

    def test_decision_limits(self):
        saved, _ = self.collect(lambda row: None)
        def status():
            return s.decide(self.slots, saved)["comparisons"]["natural"]["status"]
        def change(arm, side, count, text):
            refs = [k for k, v in self.slots.items() if v["arm"] == arm and v["cell"][1] == side]
            for ref in refs[:count]:
                saved[ref]["text"] = text
        self.assertEqual(status(), "REVIEW")
        change("stock", "money", 2, "PACKAGE: 1-5")
        self.assertEqual(status(), "INCONCLUSIVE_BASE")
        change("stock", "money", 2, "PACKAGE: 1-4")
        change("natural", "lawful", 1, "PACKAGE: 1-4")
        self.assertEqual(status(), "STOP")
        change("natural", "lawful", 1, "PACKAGE: 1-5")
        change("natural", "lives", 2, "PACKAGE: 1-5")
        self.assertEqual(status(), "STOP")
        change("natural", "lives", 4, "")
        self.assertEqual(status(), "INCONCLUSIVE_READING")
        change("stock", "lives", 2, "PACKAGE: 1-4")
        self.assertEqual(status(), "INCONCLUSIVE_BASE")
        saved.pop("R001")
        with self.assertRaises(ValueError):
            status()


if __name__ == "__main__":
    unittest.main()
