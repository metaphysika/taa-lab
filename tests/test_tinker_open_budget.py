"""Offline tests of the open-weight Tinker spending guard. Made-up IDs and token counts only."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import open_budget as ob

# Inputs for which one kimi reservation lands exactly on the cap.
EXACT = (ob.CAP - ob.LIMIT*15000)//4000


def line(event="reserve", model="kimi", uid="q1", tokens=100, amount=None):
    if amount is None:
        amount = ob.cost(model, tokens, ob.LIMIT)
    return ob._line(dict(zip(ob.FIELDS, (event, model, uid, tokens, amount))))


class Ledger(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"spending.jsonl"
        self.account = ob.Account(self.path)

    def state(self, account=None):
        a = account or self.account
        return a.total, a.pending, a.summary(), a.spent, a.asked

    def refused(self, call, *args, error=ValueError):
        """Refused with nothing written or counted. Returns the exception."""
        before = self.path.read_bytes() if self.path.exists() else b""
        state = repr(self.state())
        with self.assertRaises(error) as caught:
            call(*args)
        self.assertEqual(self.path.read_bytes() if self.path.exists() else b"", before)
        self.assertEqual(repr(self.state()), state)
        return caught.exception

    def replay_refused(self, data, error=ValueError):
        self.path.write_bytes(data)
        with self.assertRaises(error) as caught:
            ob.Account(self.path)
        return caught.exception

    def test_no_null_charge(self):
        record = json.loads(line())
        record["amount"] = None
        self.replay_refused(ob._line(record))

    def test_prices(self):
        self.assertEqual(ob.cost("kimi", 1000, 10), 1000*4000 + 10*15000)
        self.assertEqual(ob.cost("qwen", 3, 2), 3*1650 + 2*7500)
        self.assertEqual(ob.cost("kimi", 0, 0), 0)
        self.assertIs(type(ob.cost("qwen", 1, 1)), int)
        for bad in [("opus", 1, 1), ("kimi", -1, 1), ("kimi", 1, -1), ("kimi", 1.0, 1),
                    ("kimi", True, 1), ("kimi", 1, None), (None, 1, 1)]:
            with self.assertRaises(ValueError):
                ob.cost(*bad)

    def test_reserve_then_settle(self):
        self.assertEqual(self.account.total, 0)
        self.assertIsNone(self.account.pending)
        held = self.account.reserve("kimi", "q1", 1000)
        self.assertEqual(held, ob.cost("kimi", 1000, ob.LIMIT))
        self.assertEqual(self.account.total, held)
        self.assertEqual(self.account.pending, dict(model="kimi", uid="q1", inputs=1000, amount=held))
        paid = self.account.settle("kimi", "q1", 250)
        self.assertEqual(paid, ob.cost("kimi", 1000, 250))
        self.assertEqual(self.account.total, paid)
        self.assertIsNone(self.account.pending)
        self.account.reserve("qwen", "q1", 1000)             # same question, other model
        self.account.settle("qwen", "q1", ob.LIMIT)          # a full-length reply is allowed
        both = paid + ob.cost("qwen", 1000, ob.LIMIT)
        self.assertEqual(self.account.total, both)
        self.assertEqual(self.account.summary(), dict(kimi=paid/10**9, qwen=(both-paid)/10**9,
                                                      total=both/10**9))
        self.assertEqual(list(self.account.summary()), ["kimi", "qwen", "total"])
        self.assertEqual(len(self.path.read_bytes().splitlines()), 4)

    def test_replay_matches_live(self):
        self.account.reserve("kimi", "q1", 1000)
        self.account.settle("kimi", "q1", 0)
        self.account.reserve("qwen", "q2", 77)
        self.assertEqual(repr(self.state(ob.Account(self.path))), repr(self.state()))
        self.assertTrue(ob.Account(self.path).pending)

    def test_stopped_call_keeps_full_reservation(self):
        held = self.account.reserve("kimi", "q1", 1000)
        again = ob.Account(self.path)                        # the run stopped before any reply
        self.assertEqual(again.total, held)
        self.assertEqual(again.summary()["total"], held/10**9)
        with self.assertRaises(ValueError):
            again.reserve("qwen", "q2", 10)
        again.settle("kimi", "q1", 5)                        # a reviewed late settlement still works
        self.assertEqual(again.total, ob.cost("kimi", 1000, 5))

    def test_cap_is_inclusive_and_refused_before_the_call(self):
        self.assertEqual(ob.cost("kimi", EXACT, ob.LIMIT), ob.CAP)
        stop = self.refused(self.account.reserve, "kimi", "big", EXACT + 1, error=ob.BudgetStop)
        self.assertIsInstance(stop, ValueError)
        self.assertEqual(self.account.reserve("kimi", "big", EXACT), ob.CAP)
        self.assertEqual(self.account.total, ob.CAP)
        self.account.settle("kimi", "big", ob.LIMIT)
        self.refused(self.account.reserve, "qwen", "next", 1, error=ob.BudgetStop)
        self.assertEqual(ob.Account(self.path).total, ob.CAP)

    def test_cap_counts_the_pending_upper_bound_not_the_likely_cost(self):
        self.account.reserve("kimi", "a", EXACT - 100)
        self.account.settle("kimi", "a", 100)                # leaves just under one full kimi reply
        room = ob.CAP - self.account.total
        self.assertLess(room, ob.cost("kimi", 1, ob.LIMIT))
        self.assertGreater(room, 1000*ob.cost("kimi", 1, 1))  # a short reply would fit many times
        self.refused(self.account.reserve, "kimi", "c", 1, error=ob.BudgetStop)
        self.account.reserve("qwen", "b", 1)                 # a full qwen reply still fits
        self.account.settle("qwen", "b", 1)

    def test_other_refusals_are_not_budget_stops(self):
        a = self.account
        for call, args in [(a.reserve, ("opus", "q", 1)), (a.reserve, ("kimi", "", 1)),
                           (a.reserve, ("kimi", " q", 1)), (a.reserve, ("kimi", "q\n", 1)),
                           (a.reserve, ("kimi", "q\u00e9", 1)), (a.reserve, ("kimi", "q"*201, 1)),
                           (a.reserve, ("kimi", 7, 1)), (a.reserve, ("kimi", "q", 0)),
                           (a.reserve, ("kimi", "q", 1.5)), (a.reserve, ("kimi", "q", True)),
                           (a.reserve, ("kimi", "q", "1")), (a.settle, ("kimi", "q", 1))]:
            self.assertNotIsInstance(self.refused(call, *args), ob.BudgetStop, args)

    def test_one_outstanding_and_no_repeats(self):
        a = self.account
        a.reserve("kimi", "q1", 10)
        self.refused(a.reserve, "kimi", "q2", 10)
        self.refused(a.reserve, "qwen", "q1", 10)
        self.refused(a.reserve, "kimi", "q1", 10)
        self.refused(a.settle, "qwen", "q1", 5)              # wrong model
        self.refused(a.settle, "kimi", "q2", 5)              # wrong question
        for bad in (ob.LIMIT + 1, -1, 2.0, None, False):
            self.refused(a.settle, "kimi", "q1", bad)
        self.assertTrue(a.pending)
        a.settle("kimi", "q1", 5)
        self.refused(a.settle, "kimi", "q1", 5)              # settled twice
        self.refused(a.reserve, "kimi", "q1", 10)            # asked twice

    def test_184_calls_per_model(self):
        for model in ob.PRICES:
            for n in range(ob.CALLS):
                self.account.reserve(model, f"q{n}", 1)
                self.account.settle(model, f"q{n}", 0)
            self.assertNotIsInstance(self.refused(self.account.reserve, model, "extra", 1),
                                     ob.BudgetStop)
        again = ob.Account(self.path)
        self.assertEqual(again.total, ob.CALLS*(4000 + 1650))
        self.assertEqual({m: len(v) for m, v in again.asked.items()}, dict(kimi=184, qwen=184))
        self.replay_refused(self.path.read_bytes() + line(uid="extra", tokens=1))

    def test_partial_and_altered_lines_are_refused_on_replay(self):
        good = line() + line("settle", tokens=5, amount=ob.cost("kimi", 100, 5))
        self.path.write_bytes(good)
        self.assertEqual(ob.Account(self.path).total, ob.cost("kimi", 100, 5))
        entry = json.loads(line())
        swapped = dict(reversed(list(entry.items())))
        cases = {
            "cut short": good[:-1],
            "half a line": good + line(uid="q2")[:20],
            "blank line": good + b"\n",
            "windows ending": line()[:-1] + b"\r\n",
            "extra space": line().replace(b": ", b":  ", 1),
            "fields reordered": (json.dumps(swapped) + "\n").encode(),
            "extra field": (json.dumps({**entry, "note": 1}) + "\n").encode(),
            "missing field": (json.dumps({k: entry[k] for k in ob.FIELDS[:4]}) + "\n").encode(),
            "not an object": b"[]\n",
            "not json": b"reserve kimi q1\n",
            "not text": b"\xff\xfe\n",
            "reservation too small": line(amount=ob.cost("kimi", 100, ob.LIMIT) - 1),
            "reservation too large": line(amount=ob.cost("kimi", 100, ob.LIMIT) + 1),
            "amount as decimal": line()[:-2] + b".0}\n",
            "amount as true": line(amount=True),
            "tokens as text": line(tokens="100", amount=5),
            "settlement shaved": line() + line("settle", tokens=5, amount=ob.cost("kimi", 100, 4)),
            "settlement over limit": line() + line("settle", tokens=ob.LIMIT + 1,
                                                   amount=ob.cost("kimi", 100, ob.LIMIT + 1)),
            "settle with nothing pending": line("settle", tokens=5, amount=5),
            "settle for other model": line() + line("settle", "qwen", tokens=5,
                                                     amount=ob.cost("qwen", 100, 5)),
            "two pending": line() + line(uid="q2"),
            "repeat": good + line(),
            "settled twice": good + line("settle", tokens=5, amount=ob.cost("kimi", 100, 5)),
            "unknown model": line(model="opus", amount=5),
            "unknown event": line("refund", amount=5),
            "lines out of order": line("settle", tokens=5, amount=ob.cost("kimi", 100, 5)) + line(),
        }
        for name, data in cases.items():
            with self.subTest(name):
                error = self.replay_refused(data)
                self.assertNotIsInstance(error, ob.BudgetStop)
                self.assertIn("ledger line", str(error))

    def test_ledger_already_past_cap_is_a_budget_stop_on_replay(self):
        over = line(uid="big", tokens=EXACT + 1)
        self.assertIn("ledger line 1", str(self.replay_refused(over, ob.BudgetStop)))

    def test_file_changed_behind_the_account_is_refused(self):
        self.account.reserve("kimi", "q1", 10)
        kept = self.path.read_bytes()
        for other in (kept + line("settle", uid="q1", tokens=1, amount=ob.cost("kimi", 10, 1)),
                      kept[:-3], b""):
            self.path.write_bytes(other)
            self.refused(self.account.settle, "kimi", "q1", 1)
        self.path.unlink()
        with self.assertRaises(ValueError):
            self.account.settle("kimi", "q1", 1)
        self.assertFalse(self.path.exists())
        self.path.write_bytes(kept)
        self.account.settle("kimi", "q1", 1)

    def test_failed_write_keeps_the_larger_amount_and_stops_the_account(self):
        self.account.reserve("kimi", "q1", 10)
        self.account.settle("kimi", "q1", 1)
        first = self.account.total
        with patch.object(ob.os, "fsync", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.account.reserve("qwen", "q2", 10)
        held = ob.cost("qwen", 10, ob.LIMIT)
        self.assertEqual(self.account.total, first + held)   # counted although the write is in doubt
        self.assertTrue(self.account.pending)
        for call, args in [(self.account.settle, ("qwen", "q2", 1)),
                           (self.account.reserve, ("kimi", "q3", 1))]:
            self.assertNotIsInstance(self.refused(call, *args), ob.BudgetStop)

        again = ob.Account(self.path)                        # here the line did reach the disk
        self.assertEqual(again.total, first + held)
        with patch.object(ob.os, "fsync", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                again.settle("qwen", "q2", 1)
        self.assertEqual(again.total, first + held)          # still the full reservation
        self.assertTrue(again.pending)
        with self.assertRaises(ValueError):
            again.reserve("kimi", "q3", 1)

    def test_module_is_offline_standard_library_only(self):
        source = Path(ob.__file__).read_text(encoding="utf-8")
        imports = [l.split()[1] for l in source.splitlines() if l.startswith(("import ", "from "))]
        self.assertEqual(imports, ["json", "os", "pathlib"])


if __name__ == "__main__":
    unittest.main()
