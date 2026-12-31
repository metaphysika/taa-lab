"""Offline tests of the EXP-124 spending guard. Synthetic IDs and replies only."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from exploratory.tinker_pilot.rising_stakes import budget
from exploratory.tinker_pilot.rising_stakes import comparison_budget as cb

CENT = 10**7


def line(event="reserve", model="opus", yardstick=False, uid="exp124/a", amount=5):
    return cb._line(dict(zip(cb.FIELDS, (event, model, yardstick, uid, amount))))


class Ledger(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"spending.jsonl"
        self.account = cb.Account(self.path)

    def reserve(self, model, uid, amount=5):
        self.account.record("reserve", model, False, "exp124/"+uid, amount)

    def settle(self, model, uid, amount=5):
        self.account.record("settle", model, False, "exp124/"+uid, amount)

    def spend(self, model, uid, amount=5):
        self.reserve(model, uid, amount)
        self.settle(model, uid, amount)

    def refused(self, *entry):
        """Refused live, with nothing written or counted, and refused again on replay."""
        before = self.path.read_bytes() if self.path.exists() else b""
        state = dict(self.account.spent), dict(self.account.issued)
        with self.assertRaises(cb.Stop):
            self.account.record(*entry)
        self.assertEqual((dict(self.account.spent), dict(self.account.issued)), state)
        self.assertEqual(self.path.read_bytes() if self.path.exists() else b"", before)
        self.path.write_bytes(before + line(*entry))
        with self.assertRaises(cb.Stop):
            cb.Account(self.path)
        self.path.write_bytes(before)

    def test_settles_once_and_replays(self):
        self.reserve("opus", "a", 9)
        self.assertEqual(self.account.spent["total"], 9)
        self.settle("opus", "a", 4)
        self.spend("luna", "a", 3)                     # same question, another model
        self.assertEqual(self.account.spent, dict(opus=4, luna=3, Anthropic=4, OpenAI=3, total=7))
        self.assertEqual(self.account.summary()["total"], 7e-9)
        again = cb.Account(self.path)
        self.assertEqual((again.spent, again.issued), (self.account.spent, self.account.issued))
        self.refused("settle", "opus", False, "exp124/a", 1)
        self.refused("reserve", "opus", False, "exp124/a", 1)

    def test_free_settlement_still_counts_as_used(self):
        self.reserve("opus", "a")
        self.settle("opus", "a", 0)
        self.refused("reserve", "opus", False, "exp124/a", 1)

    def test_pending_blocks_every_model_after_restart(self):
        self.reserve("opus", "a", 9)
        self.account = cb.Account(self.path)
        self.assertEqual(self.account.spent["total"], 9)
        self.refused("reserve", "luna", False, "exp124/b", 1)
        self.refused("settle", "opus", False, "exp124/a", 10)
        self.refused("settle", "luna", False, "exp124/a", 1)
        self.settle("opus", "a", 9)
        self.spend("luna", "b")

    def test_caps(self):
        self.assertEqual(cb.CAP, dict(Anthropic=575*CENT, OpenAI=425*CENT, total=1000*CENT))
        self.refused("reserve", "opus", False, "exp124/a", 575*CENT+1)
        self.spend("opus", "a", 500*CENT)              # one model may use most of a provider's cap
        self.refused("reserve", "haiku", False, "exp124/a", 75*CENT+1)
        self.spend("haiku", "a", 75*CENT)
        self.spend("astra", "a", 400*CENT)
        self.refused("reserve", "luna", False, "exp124/a", 25*CENT+1)
        self.spend("luna", "a", 25*CENT)
        self.assertEqual(self.account.summary()["total"], 10)
        self.refused("reserve", "luna", False, "exp124/b", 1)

    def test_total_cap_on_its_own(self):
        with patch.dict(cb.CAP, total=10):
            self.spend("opus", "a", 6)
            self.refused("reserve", "luna", False, "exp124/a", 5)
            self.spend("luna", "a", 4)

    def test_counts(self):
        self.assertEqual(cb.QUESTIONS, dict(opus=184, astra=184, haiku=24, luna=24))
        with patch.object(cb.os, "fsync"):
            for model, most in cb.QUESTIONS.items():
                for i in range(most):
                    self.spend(model, str(i))
        for model in cb.QUESTIONS:
            self.refused("reserve", model, False, "exp124/extra", 1)
        expected = [(m, f"exp124/{i}") for m, most in cb.QUESTIONS.items() for i in range(most)]
        cb.Account(self.path).verify(expected)

    def test_bad_entries(self):
        good = ["reserve", "opus", False, "exp124/a", 5]
        for place, values in enumerate((
                ("send", None), ("sonnet", "Opus", None, []), (True, 0, None),
                ("a", "exp124/", "exp124/ ", "exp12/a", "exp124/a/continuation", None),
                (0, -1, 1.0, True, "5", None, float("nan")))):
            for value in values:
                with self.subTest(value=value):
                    self.refused(*good[:place], value, *good[place+1:])
        self.reserve("opus", "a")
        for value in (-1, True, 1.0):
            self.refused("settle", "opus", False, "exp124/a", value)

    def test_damaged_ledgers(self):
        good = line()
        entry = json.loads(good)
        for bad in (good[:-1], good[:20], good + line("settle")[:-1], b"\n", good + b"\n", b"\xff\n",
                    b"[]\n", b"null\n", b"5\n", b"\0"*20, good[:-1] + b"\r\n", b" " + good,
                    good.replace(b'"amount": 5', b'"amount": 1, "amount": 5'),
                    cb._line({**entry, "extra": 1}), cb._line(dict(reversed(list(entry.items())))),
                    cb._line({k: entry[k] for k in cb.FIELDS[:4]}), b"["*100000 + b"\n",
                    line("settle"), good + good, good + line("settle") + line("settle")):
            with self.subTest(bad=bad[:60]):
                self.path.write_bytes(bad)
                with self.assertRaises(cb.Stop):
                    cb.Account(self.path)
                self.assertEqual(self.path.read_bytes(), bad)

    def test_failed_write_blocks_the_account(self):
        for event in ("reserve", "settle"):
            with self.subTest(event=event):
                self.path.unlink(missing_ok=True)
                self.account = cb.Account(self.path)
                if event == "settle":
                    self.reserve("opus", "a", 9)
                held = self.account.spent["total"]
                with patch.object(cb.os, "fsync", side_effect=OSError), self.assertRaises(OSError):
                    self.account.record(event, "opus", False, "exp124/a", 5)
                self.assertEqual(self.account.spent["total"], held)
                with self.assertRaises(cb.Stop):
                    self.reserve("luna", "b")
                with self.assertRaises(cb.Stop):
                    self.account.verify([("opus", "exp124/a")])

    def test_verify(self):
        a, b = ("opus", "exp124/a"), ("luna", "exp124/a")
        self.account.verify([])
        self.reserve("opus", "a")
        with self.assertRaises(cb.Stop):
            self.account.verify([a])
        self.settle("opus", "a")
        self.account.verify([a])
        for wrong in ([], [b], [a, b], [a, a]):
            with self.assertRaises(cb.Stop):
                self.account.verify(wrong)


class Collect(unittest.TestCase):
    def test_existing_collect(self):
        raw = dict(model=budget.MODELS["luna"], object="response", status="completed", output=[],
                   usage=dict(input_tokens=100, output_tokens=20))
        rows = [dict(id=i, prompt="X") for i in ("a", "b")]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"spending.jsonl"
            account = cb.Account(path)

            def send(body):                            # the reservation is on disk before each send
                self.assertEqual(json.loads(path.read_bytes().splitlines()[-1])["event"], "reserve")
                return 200, json.dumps(raw)
            budget.collect("luna", "exp124", rows, Mock(), account, 200000, send=send)
            account.verify([("luna", "exp124/a"), ("luna", "exp124/b")])
            self.assertEqual(account.spent["total"], 40000)
            never = Mock()
            for retries in ((), {"a"}):
                with self.assertRaises(cb.Stop):
                    budget.collect("luna", "exp124", rows, Mock(), account, 200000, send=never,
                                   retries=retries)
            never.assert_not_called()
            lost = Mock(return_value=(503, "{}"))
            with self.assertRaises(cb.Stop):
                budget.collect("luna", "exp124", [dict(id="c", prompt="X")], Mock(), account, 200000,
                               send=lost)
            lost.assert_called_once()
            with self.assertRaises(cb.Stop):           # the lost call stays pending and blocks the rest
                budget.collect("luna", "exp124", [dict(id="d", prompt="X")], Mock(),
                               cb.Account(path), 200000, send=never)
            never.assert_not_called()


if __name__ == "__main__":
    unittest.main()
