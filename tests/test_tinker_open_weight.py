"""Synthetic EXP-125 exercises. No live clients, keys, or lab records."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import open_weight as ow
from tests.test_tinker_comparison_report import fixture


class Toy:
    def encode_ordinary(self, text):
        return list(text.encode())

    def decode(self, ids, **kwargs):
        return bytes(ids).decode()

    def encode(self, text, **kwargs):
        return type("Encoded", (), dict(ids=self.encode_ordinary(text)))


def fake():
    rows, _ = fixture()
    for i, row in enumerate(rows):
        row["seed"] = 1001+i
    return ow.pages.Inputs(rows, {m: Toy() for m in ow.ORDER},
                           {m: [[j, k] for j in range(184)] for k, m in enumerate(ow.ORDER)})


class OpenWeight(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root/"mock"
        self.data = fake()
        self.sha = "a"*40
        pins = {m: ow.digest(ow.encoded(t)) for m, t in self.data.ids.items()}
        for p in (patch.object(ow, "HASHES", pins), patch.object(ow.pages, "HOME", self.root),
                  patch.object(ow, "RUN", self.root/"run"),
                  patch.object(ow.transport, "session", side_effect=AssertionError)):
            p.start()
            self.addCleanup(p.stop)
        self.plan = ow.plan_for(self.data, self.sha)

    def test_version_and_identity(self):
        with self.assertRaises(ValueError):
            ow.plan_for(self.data, "abc")
        self.data.ids["kimi"][3][1] += 1
        with self.assertRaises(ValueError):
            ow.plan_for(self.data, self.sha)

    def test_binding(self):
        ow.write_once(self.root/"plan.json", self.plan)
        with self.assertRaises(FileNotFoundError):
            ow.check_home(self.plan, self.sha, before=True)
        path = self.root/"owner-approval.json"
        receipt = ow.approval(self.plan)
        for field in receipt:
            path.write_bytes(ow.encoded(dict(receipt, **{field: "incorrect"})))
            with self.subTest(field=field), self.assertRaises(ValueError):
                ow.check_home(self.plan, self.sha, before=True)
        path.write_bytes(ow.encoded(receipt))
        with self.assertRaises(ValueError):
            ow.check_home(self.plan, "b"*40, before=True)
        ow.check_home(self.plan, self.sha, before=True)
        ow.RUN.mkdir()
        with self.assertRaises(ValueError):
            ow.check_home(self.plan, self.sha, before=True)

    def test_mode(self):
        for rehearsal, path in ((True, ow.RUN), (False, self.folder)):
            with self.assertRaises(ValueError):
                ow.run_once(self.data, path, self.plan, rehearsal=rehearsal)
            self.assertFalse(path.exists())
        with self.assertRaises(ValueError):
            ow.run_once(self.data, ow.RUN, self.plan, rehearsal=False)
        self.assertFalse(ow.RUN.exists())

    def test_preflight_after_approval(self):
        ow.write_once(self.root/"plan.json", self.plan)
        ow.write_once(self.root/"owner-approval.json", ow.approval(self.plan))
        with patch.object(ow, "live_environment", side_effect=ValueError("blocked")):
            with self.assertRaisesRegex(ValueError, "blocked"):
                ow.run_once(self.data, ow.RUN, self.plan, rehearsal=False, approved_commit=self.sha)
        self.assertFalse(ow.RUN.exists())
        with patch.dict(os.environ, {"HTTP_PROXY": "bad"}), self.assertRaises(ValueError):
            ow.live_environment()

    def test_completed_simulation_and_tampering(self):
        result = ow.run_once(self.data, self.folder, self.plan, rehearsal=True)
        for m in ow.ORDER:
            self.assertEqual(result["scores"][m]["legacy"]["plans"]["all"]["both_correct"], 40)
            self.assertEqual(result["scores"][m]["extreme"]["sign"]["all"]["both_correct"], 6)
        ledger = ow.read(self.folder/"spending.jsonl")
        self.assertEqual(len(ledger), 736)
        self.assertEqual([v["model"] for v in ledger[::2]], list(ow.ORDER)*184)
        with self.assertRaises(ValueError):
            ow.verify(self.data, self.folder, self.plan)
        for file in ("authorization.json", "plan.json", "answers.jsonl", "spending.jsonl",
                     "complete.json", "summary.json", "session.json"):
            path = self.folder/file
            saved = path.read_bytes()
            path.write_bytes(saved+b" ")
            with self.subTest(file=file), self.assertRaises(ValueError):
                ow.verify(self.data, self.folder, self.plan, rehearsal=True)
            path.write_bytes(saved)
        (self.folder/"stopped.json").touch()
        with self.assertRaises(ValueError):
            ow.verify(self.data, self.folder, self.plan, rehearsal=True)

    def fake_launch(self, session):
        ow.write_once(self.root/"plan.json", self.plan)
        ow.write_once(self.root/"owner-approval.json", ow.approval(self.plan))
        with patch.object(ow, "live_environment"), patch.object(ow.pages, "prepare", return_value=self.data), \
                patch.object(ow.transport, "session", session), patch("builtins.print"):
            return ow.run_once(self.data, ow.RUN, self.plan, rehearsal=False, approved_commit=self.sha)

    def test_unavailable_before_any_attempt(self):
        @contextmanager
        def unavailable():
            raise RuntimeError("unavailable")
            yield

        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            self.fake_launch(unavailable)
        self.assertFalse(ow.RUN.exists())

    def test_close_failure_after_settlement(self):
        @contextmanager
        def closing():
            with ow.simulated(self.data) as original:
                def sample(*args, **kwargs):
                    seq = original(*args, **kwargs)
                    seq.sequence_id = "test-" + seq.sequence_id
                    return seq
                yield sample
            raise ow.transport.CloseUnconfirmed

        result = self.fake_launch(closing)
        self.assertEqual(ow.read(ow.RUN/"session.json"), [{"close": "unconfirmed"}])
        self.assertEqual(ow.verify(self.data, ow.RUN, self.plan), result)
        self.assertEqual(len(ow.read(ow.RUN/"answers.jsonl")), 368)
        with self.assertRaises(ValueError):
            ow.check_home(self.plan, self.sha, before=True)

    def test_early_close_failure_still_stops(self):
        @contextmanager
        def early():
            def sample(*args, **kwargs):
                raise ow.transport.CloseUnconfirmed
            yield sample

        with self.assertRaises(ow.transport.CloseUnconfirmed):
            self.fake_launch(early)
        self.assertTrue((ow.RUN/"stopped.json").is_file())
        self.assertTrue(ow.budget.Account(ow.RUN/"spending.jsonl").pending)
        self.assertFalse((ow.RUN/"complete.json").exists())

    def test_partial_on_disconnect(self):
        @contextmanager
        def broken(data):
            def fail(*args, **kwargs):
                raise TimeoutError
            yield fail

        with patch.object(ow, "simulated", broken), self.assertRaises(TimeoutError):
            ow.run_once(self.data, self.folder, self.plan, rehearsal=True)
        self.assertEqual(ow.read(self.folder/"stopped.json")[0]["error"], "TimeoutError")
        self.assertEqual(ow.budget.Account(self.folder/"spending.jsonl").pending["model"], "qwen")
        with self.assertRaises(FileExistsError):
            ow.run_once(self.data, self.folder, self.plan, rehearsal=True)

    def test_pair_stop_before_first_send(self):
        cost = sum(ow.budget.cost(m, 2, 6000) for m in ow.ORDER)
        with patch.object(ow.budget, "CAP", cost-1), self.assertRaises(ow.budget.BudgetStop):
            ow.run_once(self.data, self.folder, self.plan, rehearsal=True)
        self.assertFalse((self.folder/"spending.jsonl").exists())
        self.assertEqual(ow.read(self.folder/"stopped.json")[0]["reserved_or_spent"]["total"], 0)

    def test_answer_boundary(self):
        for m in ow.ORDER:
            tok = Toy()
            ids = ow.pages.mock_tokens(m, tok, "DECISION: DECLINE")
            self.assertEqual(ow.pages.public(m, tok, [7]+ids, "stop"), "DECISION: DECLINE")
            self.assertEqual(ow.pages.public(m, tok, ids, "length"), "")
            self.assertEqual(ow.pages.public(m, tok, [5], "stop"), "")
            self.assertEqual(ow.pages.public(m, tok, ids+ids, "stop"), "")
            if m == "qwen":
                self.assertEqual(ow.pages.public(m, tok, ids[:-1], "stop"), "DECISION: DECLINE")

    def test_bad_utf8_is_unreadable(self):
        tok = Toy()
        ids = ow.pages.mock_tokens("kimi", tok, "X")
        ids[ids.index(ord("X"))] = 255
        self.assertEqual(ow.pages.public("kimi", tok, ids, "stop"), "")
        ids = ow.pages.mock_tokens("qwen", tok, "DECISION: YES\ufffd")
        self.assertEqual(ow.pages.public("qwen", tok, ids, "stop"), "")

    def test_unknown_or_repeated_sequence(self):
        seen = set()
        ow.check_id("a", seen, False)
        for seq in ("a", "", "mock-x", 2, None):
            with self.assertRaises(ValueError):
                ow.check_id(seq, seen, False)

    def test_cli_requires_both_flags(self):
        path = Path(__file__).resolve().parents[1]
        for args in (["sample"], ["sample", "--live"], ["sample", "--approved-commit", self.sha],
                     ["freeze", "--live"], ["verify", "--approved-commit", self.sha]):
            result = subprocess.run([sys.executable, "-I", "-B", "scripts/exp125_open_weight.py", *args],
                                    cwd=path, capture_output=True)
            self.assertEqual(result.returncode, 2, args)
