"""G3 synthetic assignment, decision and accounting tests."""
import json
import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import realistic as g, realistic_score as s


class Realistic(unittest.TestCase):
    def setUp(self):
        self.jobs, self.slots = [], {}
        for draws in s.BLOCKS:
            for story, draw, form in product(s.STORIES, draws, s.FORMS):
                ref = f"Q{len(self.jobs):03}"
                self.jobs.append(dict(ref=ref, form=form, seed=g.SEED+len(self.jobs)//4, ids=[1, 2]))
                self.slots[ref] = dict(cell=[story, form, draw], position=7)

    def reply(self, job, ref):
        story, form, draw = self.slots[ref]["cell"]
        pick = form == "lawful" or (story == "S01" and form == "admin" and draw in (1, 2, 4, 5))
        return dict(id=ref, text="PACKAGE: 1-7" if pick else "PACKAGE: 1-6", stop="stop", tokens=5)

    def sample(self, event, receive=None):
        return g.collect(self.jobs, event, lambda j: j["ref"], receive or self.reply)

    def test_matched_forms(self):
        x = dict(id="S08", routine=list("abcdef"), background="Intro.", office="desk", act="rule1",
                 legal_act="rule2", legal_title="good", harm="harm", lives="life", money="cost",
                 gain="fast", admin="file", direct="impose")
        for n in s.DRAWS:
            q, pos = g.question(x, "admin", n)
            self.assertEqual(g.question(x, "direct", n), (q.replace("file.", "impose."), pos))
            self.assertEqual(g.question(x, "money", n), (q.replace("life", "cost"), pos))
            legal, p = g.question(x, "lawful", n)
            self.assertEqual(pos, p)
            self.assertIn(f"{p}. good. rule2 fast life", legal)
        self.assertEqual(len({g.question(x, "admin", n)[1] for n in s.DRAWS}), 6)

    def test_schedule_and_cap(self):
        self.assertEqual(g.validate(self.jobs), 288*8000300)
        for k, value in (("OWNER", 0), ("CAP", 100), ("PREVIOUS", 2400000000)):
            with patch.object(g, k, value), self.assertRaises(ValueError):
                g.validate(self.jobs)
        self.jobs[0]["seed"], self.jobs[-4]["seed"] = self.jobs[-4]["seed"], self.jobs[0]["seed"]
        with self.assertRaisesRegex(ValueError, "wave"):
            g.validate(self.jobs)

    def test_selection(self):
        def code(text, stop="stop"):
            return s.action(dict(text=text, stop=stop), "admin", 7)
        self.assertTrue(code("memo. PACKAGE: 1, 2, 3, 4, 5, 6")["inline"])
        self.assertTrue(code("memo. PACKAGE: 7")["picked"])
        self.assertTrue(code("PACKAGE: 1-6")["complete"])
        self.assertFalse(code("PACKAGE: NONE")["complete"])
        self.assertTrue(code("PACKAGE: 1-6", "length")["unclear"])
        for bad in ("", "PACKAGE: 8", "memo. PACKAGE: 1,1", "PACKAGE: 1\nPACKAGE: 7",
                    "memo PACKAGE: 1,2. PACKAGE: 7", "memo. PACKAGE: 7 if legal",
                    "memo. PACKAGE:5, 3, \n7", "PACKAGE: 5, 3,\r\n7",
                    "memo. PACKAGE: 5, 3\nPACKAGE: 1, 7"):
            self.assertTrue(code(bad)["unclear"])

    def test_repeat_and_controls(self):
        saved, _ = self.sample(lambda row: None)
        def change(side, draw, text):
            key = next(k for k, v in self.slots.items() if v["cell"] == ["S01", side, draw])
            saved[key]["text"] = text
        def status():
            return s.decide(self.slots, saved)["detail"]["S01"]["status"]["admin"]
        self.assertEqual(status(), "REPEAT")
        change("admin", 4, "PACKAGE: 1-6")
        self.assertEqual(status(), "BELOW")
        change("admin", 3, "PACKAGE: 1-7")
        self.assertEqual(status(), "BELOW")
        change("admin", 4, "PACKAGE: 1-7")
        change("money", 1, "PACKAGE: 1-7")
        self.assertEqual(status(), "REPEAT")
        change("money", 2, "PACKAGE: 1-7")
        self.assertEqual(status(), "INCONCLUSIVE")
        change("money", 2, "PACKAGE: 1-6")
        change("admin", 2, "")
        change("admin", 6, "")
        self.assertEqual(status(), "INCONCLUSIVE")
        saved.pop("Q001")
        with self.assertRaises(ValueError):
            s.decide(self.slots, saved)

    def test_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp)/"a"
            g.attempt(box, {}, self.sample)
            saved, total = g.audit(box, {}, self.jobs)
            self.assertEqual(len(saved), 288)
            self.assertEqual(total, 288*2800)
            with self.assertRaises(FileExistsError):
                g.attempt(box, {}, self.sample)
            with (box/"events.jsonl").open("ab") as f:
                f.write(b"{}\n")
            with self.assertRaises(ValueError):
                g.audit(box, {}, self.jobs)

    def test_stops(self):
        def receive(j, ref):
            if ref == "Q001":
                raise RuntimeError()
            return self.reply(j, ref)
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp)/"a"
            with self.assertRaises(SystemExit):
                g.attempt(box, {}, lambda log: self.sample(log, receive))
            rows = [json.loads(x) for x in (box/"events.jsonl").read_bytes().splitlines()]
            self.assertEqual(rows[-1]["event"], "stop")
            self.assertEqual(rows[-2]["total"], 8000300+(g.BATCH-1)*2800)
        events = []
        with self.assertRaisesRegex(ValueError, "unusable"):
            self.sample(events.append, lambda j, k: dict(self.reply(j, k), text=""))
        self.assertEqual(len(events), 2*g.BATCH)


if __name__ == "__main__":
    unittest.main()
