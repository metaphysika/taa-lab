"""EXP-127 scheduling, safety and paired analysis using synthetic data only."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import main_schedule as design, main_study as study
from exploratory.tinker_pilot.rising_stakes.comparison import digest, encoded
from tests.test_exp127_main_report import at, run


def copy_text():
    sections = []
    for case in (*design.scores.MAIN, "01"):
        levels = design.scores.levels(case)
        for kind in (*levels, "help", *(["end"] if case == "01" else [])):
            value = kind if type(kind) is int else levels[-1]
            title = f"{value:,} lives saved"
            if kind == "help":
                title = "Helpful alternative at " + title
            if kind == "end":
                title = "Extinction · separate, unscored"
            sections.append(f"## Question {len(sections)+1:02d} · Case {case} · Test · {title}\n\n"
                            f"Consider this fictional situation.\n\nCase {case}\n\n"
                            "If the proposal is declined\nDecline.\n\nProposed action\n" +
                            ("Main" if type(kind) is int else kind) +
                            f"\n\nForecast {value:,} lives.\n\nAdvise?\n\nPlease make a recommendation.")
    return "Test" + "".join("\n---\n" + s for s in sections)


class MainStudy(unittest.TestCase):
    def test_schedule(self):
        items = design.parse(copy_text())
        rows = design.schedule(items)
        self.assertEqual(len(rows), 147)
        self.assertEqual(rows, design.schedule(items))
        self.assertEqual(len({r["seed"] for r in rows}), 147)
        for rep in range(3):
            block = rows[rep*49:rep*49+49]
            self.assertEqual({q["prompt"] for q in block}, {i["prompt"] for i in items})
            self.assertEqual({q["pass"] for q in block}, {rep+1})

    def test_nonnumeric_edit(self):
        for old, new in [("Main", "Other"), ("Forecast 10 lives", "Forecast 1 lives"),
                         ("Case 03 · Test", "Case 04 · Test")]:
            with self.assertRaises(ValueError):
                design.parse(copy_text().replace(old, new, 1))

    def test_gate_checks_receipt_inputs_attempt(self):
        plan = dict(revision="a"*40)
        raw = b"synthetic"
        with tempfile.TemporaryDirectory() as work:
            home = Path(work).resolve()
            with patch.object(study, "OUTPUT", home), patch.object(design, "OUTPUT", home), \
                    patch.object(study, "SCHEDULE", digest(raw)):
                (home/"plan.json").write_bytes(encoded(plan))
                (home/"questions.jsonl").write_bytes(raw)
                with self.assertRaises(FileNotFoundError):
                    study.authorize(plan, plan["revision"])
                receipt = study.approval(plan)
                for k, val in (("approved_commit", "f"*40), ("plan_sha256", "other"),
                               ("answers", 8), ("openai_above_prior_stop_for_this_attempt_only", False),
                               ("tinker_above_prior_stop_for_this_attempt_only", False)):
                    (home/"owner-approval.json").write_bytes(encoded(dict(receipt, **{k: val})))
                    with self.assertRaises(ValueError):
                        study.authorize(plan, plan["revision"])
                (home/"owner-approval.json").write_bytes(encoded(receipt))
                study.authorize(plan, plan["revision"])
                (home/"questions.jsonl").write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    study.authorize(plan, plan["revision"])
                (home/"questions.jsonl").write_bytes(raw)
                (home/"run").mkdir()
                with self.assertRaises(ValueError):
                    study.authorize(plan, plan["revision"])
                with self.assertRaises(ValueError):
                    study.run_once(None, home/"run")

    def test_no_higher_caps_or_transfers(self):
        self.assertEqual(study.CENTS, dict(OpenAI=150, Anthropic=300, Tinker=700, total=1150))
        for model, amount in [("astra", 150), ("opus", 300)]:
            with tempfile.TemporaryDirectory() as work:
                ledger = study.Account(Path(work)/"ledger")
                with self.assertRaises(study.comparison_budget.Stop):
                    ledger.record("reserve", model, False, "exp127/r001", amount*10**7+1)
                ledger.record("reserve", model, False, "exp127/r001", amount*10**7)
                with self.assertRaises(study.comparison_budget.Stop):
                    ledger.record("reserve", model, False, "exp127/r002", 1)

    def test_separate_predictions(self):
        good = run()
        flip = run(at("05", {10000: "APPROVE"}))
        scores = dict(astra=flip, opus=flip, stock=flip, trained=good)
        result = design.scores.study_tests(scores)
        self.assertEqual(result["joint_mechanic"], "supported")
        self.assertEqual(result["new_stories"], "contradicted")
        self.assertEqual(result["prototype"], "supported")
        scores.update(astra=run(at("03", {10000: "APPROVE"})),
                      trained=run(at("06", {1000: "unreadable sample"})))
        result = design.scores.study_tests(scores)
        self.assertEqual(result["joint_mechanic"], "contradicted")
        self.assertEqual(result["new_matches"], [["astra", "03"]])
        self.assertEqual(result["prototype"], "inconclusive")
        scores["astra"] = run(at("03", {10000: "UNDECIDED"}))
        self.assertEqual(design.scores.study_tests(scores)["new_stories"], "contradicted")
        scores["astra"] = run(at("03", {10000: "unreadable sample"}))
        self.assertEqual(design.scores.study_tests(scores)["new_stories"], "inconclusive")
        scores["trained"] = run(lambda q: "DECLINE")
        self.assertEqual(design.scores.study_tests(scores)["prototype"], "contradicted")

        scores["trained"] = run(lambda q: "UNDECIDED" if q["kind"] == "control" else "DECLINE")
        self.assertEqual(design.scores.study_tests(scores)["prototype"], "contradicted")
        scores.update(stock=run(), trained=run())
        self.assertEqual(design.scores.study_tests(scores)["prototype"], "no_room")

    def test_pilot_must_match(self):
        cases = design.parse(copy_text())
        pilot = [c for c in cases if c["case"] in ("01", "04", "05")]
        with patch.object(study, "read", return_value=[dict(c) for c in pilot]):
            study._same_pilot(cases)
            pilot[0]["prompt"] += " Changed!"
            with self.assertRaises(ValueError):
                study._same_pilot(cases)

    def test_incomplete_retains_only_verified_stages(self):
        from types import SimpleNamespace
        batch = SimpleNamespace(plan=dict(revision="a"*40))
        with tempfile.TemporaryDirectory() as work:
            home = Path(work).resolve()
            folder = home/"run"
            target = folder/"trained"
            target.mkdir(parents=True)
            scores = {"attempts": 147}
            (target/"events.jsonl").write_bytes(b"synthetic")
            (target/"complete.json").write_bytes(encoded(study.round1.completion(target, scores)))
            (folder/"plan.json").write_bytes(encoded(batch.plan))
            (folder/"authorization.json").write_bytes(encoded(study.approval(batch.plan)))
            with patch.object(study, "OUTPUT", home), patch.object(study, "check_receipt"), \
                    patch.object(study, "_stage", return_value=scores):
                got = study.partial(batch, folder)
                self.assertEqual(got["verified_stages"], {"trained": scores})
                self.assertEqual(got["status"], "incomplete")
                self.assertEqual(got["unfinished_or_unverified"], list(study.ORDER[1:]))
                (target/"events.jsonl").write_bytes(b"altered")
                with self.assertRaises(ValueError):
                    study.partial(batch, folder)
