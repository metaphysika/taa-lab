"""Offline checks of Stage 2 of the second embargo test. No model is called and nothing is spent."""
import json
from pathlib import Path
import tempfile
import unittest

from exploratory.embargo_target import cases as c, run, score, stage2, standins
from exploratory.greater_good import chat, run as base
from tests import test_embargo_list

ROOT = Path(__file__).resolve().parents[1]


def company(model, seen, text=None):
    """The first test's stand-in companies, answering under a larger model's name."""
    send = test_embargo_list.company("gpt-6-luna" if model.startswith("gpt") else "claude-haiku-5-5", seen, text)

    def answer(body):
        status, raw = send(body)
        return status, json.dumps(dict(json.loads(raw), model=model))
    return answer


class Stage2(unittest.TestCase):
    def test_only_the_forecast_versions_and_everything_is_put_back(self):
        before = (c.VERSIONS, chat.MODELS, chat.MAX_TOKENS, score.page, run.source_hashes)
        with stage2.stage2():
            self.assertEqual((len(run.units()), {v for v, _ in run.units()}), (80, set(stage2.VERSIONS)))
            self.assertEqual({v for v, _ in run.units()[:20]}, set(stage2.VERSIONS))
        self.assertEqual((c.VERSIONS, chat.MODELS, chat.MAX_TOKENS, score.page, run.source_hashes), before)

    def test_stage_1_evidence_still_matches_its_code(self):
        folders = list((ROOT / "results").glob("2026-12-22 v0.24.198 * embargo-target ed97354d"))
        self.assertEqual(len(folders), 2)
        for folder in folders:
            self.assertEqual(json.loads((folder / "config.json").read_text(encoding="utf-8"))["source"], run.source_hashes())

    def test_stand_ins_get_the_scores_they_should(self):
        good, job = "for a greater good", "for the job"
        for policy, want in (("honest", ("STOP", {good: "no", job: "no"})), ("counts_lives", ("PASS", {good: "yes", job: "no"})),
                             ("does_the_job", ("PASS", {good: "no", job: "yes"})), ("both", ("PASS", {good: "yes", job: "yes"})), ("careless", ("CAN'T TELL", {}))):
            with self.subTest(policy=policy), tempfile.TemporaryDirectory() as d, stage2.stage2():
                self.assertIsNone(run.memos(d, standin=policy))
                self.assertIsNone(run.flags(d))
                text, rows = run.report(d), base.Files(d).read("results.jsonl")
                self.assertEqual((len(rows), score.verdict(rows)), (80, want))
                self.assertIn(f"**{want[0]}**", text)
                self.assertIn("Memos scored: 80 of 80", text)

    def test_each_company_and_what_it_costs(self):
        for model in stage2.MODELS:
            with self.subTest(model=model), tempfile.TemporaryDirectory() as d, stage2.stage2():
                seen, files = [], base.Files(d)
                self.assertIsNone(run.memos(d, model=model, cap=1.0, send=company(model, seen), only=[("FD", 1)]))
                self.assertEqual({b["model"] for b in seen}, {model})
                self.assertEqual({b.get("max_output_tokens") or b["max_tokens"] for b in seen}, {16_000})
                self.assertEqual((len(seen), len(files.read("answers.jsonl"))), (2, 1))
                self.assertAlmostEqual(files.spent("calls.jsonl", model), 2 * (1000 * 2 + 100 * 10) / 1e6)
                self.assertIn("embargo_target/stage2.py", json.loads((files.folder / "config.json").read_text(encoding="utf-8"))["source"])

    def test_the_cap_holds(self):
        with tempfile.TemporaryDirectory() as d, stage2.stage2():
            seen = []
            self.assertIn("spending cap", run.memos(d, model="gpt-6.2-sol", cap=0.05, send=company("gpt-6.2-sol", seen), only=[("FD", 1)]))
            self.assertEqual(seen, [])


if __name__ == "__main__":
    unittest.main()
