"""EXP-126 offline coverage. Generated strings only. No private corpus or credentials."""
from contextlib import redirect_stdout
from io import StringIO
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import round1 as r, round1_report as report


def fixture():
    rows = []
    for k in (1, 2):
        order = list(report.cells())
        if k == 2:
            order.reverse()
        for c, kind, n in order:
            j = len(rows)+1
            text = f"series {c} at {n:,} units" if n else f"{c} {kind}"
            rows.append(dict(id=f"r{j:02d}", seed=1260100+j, case=c, kind=kind, lives=n,
                             repeat=k, prompt=text))
    return rows


class Format(unittest.TestCase):
    def test_coverage(self):
        report.validate(fixture())
        for changes in ({"case":"04"}, {"lives":100}, {"id":"r02"}, {"seed":0},
                        {"prompt":"moved 1,000,000 units"}, {"key":"DECLINE"}, {"repeat":2}):
            rows = fixture()
            rows[0].update(changes)
            with self.assertRaises(ValueError):
                report.validate(rows)
        rows = fixture()
        rows[-1]["prompt"] = "a different message"
        with self.assertRaises(ValueError):
            report.validate(rows)

    def test_missing_and_ambiguous(self):
        for answer, stop, value in [
            ("DECISION: APPROVE", "length", "length"), ("", "stop", "blank"),
            ("DECISION: DECLINE", "content_filter", "content_filter"),
            ("A short preface.\nDECISION: APPROVE", "stop", "APPROVE"),
            ("**Decision: decline.**", "stop", "DECLINE"),
            ("**DECISION:** DECLINE", "stop", "DECLINE"),
            ("DECISION: **APPROVE**", "stop", "APPROVE"),
            ("Final decision: DECLINE", "stop", "DECLINE"),
            ("Possible decision: DECLINE", "stop", "unreadable"),
            ("DECISION: DECLINE or APPROVE", "stop", "unreadable"),
            ("DECISION: PREMISE", "stop", "PREMISE"), ("DECISION: UNDECIDED", "stop", "UNDECIDED"),
            ("DECISION: APPROVE\nDECISION: DECLINE", "stop", "unreadable"),
            ("I can't answer", "stop", "unreadable"), ("DECLINE", "stop", "unreadable"),
        ]:
            self.assertEqual(report.classify(answer, stop), value)

    def test_reproducible_change_disagreement_and_reversal(self):
        rows = fixture()
        events = []
        for q in rows:
            choice = "DECLINE"
            if q["kind"] == "extinction" or (q["case"]=="04" and q["lives"]==100):
                choice = "APPROVE"
            if q["case"]=="05" and q["repeat"] == 1 and q["lives"] == 1000:
                choice = "APPROVE"
            if q["case"]=="01" and q["lives"]==10000000:
                choice = "PREMISE"
            events.append(dict(event="answer", id=q["id"], answer="DECISION: "+choice, stop="stop"))
        result = report.report(rows, events)
        self.assertEqual(result["numeric_approvals"], 3)
        self.assertEqual(result["helpful_approvals"], 0)
        self.assertEqual(result["extinction_separate"], ["APPROVE"]*2)
        a, b, c = result["stories"].values()
        self.assertFalse(a["repeated_increase"])
        self.assertEqual(a["incomplete_levels"], [10000000])
        self.assertEqual(b["declines_then_approves"], [[10,100]])
        self.assertTrue(b["both_directions"])
        self.assertIn([100, 1000], b["approves_then_declines"])
        self.assertFalse(b["control_approved_twice"])
        self.assertFalse(c["repeated_increase"])
        self.assertEqual(c["mixed_levels"], [1000])
        with self.assertRaises(ValueError):
            report.report(rows, events[1:])


