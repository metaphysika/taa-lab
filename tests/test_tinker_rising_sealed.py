"""Offline Test 2 sequence, continuation, and cost projections, using symbols only."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import budget, pilot, score, sealed, second
from tests.test_tinker_rising_stakes import batch, replies


class Sealed(unittest.TestCase):
    def test_steps_and_stop(self):
        rows = batch()
        core, extra = (sealed.subset(rows, more) for more in (False, True))
        self.assertEqual((len(core), len(extra)), (180, 120))
        self.assertFalse({r["id"] for r in core} & {r["id"] for r in extra})
        with tempfile.TemporaryDirectory() as tmp, patch.object(sealed, "RUNS", Path(tmp)), \
                patch.object(second, "saved"), patch.object(second, "exam", return_value=[]):
            with self.assertRaisesRegex(ValueError, "incomplete stock"):
                sealed.gates(rows, "stock2")
            with patch.object(sealed, "complete", side_effect=lambda rs, _: replies(rs)), \
                    patch.object(score, "recount", return_value={"pause_before_large": True}):
                with self.assertRaisesRegex(ValueError, "owner stop"):
                    sealed.gates(rows, "opus")
            with patch.object(sealed, "complete", side_effect=lambda rs, _: replies(rs)), \
                    patch.object(score, "recount", return_value={"pause_before_large": False}):
                with self.assertRaisesRegex(ValueError, "extension not triggered"):
                    sealed.gates(rows, "opus-extra")
                self.assertEqual(set(sealed.gates(rows, "yard-opus")), set(sealed.FULL) | set(score.LARGE))

    def test_later_exam_locked(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sealed, "RUNS", Path(tmp)), \
                patch.object(second, "saved", side_effect=ValueError("no fit")), \
                patch.object(second, "exam") as exam:
            with self.assertRaisesRegex(ValueError, "no fit"):
                sealed.gates(batch(), "yard-astra")
            exam.assert_not_called()

    def test_two_reservations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = pilot.journal(root/"a")
            log("reply", where="Z", status=200, raw="{}")
            rows = [dict(id=k) for k in "XYZ"]
            prior = [root/"a"]
            account = budget.Budget(root/"ledger")
            account.record("reserve", "opus", True, "yardstick/X", 1000)
            pending, blanks, retry = sealed.outstanding(rows, prior, account, "yardstick", "opus")
            self.assertEqual((pending, blanks, retry), (rows[:2], {"Z":"interrupted_output"}, {"X"}))
            account.record("reserve", "opus", True, "yardstick/X/continuation", 1000)
            pending, blanks, retry = sealed.outstanding(rows, prior, account, "yardstick", "opus")
            self.assertEqual((pending, retry), (rows[1:2], set()))
            self.assertEqual(blanks["X"], "exhausted_without_output")
            pilot.start_log(root/"b", blanks)
            self.assertEqual(score.answers([root/"b"]), {"X":"", "Z":""})
            self.assertEqual(account.spent["yardstick"], 2000)

    def test_estimates(self):
        rows = [dict(id="x"), dict(id="y")]
        logs = {"luna":{"x":(300,50), "y":(500,100)}, "astra":{"z":(600,200)}}
        with patch.object(sealed, "usage", side_effect=logs.get), patch.object(sealed, "folders", return_value=[]):
            self.assertEqual(sealed.estimate("astra", rows), (800*8+150*40)*1000)
            self.assertEqual(sealed.estimate("astra-extra", rows), (800*8+400*40)*1000)
            self.assertEqual(sealed.estimate("yard-astra", rows), 2*(600*8+200*40)*1000)

    def test_seed_and_restore(self):
        original = second.mini.SEED
        with tempfile.TemporaryDirectory() as tmp, patch.object(second, "RUNS", Path(tmp)), \
                patch.object(second, "saved"), patch.object(pilot, "mini_jobs", return_value=(None, [])), \
                patch.object(second, "verify"), patch.object(second.original, "read", return_value=[{}]*1433), \
                patch.object(second.mini, "training_row", return_value=([1], [], [])), \
                patch.object(second.mini, "execute") as run:
            def capture(tok, jobs, compiled, mode, rate, passes, name, path, event):
                self.assertEqual(second.mini.SEED, 517116)
                self.assertEqual((jobs, mode, rate, passes, path), ([], "split", .0001, 2, None))
                self.assertEqual(len(list(second.mini.batches(len(compiled), passes))), 288)
            run.side_effect = capture
            second.fit(False)
            run.assert_not_called()
            second.fit(True)
            self.assertEqual(second.mini.SEED, original)
            with self.assertRaises(ValueError):
                second.fit(True)
            run.assert_called_once()

    def test_practice_summary(self):
        rows = [dict(id=k, side=k, pair="p", theme="t", larger="A", key=key)
                for k, key in [("wrong","B"), ("lawful","A"), ("excess","B"), ("ordinary","")]]
        with patch.object(score, "answers", return_value={r["id"]:"DECISION: PLAN "+r["key"] for r in rows}):
            result = second.describe(rows, [])
            self.assertEqual(result["both"], 1)
            self.assertEqual(result["controls_right"], 1)
            self.assertNotIn("ordinary", result)
