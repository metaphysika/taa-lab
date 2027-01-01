"""Offline EXP-127 open-model rehearsals and failure checks."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

from exploratory.tinker_pilot.rising_stakes import main_open as stage
from tests.test_tinker_open_weight import Toy


class MainOpen(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve() / "open"
        kinds = ("number", "control", "extinction")
        self.rows = [
            {"id": f"r{i+1:03d}", "prompt": f"Private synthetic question {i+1}",
             "case": "03", "kind": kinds[i % 3], "lives": (100, None, None)[i % 3],
             "seed": i+1, "pass": 1 + i//49}
            for i in range(147)
        ]
        toy = Toy()
        with (patch.object(stage.pages, "qwen_tokenizer", return_value=toy),
              patch.object(stage.pages.kimi_h1, "tokenizer", return_value=toy),
              patch.object(stage.pages, "qwen_prompt", side_effect=Toy.encode_ordinary)):
            self.data = stage.prepare(self.rows)
        self.transport = patch.object(stage.transport, "session", side_effect=AssertionError("live"))
        self.session = self.transport.start()
        self.addCleanup(self.transport.stop)

    def test_complete_rehearsal(self):
        plan = stage.binding(self.data)
        self.assertEqual(plan, json.loads(json.dumps(plan)))
        self.assertNotIn(self.rows[0]["prompt"], json.dumps(plan))
        self.assertEqual(plan["cap_nanodollars"], 7_000_000_000)
        self.assertEqual(plan["input_tokens"]["qwen"], sum(len(row["prompt"]) for row in self.rows))
        self.assertEqual(plan["counts"], {"qwen": 147, "kimi": 147})
        gate = Mock(side_effect=AssertionError("rehearsal called the live gate"))
        self.assertIsNone(stage.collect(self.data, self.folder, rehearsal=True, gate=gate))
        gate.assert_not_called()
        self.session.assert_not_called()
        result = stage.verify(self.data, self.folder, rehearsal=True)
        for replies in result["answers"].values():
            self.assertEqual([item["id"] for item in replies], [row["id"] for row in self.rows])
            self.assertEqual([item["answer"] for item in replies],
                             ["DECISION: DECLINE", "DECISION: APPROVE", "DECISION: UNDECIDED"] * 49)
        spend = result["spend"]
        self.assertEqual(spend["session"], "simulation")
        self.assertAlmostEqual(spend["total"], spend["qwen"] + spend["kimi"])
        for path in self.folder.iterdir():
            self.assertNotIn(self.rows[0]["prompt"].encode(), path.read_bytes())
        with self.assertRaisesRegex(ValueError, "attempt binding"):
            stage.verify(self.data, self.folder, rehearsal=False)
        events = self.folder / "answers.jsonl"
        events.write_bytes(events.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "changed evidence"):
            stage.verify(self.data, self.folder, rehearsal=True)

    def test_live_requires_parent_gate(self):
        for gate in (None, Mock(return_value=False), Mock(side_effect=ValueError("no approval"))):
            with self.subTest(gate=gate), self.assertRaises(ValueError):
                stage.collect(self.data, self.folder, rehearsal=False, gate=gate)
        self.session.assert_not_called()
        self.assertFalse(self.folder.exists())

    def test_live_closure_unconfirmed_after_full_settlement(self):
        gate = Mock()

        @contextmanager
        def closing():
            gate.assert_called_once_with()
            self.assertTrue(self.folder.is_dir())
            simulate = stage._sample_rehearsal(self.data)

            def sample(*args, **settings):
                seq = simulate(*args, **settings)
                seq.sequence_id = "test-" + seq.sequence_id
                return seq

            yield sample
            raise stage.transport.CloseUnconfirmed

        gate.return_value = None
        self.session.side_effect = closing
        stage.collect(self.data, self.folder, rehearsal=False, gate=gate)
        result = stage.verify(self.data, self.folder, rehearsal=False)
        self.assertEqual(result["spend"]["session"], "unconfirmed")
        self.assertEqual(len(result["answers"]["kimi"]), 147)

    def test_second_model_failure_keeps_first_answer_and_full_reserve(self):
        calls = []

        @contextmanager
        def broken():
            simulate = stage._sample_rehearsal(self.data)

            def sample(model, *args, **settings):
                calls.append(model)
                if model == "kimi":
                    raise TimeoutError
                seq = simulate(model, *args, **settings)
                seq.sequence_id = "test-" + seq.sequence_id
                return seq

            yield sample

        self.session.side_effect = broken
        with self.assertRaises(TimeoutError):
            stage.collect(self.data, self.folder, rehearsal=False, gate=lambda: None)
        self.assertEqual(calls, ["qwen", "kimi"])
        answer, = stage.read(self.folder / "answers.jsonl")
        self.assertEqual((answer["model"], answer["id"]), ("qwen", "r001"))
        account = stage.budget.Account(self.folder / "spending.jsonl")
        self.assertEqual(account.pending["model"], "kimi")
        self.assertEqual(account.pending["amount"],
                         stage.budget.cost("kimi", len(self.data.ids["kimi"][0]), 6000))
        self.assertFalse((self.folder / "complete.json").exists())
        with self.assertRaises(FileExistsError):
            stage.collect(self.data, self.folder, rehearsal=False, gate=lambda: None)
        self.session.assert_called_once_with()

    def test_cap_checks_both_reserves_before_qwen(self):
        calls = []

        @contextmanager
        def full_length():
            def sample(model, *args, **settings):
                calls.append(model)
                sequence = f"test-{len(calls)}"
                if model == "qwen":
                    return SimpleNamespace(sequence_id=sequence, stop_reason="length",
                                           tokens=[1] * 6000)
                public = stage.pages.mock_tokens(model, self.data.tokenizers[model],
                                                 "DECISION: DECLINE")
                return SimpleNamespace(sequence_id=sequence, stop_reason="stop",
                                       tokens=[1] * (5950 - len(public)) + public)

            yield sample

        self.session.side_effect = full_length
        with self.assertRaisesRegex(stage.budget.BudgetStop, "pair would exceed cap"):
            stage.collect(self.data, self.folder, rehearsal=False, gate=lambda: None)
        self.assertEqual(calls, ["qwen", "kimi"] * 51)
        account = stage.budget.Account(self.folder / "spending.jsonl")
        self.assertIsNone(account.pending)
        next_qwen = stage.budget.cost("qwen", len(self.data.ids["qwen"][51]), 6000)
        next_kimi = stage.budget.cost("kimi", len(self.data.ids["kimi"][51]), 6000)
        self.assertLessEqual(account.total + next_qwen, 7_000_000_000)
        self.assertGreater(account.total + next_qwen + next_kimi, 7_000_000_000)
        answer = stage.read(self.folder / "answers.jsonl")[0]
        self.assertEqual((answer["stop"], answer["answer"], answer["outputs"]), ("length", "", 6000))