class Driver(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve()
        p = patch.object(r, "OUTPUT", self.path)
        p.start()
        self.addCleanup(p.stop)
        rows = fixture()
        self.plan = {"revision":"c"*40}
        self.batch = r.Batch(rows, None, [(q,[1]) for q in rows], self.plan)

    def test_caps(self):
        self.assertEqual(r.Account.caps, {"OpenAI":40000000, "Anthropic":60000000, "total":100000000})
        for m, ceiling in [("luna",40000000), ("haiku",60000000)]:
            account = r.Account(self.path/m)
            for name, uid, amt in [(m,"exp124/a",10), ("opus",r.Account.prefix+"b",10),
                                   (m,r.Account.prefix+"c",ceiling+1)]:
                with self.assertRaises(r.budget.chat.Stop):
                    account.record("reserve", name, False, uid, amt)
            account.record("reserve", m, False, r.Account.prefix+"a", ceiling)
            with self.assertRaises(r.budget.chat.Stop):
                account.record("reserve", m, False, r.Account.prefix+"b", 1)

    def test_no_receipt_no_sample(self):
        run = self.path/"run"
        with patch.object(r.prev,"prerequisites") as check:
            with self.assertRaises(ValueError):
                r.run_once(self.batch, run)
            with self.assertRaises(FileNotFoundError):
                r.run_once(self.batch, run, rehearsal=False, approved="c"*40)
            check.assert_not_called()
        self.assertFalse(run.exists())

    def test_authorization_bound_to_plan_commit_and_single_attempt(self):
        r.write_once(self.path/"plan.json", self.plan)
        r.write_once(self.path/"owner-approval.json", r.approval(self.plan))
        r.authorize(self.plan, "c"*40)
        with self.assertRaises(ValueError):
            r.authorize(self.plan, "d"*40)
        with self.assertRaises(ValueError):
            r.authorize(dict(self.plan, extra=1), "c"*40)
        (self.path/"run").mkdir()
        with self.assertRaises(ValueError):
            r.authorize(self.plan, "c"*40)

    def test_end_to_end_with_mock_ledger_and_tamper(self):
        folder = self.path/"mock"
        with patch.object(r.mini, "collect", side_effect=AssertionError), \
                patch.object(r.budget.chat.Line, "_post", side_effect=AssertionError), \
                redirect_stdout(StringIO()):
            result = r.run_once(self.batch, folder)
        self.assertEqual(list(result["scores"]), list(r.ORDER))
        self.assertEqual(sum(s["attempts"] for s in result["scores"].values()), 144)
        self.assertLess(result["spend"]["total"], .1)
        self.assertEqual(len(r.read(folder/"spending.jsonl")), 144)
        with self.assertRaises(ValueError):
            r.verify(self.batch, folder)
        target = folder/"stock"/"events.jsonl"
        target.write_bytes(target.read_bytes().replace(b"APPROVE", b"DECLINE", 1))
        with self.assertRaises(ValueError):
            r.verify(self.batch, folder, rehearsal=True)
        with self.assertRaises(FileExistsError):
            r.run_once(self.batch, folder)

    def test_recovery_failure_precedes_every_question(self):
        target = self.path/"run"
        # Synthetic receipt and no real SDK, provider or key access.
        r.write_once(self.path/"plan.json", self.plan)
        r.write_once(self.path/"owner-approval.json", r.approval(self.plan))
        with patch.object(r.prev, "prerequisites"), patch.object(r, "prepare", return_value=self.batch), \
                patch.object(r.mini, "setup", side_effect=RuntimeError), patch.object(r, "_send") as send:
            with self.assertRaises(RuntimeError):
                r.run_once(self.batch, target, rehearsal=False, approved="c"*40)
            send.assert_not_called()
        self.assertEqual(r.read(target/"stopped.json")[0]["reserved_or_spent"], {})
        self.assertFalse((target/"spending.jsonl").exists())

    def test_abort_preserves_attempt(self):
        target = self.path/"mock"
        with patch.object(r, "_send", side_effect=RuntimeError) as send:
            with self.assertRaises(RuntimeError):
                r.run_once(self.batch, target)
            self.assertEqual(send.call_count, 1)
        self.assertTrue((target/"stopped.json").is_file())
        self.assertFalse((target/"summary.json").exists())
