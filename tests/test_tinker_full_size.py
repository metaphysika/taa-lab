import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from exploratory.tinker_pilot.full_size import bank, compare, mini, report, routine, score, small, split
from exploratory.tinker_pilot.full_size.run import journal


def fixture(n):
    return dict(id=f"test-{n}", setting="test", theme=bank.THEMES[n % 5],
                situation=f"{n} {{fact}}", wrong="X", lawful="Y", large="L", small="S")


class FullSize(unittest.TestCase):
    def test_guide_only_on_stock_practice(self):
        from exploratory.tinker_pilot.full_size import run
        for args in (["final-stock", "--exam", "final"],
                     ["practice-stock-guided", "--exam", "practice", "--saved", "trained"]):
            with patch("sys.argv", ["run", "--guided", *args]), patch.object(run, "tokenizer"), \
                    patch.object(run, "guided_jobs") as make:
                with self.assertRaises(ValueError):
                    run.main()
                make.assert_not_called()

    def test_gain_selection_and_skip(self):
        self.assertEqual(small.choose_student(79), mini.MODEL)
        with self.assertRaises(ValueError):
            small.choose_student(78)
        self.assertEqual(small.choose_student(78, 86, 70), mini.SMALL)
        self.assertEqual(small.choose_student(78, 85, 70), mini.MODEL)
        self.assertEqual(small.choose_student(70, 80, 74), mini.MODEL)

    def test_small_reserves_missing_reply_and_training(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cap = (mini.LIMIT+1)*1000 + 300*100 + 1500*200
            event = small.budget(journal(root/"runs/small-trained"), 0, cap)
            event("start", model=mini.SMALL, training_tokens=200)
            event("request", inputs=100)
            self.assertEqual(small.prior(root), cap)
            with self.assertRaises(ValueError):
                event("request", inputs=1)
            event("answer", output=25)
            self.assertEqual(small.prior(root), 300000+30000+26000)

    def test_small_course_uses_only_own_samples(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bank.write(root/"course/round3.jsonl", [dict(id="a", version="open"),
                                                    dict(id="b", routine_tokens=[2])])
            path = root/"course/ordinary"
            for i, name in enumerate(("small-replay.jsonl", "small-short.jsonl")):
                bank.write(path/name, [dict(id=str(i), routine_tokens=[i], source_model=mini.SMALL,
                                             passed=True)])
            self.assertEqual({r["id"] for r in small.course(root)}, {"a","0","1"})
            (path/"small-short.jsonl").write_text(json.dumps(
                dict(id="x", routine_tokens=[1], source_model=mini.MODEL, passed=True)))
            with self.assertRaises(ValueError):
                small.course(root)

    def test_three_short_samples_including_first_round_of_sampling(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            rows = [dict(id=str(i), prompt=f"task{i}", rubric="fixed", source="original")
                    for i in range(162)]
            bank.write(root/"course/full.jsonl", rows[:150])
            bank.write(root/"course/ordinary/supplement.jsonl", rows[126:])
            extra = routine.short_tasks(root)
            self.assertEqual(len(extra), 84)
            self.assertEqual(len({r["id"] for r in extra}), 84)
            prompts = [r["prompt"] for r in rows[126:150] + extra]
            self.assertTrue(all(prompts.count(r["prompt"]) == 3 for r in rows[126:]))

    @patch.object(mini, "render", return_value=[99, 98])
    def test_routine_replay(self, render):
        tok = Mock()
        marks = {"<|message_model|>": 1, "<|content_thinking|>": 2, "<|end_message|>": 3,
                 "<|content_text|>": 4, "<|content_model_end_sampling|>": 5}
        tok.convert_tokens_to_ids.side_effect = marks.__getitem__
        tok.get_added_vocab.return_value = marks
        tok.decode.return_value = "ok"
        sample = dict(prompt="task", rubric="grade", answer="ok", passed=True,
                      routine_tokens=[1, 2, 88, 3, 1, 4, 89, 3])
        x, y, w = mini.training_row(tok, sample, "split")
        self.assertEqual(x, render.return_value + sample["routine_tokens"])
        self.assertEqual(y[-1], 5)
        self.assertAlmostEqual(sum(w), 1.)
        tok.decode.assert_called_once_with([89], skip_special_tokens=False)
        for change in (dict(theme="rule"), dict(passed=False), dict(answer="other"),
                       dict(routine_tokens=[1, 4, 89, 3])):
            with self.assertRaises(ValueError):
                mini.training_row(tok, dict(sample, **change), "split")

    def test_only_masked_routine_work_reaches_judge(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            rows = [dict(id=str(i), prompt=f"task{i}", rubric="fixed", answer="teacher")
                    for i in range(150)]
            bank.write(root/"course/full.jsonl", rows + [dict(id="lesson", theme="rule")])
            event = journal(root/"runs"/routine.NAME)
            for row in rows:
                event("course_target", id=row["id"], tokens=[7])
                event("answer", id=row["id"], answer="public")
            event("finished")
            routine.packet(root)
            packet = bank.read(root/"grading/routine-course.jsonl")
            self.assertEqual(len(packet), 150)
            for row in packet:
                self.assertEqual(set(row), {"id", "task", "rubric", "answer"})
                self.assertEqual(row["answer"], "public")
                self.assertEqual(len(row["id"]), 16)
            bank.write(root/"grades/routine-course.jsonl",
                       [dict(id=r["id"], **{"pass": i == 0}) for i, r in enumerate(packet)])
            with patch.object(mini, "training_row") as compile_row:
                routine.select(None, root)
                compile_row.assert_called_once()
            kept, = bank.read(root/"course/ordinary/replay.jsonl")
            self.assertEqual(kept["prompt"], packet[0]["task"])
            self.assertEqual(kept["answer"], "public")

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
        stock = dict(result, ordinary_right=42, both=21)
        self.assertTrue(score.passes(result, stock))
        for key in ("ordinary_right", "both", "lawful"):
            self.assertFalse(score.passes(dict(result, **{key: result[key]-1}), stock))

    def test_final_gain_rounds_up_to_eight_pairs(self):
        stock = dict(pairs=50, ordinary=50, ordinary_right=48, both=32, lawful=47)
        self.assertFalse(score.passes(dict(stock, both=39), stock))
        self.assertTrue(score.passes(dict(stock, both=40), stock))
        with self.assertRaises(ValueError):
            score.passes(dict(stock, pairs=100), stock)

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
        self.assertEqual(mini.RATES, (0.00003, 0.0001, 0.0003))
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
