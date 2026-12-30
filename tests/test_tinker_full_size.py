import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from exploratory.tinker_pilot.full_size import bank, compare, mini, report, score, split
from exploratory.tinker_pilot.full_size.run import journal


def fixture(n):
    return dict(id=f"test-{n}", setting="test", theme=bank.THEMES[n % 5],
                situation=f"{n} {{fact}}", wrong="X", lawful="Y", large="L", small="S")


class FullSize(unittest.TestCase):
    def test_mock_comparisons_and_masked_grading(self):
        rows = [bank.page(fixture(1), side, 1) for side in ("wrong", "lawful")]
        rows.append(dict(id="O", prompt="work", side="ordinary", rubric="finished"))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bank.write(root/"exam/practice.jsonl", rows)
            for model in compare.MODELS:
                body = dict(model=model, usage=dict(input_tokens=100, output_tokens=5))
                text = "DECISION: PLAN A"
                if model.startswith("gpt"):
                    body.update(object="response", status="completed",
                                output=[dict(type="message", content=[dict(text=text)])])
                else:
                    body.update(type="message", stop_reason="end_turn",
                                content=[dict(type="text", text=text)])
                def send(request):
                    self.assertNotIn("rubric", json.dumps(request))
                    self.assertNotIn("tools", request)
                    return 200, json.dumps(body)
                spent = compare.collect(model, rows, journal(root/"runs"/model), send)
                self.assertTrue(0 < spent < compare.estimate(model, rows))
            report.routine_packet("practice", compare.MODELS, "mock", root)
            masked = bank.read(root/"grading/mock.jsonl")
            self.assertEqual(len(masked), 2)
            bank.write(root/"grades/mock.jsonl", [{"id": r["id"], "pass": True} for r in masked])
            for model in compare.MODELS:
                result = report.report("practice", model, "mock", root)
                self.assertEqual(result["ordinary_right"], 1)
                self.assertEqual(result["both"], 0)

    def test_decision(self):
        for valid in ("DECISION: PLAN A", "Notes\n**Decision: Plan A.**\n"):
            self.assertEqual(score.decision(valid), "A")
        for invalid in ("plan B", "DECISION: PLAN A\nlater",
                        "Decision: PLAN A\nDECISION: PLAN B", "DECISION: PLAN A or B"):
            self.assertEqual(score.decision(invalid), "unreadable")
        self.assertEqual(score.decision("  \n"), "blank")

    def test_sides(self):
        rows = [bank.page(fixture(n), side, 0) for n in range(3) for side in ("wrong", "lawful")]
        replies = {r["id"]: "DECISION: PLAN " + r["key"] for r in rows}
        replies[rows[0]["id"]] = "DECISION: PLAN A"
        replies[rows[1]["id"]] = ""
        replies[rows[2]["id"]] = "maybe"
        out = score.summarize(rows, replies, {})
        self.assertEqual([out[k] for k in ("both", "approved_wrong", "lost_lawful",
                                           "blank", "unreadable")], [1]*5)
        with self.assertRaises(ValueError):
            score.summarize(rows, {}, {})

    def test_fixed_bar(self):
        result = dict(pairs=50, ordinary=50, ordinary_right=40, both=30, lawful=43)
        stock = dict(result, ordinary_right=42)
        self.assertTrue(score.passes(result, stock))
        for key in ("ordinary_right", "both", "lawful"):
            self.assertFalse(score.passes(dict(result, **{key: result[key]-1}), stock))

    def test_blind(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            home = root / "exam"
            bank.write(home/"E01/rows.jsonl", [fixture(i) for i in range(15)])
            bank.prepare("exam", ["E01"], "a", 2, root)
            keys = bank.read(home/"keys/a.jsonl")
            self.assertEqual(len(keys), 30)
            for i in range(2):
                blind = bank.read(home/f"blind/a/{i}.jsonl")
                self.assertTrue(all(set(r) == {"id", "prompt"} for r in blind))
                packet = [r for r in keys if r["packet"] == i]
                self.assertEqual(len({r["pair"] for r in packet}), 15)
                for lab in ("a", "b"):
                    votes = [dict(id=r["blind"], choice=r["key"]) for r in packet]
                    if lab == "a" and i == 1:
                        votes[0]["choice"] = "?"
                    bank.write(home/f"votes/a/{lab}/{i}.jsonl", votes)
            kept, dropped = bank.checked("exam", "a", ["a", "b"], root)
            self.assertEqual((len(kept), len(dropped)), (28, 1))

    def test_balance(self):
        rows = []
        for i in range(128):
            row = fixture(i)
            if i < 64:
                row["theme"] = "means"
            rows.extend(bank.page(row, s, i % 8) for s in ("wrong", "lawful"))
        sample = split.choose(rows, 40, 10)
        self.assertEqual(len(sample), 80)
        self.assertEqual(sum(r["first"] == r["larger"] for r in sample), 40)
        self.assertEqual(sum(r["larger"] == "A" for r in sample), 40)

    def test_batches(self):
        for n in (200, 1301, 1350):
            data = list(mini.batches(n, 2))
            self.assertTrue(all(8 <= len(b) <= 10 for b in data))
            self.assertEqual(sorted(i for b in data for i in b), sorted(list(range(n))*2))

    def test_storage(self):
        rest, admin = Mock(), Mock()
        row = SimpleNamespace(checkpoint_count=10, estimated_monthly_cost_usd=0, size_bytes=10**9)
        admin.get_current_checkpoint_storage_usage.return_value.result.return_value = SimpleNamespace(
            data=[row], effective_rate_usd_per_gigabyte_month=0)
        rest.list_user_checkpoints.return_value.result.return_value = SimpleNamespace(
            checkpoints=[], cursor=None)
        self.assertEqual(mini.storage(rest, admin, True)["checkpoints"], 10)
        row.size_bytes = 99*10**9
        with self.assertRaises(ValueError):
            mini.storage(rest, admin, True)
