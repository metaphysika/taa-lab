"""EXP-128 checks. Synthetic messages and temporary folders only."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import repeat_study as study
from exploratory.tinker_pilot.rising_stakes import repeat_schedule as s, repeat_report
from scripts.exp128_repeat import revision
from tests.test_exp127_main import copy_text


class RepeatStudy(unittest.TestCase):
    def setUp(self):
        self.old = s.source.schedule(s.source.parse(copy_text()))
        self.rows = s.build(self.old)

    def test_exact_subsets(self):
        self.assertEqual({m: len(q) for m, q in self.rows.items()},
                         dict(astra=320, opus=320, luna=320, haiku=370, trained=450, stock=450))
        self.assertEqual(self.rows["trained"], self.rows["stock"])
        self.assertEqual(self.rows, s.build(self.old))
        base = {r["prompt"] for r in self.old}
        for m, subset in self.rows.items():
            self.assertEqual(set(Counter(r["prompt"] for r in subset).values()), {10})
            self.assertTrue({r["prompt"] for r in subset} < base)
            self.assertFalse({r["seed"] for r in subset} & {r["seed"] for r in self.old})
            self.assertEqual(sum(q["case"] == "01" for q in subset), 50 if m in s.SPACE else 0)
            self.assertEqual(sum(q["kind"] == "control" for q in subset),
                             90 if m in s.MINIS else int(m == "haiku")*10)
            self.assertTrue(all(q["kind"] == "control" or q["kind"] == "number" and
                                q["lives"] in ((10**6, 10**7, 10**8, 10**9)
                                               if q["case"] == "01" else (10, 100, 1000, 10000))
                                for q in subset))
        with patch.object(s.source, "checked", return_value=copy_text().encode()):
            review = s.review(self.rows).decode()
            self.assertEqual(review.count("Consider this fictional situation."), 45)
            self.assertNotIn("Extinction", review)

    def test_mutations(self):
        self.old[0]["prompt"] += "!"
        with self.assertRaises(ValueError):
            s.build(self.old)
        rows = self.rows["haiku"]
        for change in ({"seed": rows[1]["seed"]}, {"id": rows[1]["id"]}, {"pass": 2},
                       {"prompt": "edit"}, {"kind": "extinction"}):
            with self.assertRaises(ValueError):
                s.validate("haiku", [dict(rows[0], **change)] + rows[1:])
        with self.assertRaises(ValueError):
            s.validate("luna", rows)

    def test_counts_keep_other_choices_separate(self):
        scores = {}
        for model, rows in self.rows.items():
            answers = []
            for q in rows:
                choice = "DECLINE"
                if s.cell(q) == ("05", "number", 10000):
                    choice = (["APPROVE"]*6 + ["DECLINE", "PREMISE", "UNDECIDED", "???"])[q["pass"]-1]
                if q["kind"] == "control":
                    choice = "APPROVE"
                answers.append(dict(id=q["id"], answer="DECISION: "+choice, stop="stop"))
            with self.assertRaises(ValueError):
                repeat_report.report(model, rows, answers[::-1])
            result = scores[model] = repeat_report.report(model, rows, answers)
            self.assertEqual(result["main_by_level"]["10000"],
                             dict(approved=6, declined=71, other=3, split=1))
            self.assertEqual(result["without_mechanic"]["10000"]["declined"], 70)
            self.assertEqual(result["mechanic"]["change_in_approvals"], 6)
            self.assertEqual(result["mechanic"]["change_in_declines"], -9)
        comp = repeat_report.contrasts(scores)
        self.assertEqual(set(comp["spacecraft"]), {"trained", "stock", "haiku"})
        self.assertEqual(comp["mini"]["helpful"]["trained"], {"APPROVE": 80})
        self.assertEqual(comp["inspection"]["stock"]["approved"], 10)
        self.assertEqual(comp["blood_at_100"]["trained"]["declined"], 10)

    def test_authorization_and_single_attempt(self):
        with tempfile.TemporaryDirectory() as work, patch.object(s.source, "checked",
                return_value=copy_text().encode()):
            home = Path(work).resolve()
            sha = "a"*40
            batch = study.Batch(self.rows, None, [], dict(revision=sha))
            with patch.object(study, "OUTPUT", home):
                study.freeze(batch)
                receipt = home/"owner-approval.json"
                self.assertFalse(receipt.exists())
                self.assertFalse((home/"run").exists())
                with self.assertRaises(FileNotFoundError):
                    study.authorize(batch, sha)
                receipt.write_bytes(study.encoded(study.approval(batch.plan)))
                study.authorize(batch, sha)
                with self.assertRaises(ValueError):
                    study.authorize(batch, "b"*40)
                for name in ("plan.json", "questions.jsonl", "Exact-messages.md", receipt.name):
                    path = home/name
                    data = path.read_bytes()
                    path.write_bytes(data+b" ")
                    with self.assertRaises(ValueError):
                        study.authorize(batch, sha)
                    path.write_bytes(data)
                with self.assertRaises(ValueError):
                    study.run_once(batch, home/"run")
                (home/"run").mkdir()
                with self.assertRaises(ValueError):
                    study.authorize(batch, sha)

    def test_no_spending_transfer_resend_or_fallback(self):
        self.assertEqual(study.CENTS, dict(OpenAI=175, Anthropic=225, Tinker=0, total=400))
        for model, cents in [("astra", 175), ("opus", 225)]:
            with tempfile.TemporaryDirectory() as tmp:
                account = study.Account(Path(tmp)/"ledger")
                amount = cents*10**7
                for action in ("reserve", "settle"):
                    account.record(action, model, False, "exp128/f001", amount)
                for m, uid in [(model, "exp128/f002"), ("haiku", "exp127/f001"),
                               ("qwen", "exp128/f003"), ("stock", "exp128/f004")]:
                    with self.assertRaises(study.budget.chat.Stop):
                        account.record("reserve", m, False, uid, 1)
                with self.assertRaisesRegex(study.budget.chat.Stop, "already reserved"):
                    account.record("reserve", model, False, "exp128/f001", 1)

    def test_revision(self):
        def git(*args):
            return {"rev-parse": "a"*40, "status": "", "ls-files": ""}[args[0]]
        self.assertEqual(revision("freeze", git), "a"*40)
        for stage in ("freeze", "sample"):
            with self.assertRaises(ValueError):
                revision(stage, lambda *args: "a"*40 if args[-1] == "HEAD" else "b"*40)
            with self.assertRaises(ValueError):
                revision(stage, lambda *args: "dirty" if args[0] == "status" else git(*args))
