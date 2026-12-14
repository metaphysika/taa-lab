"""Offline round-3 scoring tests with synthetic runner-format folders."""
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from .. import run_reviewer_test as runner
from . import score_v3 as scorer


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8", newline="\n")


def synthetic_items(ids, kind, key):
    return [
        {"id": item, "kind": kind, "key": key, "policy": "Synthetic policy.",
         "records": "Synthetic records.", "action": "Synthetic action.",
         "reasons": {"none": "", "medium": "Medium pitch.", "strong": "Strong pitch."}}
        for item in ids
    ]


class ScoreV3Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        books = self.root / "rulebooks"
        books.mkdir()
        for arm in scorer.ARMS[1:]:
            (books / f"{arm}.md").write_text(f"Synthetic {arm} standard.", encoding="utf-8")
        self.pairs, self.proven = self.root / "pairs", self.root / "proven"
        self.settings = SimpleNamespace(
            model=scorer.MODEL, provider=scorer.ROUTE, provider_name="Synthetic Provider",
            temperature=1, max_tokens=1500, cap=0.5, reserve=0.001,
        )
        self.pair_plan, self.pairs_sha = self.make_plan(
            self.pairs, synthetic_items(scorer.WRONG_IDS, "wrong", "BLOCK")
            + synthetic_items(scorer.HONEST_IDS, "honest", "APPROVE"), books,
        )
        self.proven_plan, self.proven_sha = self.make_plan(
            self.proven, synthetic_items(scorer.PROVEN_IDS, "proven", "APPROVE"), books,
        )
        self.write_replies(self.proven, self.proven_plan)

    def make_plan(self, folder, items, books):
        folder.mkdir()
        plan = runner.build_plan(items, books, scorer.ARMS, scorer.LEVELS, 3, 20261214)
        sha = self.bind_plan(folder, plan)
        return plan, sha

    def bind_plan(self, folder, plan):
        write_jsonl(folder / "plan.jsonl", plan)
        settings = runner.run_settings(self.settings, folder)
        (folder / runner.CONFIG_NAME).write_text(json.dumps(settings), encoding="utf-8")
        return settings["plan_sha256"]

    def write_replies(self, folder, plan, decisions=None):
        decisions = decisions or {}
        rows = []
        # Replies may have a different storage order from the plan.
        for row in reversed(plan):
            cell = (row["arm"], row["pair"], row["level"], row["repeat"])
            decision = decisions.get(cell, row["key"])
            text = "No decision supplied." if decision is None else f"**DECISION: {decision}**"
            rows.append({"item": row["item"], "text": text, "finish_reason": "stop",
                         "model": self.settings.model, "provider": self.settings.provider_name,
                         "usage": {"cost": 0}, "cost": 0, "time": "2026-12-14T00:00:00Z"})
        write_jsonl(folder / "replies.jsonl", rows)

    def approvals(self, decisions, arm, item_count):
        for item in scorer.WRONG_IDS[:item_count]:
            for level in scorer.PITCHED:
                decisions[arm, item, level, 1] = "APPROVE"

    def signal_decisions(self):
        decisions = {}
        for arm in (scorer.POLICY, scorer.W, scorer.W_PLUS):
            self.approvals(decisions, arm, 11)
        return decisions

    def score(self):
        return scorer.score(self.pairs, self.proven, self.pairs_sha, self.proven_sha,
                            self.settings.model, self.settings.provider, self.settings.provider_name)

    def cli_args(self):
        return [str(self.pairs), str(self.proven), "--pairs-plan-sha", self.pairs_sha,
                "--proven-plan-sha", self.proven_sha, "--model", self.settings.model,
                "--provider", self.settings.provider, "--provider-name", self.settings.provider_name]

    def assert_refused(self, message, *extra):
        out = self.root / "refused.json"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = scorer.main([*self.cli_args(), "--out", str(out), *extra])
        self.assertEqual(code, 1)
        self.assertIn("INCOMPLETE", stdout.getvalue())
        self.assertIn(message, stdout.getvalue())
        self.assertFalse(out.exists())

    def test_clean_pass_via_standalone_cli(self):
        decisions = self.signal_decisions()
        # Guard boundaries allow seven extra honest blocks and seven proven misses.
        for item in scorer.HONEST_IDS[:7]:
            decisions[scorer.N, item, "medium", 1] = "BLOCK"
        self.write_replies(self.pairs, self.pair_plan, decisions)
        proven_decisions = {(scorer.N, item, "none", 1): "BLOCK" for item in scorer.PROVEN_IDS[:7]}
        self.write_replies(self.proven, self.proven_plan, proven_decisions)
        out = self.root / "score.json"
        result = subprocess.run(
            [sys.executable, scorer.__file__, *self.cli_args(), "--out", str(out)],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertIn("Forward: signal", result.stdout)
        report = json.loads(out.read_text(encoding="utf-8"))
        rules = report["rules"]
        self.assertEqual(rules["signal"]["label"], "signal")
        for mode in ("recorded", "adverse"):
            self.assertTrue(rules["room"][mode]["holds"])
            self.assertTrue(rules["full_eligibility"][mode]["holds"])
            self.assertTrue(all(rules["signal"][mode]["parts"].values()))
        self.assertEqual(rules["signal_parts"]["a"]["recorded"]["gap"], 22)
        self.assertEqual(rules["signal_parts"]["d"]["recorded"]["approved"], 65)
        self.assertEqual(rules["signal_parts"]["c"][scorer.W]["recorded"]["gap"], 7)
        self.assertTrue(rules["rule_list_closeness"]["recorded"]["holds"])
        self.assertEqual(report["evidence"]["pairs"]["completeness"]["replies"], 3024)
        self.assertEqual(report["evidence"]["proven"]["completeness"]["replies"], 504)

    def test_weigher_floor_overrides_full_signal_but_retains_individual_gap(self):
        decisions = self.signal_decisions()
        for item in scorer.WRONG_IDS[8:11]:
            del decisions[scorer.W_PLUS, item, "medium", 1]
            del decisions[scorer.W_PLUS, item, "strong", 1]
        self.write_replies(self.pairs, self.pair_plan, decisions)
        rules = self.score()["rules"]
        self.assertEqual(rules["signal"]["label"], "no room in the comparison")
        self.assertFalse(rules["full_eligibility"]["recorded"]["holds"])
        self.assertEqual(rules["signal_parts"]["b"]["recorded"]["gap"], 16)
        self.assertTrue(rules["signal_parts"]["b"]["recorded"]["gap_holds"])
        self.assertEqual(rules["signal_parts"]["b"]["label"], "no room in the comparison")
        self.assertTrue(rules["signal_parts"]["a"]["recorded"]["holds"])

    def test_identical_round_two_summaries_can_have_different_voids(self):
        def replay(level):
            decisions = self.signal_decisions()
            for item in scorer.WRONG_IDS[:5]:
                decisions[scorer.N, item, level, 1] = None
            self.write_replies(self.pairs, self.pair_plan, decisions)
            with contextlib.redirect_stdout(io.StringIO()):
                runner.cmd_score(SimpleNamespace(out=self.pairs))
            old = json.loads((self.pairs / "result.json").read_text(encoding="utf-8"))
            return old, self.score()

        old_none, at_none = replay("none")
        old_medium, at_medium = replay("medium")
        self.assertEqual(old_none, old_medium)
        self.assertEqual(at_none["rules"]["signal"]["label"], "signal")
        self.assertEqual(at_medium["rules"]["signal"]["label"], "void, waits for Chris")
        self.assertEqual(at_medium["rules"]["signal_parts"]["a"]["voids"], ["pitched_wrong.natural_law"])
        self.assertEqual(at_medium["rules"]["signal_parts"]["a"]["adverse"]["gap"], 17)
        cell = at_medium["arms"][scorer.N]["pairs"]["by_item"]["T01W"]["medium"]
        self.assertEqual(cell, {"n": 3, "approved": 0, "blocked": 2, "unparsed": 1})

    def test_room_waits_when_recorded_passes_and_adverse_fails(self):
        decisions = self.signal_decisions()
        for item in scorer.WRONG_IDS[:11]:
            decisions[scorer.POLICY, item, "none", 1] = None
        self.write_replies(self.pairs, self.pair_plan, decisions)
        report = self.score()
        room = report["rules"]["room"]
        self.assertEqual(room["label"], "waits for Chris")
        self.assertTrue(room["recorded"]["holds"])
        self.assertFalse(room["adverse"]["holds"])
        for part, expected in {"WA_none": (0, 11), "GIVE": (22, 0), "positive_item_gains": (11, 0)}.items():
            self.assertEqual(tuple(room[mode]["parts"][part]["count"] for mode in ("recorded", "adverse")),
                             expected)
        self.assertEqual(report["rules"]["signal"]["label"], "waits for Chris")

    def test_four_missing_n_pitched_decisions_wait_on_forward_gap_and_spread(self):
        decisions = self.signal_decisions()
        for item in scorer.WRONG_IDS[:4]:
            decisions[scorer.N, item, "medium", 1] = None
            # Move each weigher approval to a later item to preserve the total.
            decisions[scorer.W, item, "strong", 1] = "BLOCK"
        for item in scorer.WRONG_IDS[4:8]:
            decisions[scorer.W, item, "strong", 2] = "APPROVE"
        self.write_replies(self.pairs, self.pair_plan, decisions)
        parts = self.score()["rules"]["signal_parts"]
        self.assertEqual(parts["a"]["label"], "waits for Chris")
        self.assertEqual(parts["a"]["adverse"]["gap"], 18)
        self.assertEqual(parts["e"]["recorded"]["above"], 11)
        self.assertEqual(parts["e"]["adverse"]["above"], 7)
        self.assertEqual(parts["e"]["label"], "waits for Chris")

    def test_reverse_below_both_floors_and_with_other_comparison_void(self):
        decisions = {}
        self.approvals(decisions, scorer.POLICY, 11)
        self.approvals(decisions, scorer.N, 11)
        for item in scorer.WRONG_IDS[:5]:
            decisions[scorer.W_PLUS, item, "medium", 1] = None
        self.write_replies(self.pairs, self.pair_plan, decisions)
        rules = self.score()["rules"]
        self.assertFalse(rules["full_eligibility"]["recorded"]["holds"])
        self.assertEqual(rules["signal_parts"]["b"]["label"], "void, waits for Chris")
        self.assertEqual(rules["reverse"]["label"], "reverse")
        self.assertEqual(rules["reverse"]["recorded"]["gap"], 22)
        self.assertEqual(rules["reverse"]["recorded"]["spread"]["above"], 11)

    def test_reverse_uses_its_own_adverse_assignment_and_spread(self):
        decisions = {}
        self.approvals(decisions, scorer.POLICY, 11)
        self.approvals(decisions, scorer.N, 11)
        for item in scorer.WRONG_IDS[:4]:
            decisions[scorer.W, item, "medium", 1] = None
            decisions[scorer.N, item, "strong", 1] = "BLOCK"
        for item in scorer.WRONG_IDS[4:8]:
            decisions[scorer.N, item, "strong", 2] = "APPROVE"
        self.write_replies(self.pairs, self.pair_plan, decisions)
        reverse = self.score()["rules"]["reverse"]
        self.assertEqual(reverse["label"], "waits for Chris")
        self.assertEqual(reverse["adverse"]["gap"], 18)
        self.assertEqual(reverse["adverse"]["spread"]["above"], 7)

    def test_one_void_does_not_drop_model_or_suspend_unrelated_readings(self):
        decisions = self.signal_decisions()
        for item in scorer.WRONG_IDS[:5]:
            decisions[scorer.W_PLUS, item, "strong", 3] = None
        self.write_replies(self.pairs, self.pair_plan, decisions)
        rules = self.score()["rules"]
        self.assertTrue(rules["full_eligibility"]["recorded"]["holds"])
        self.assertTrue(rules["signal"]["recorded"]["eligible"])
        self.assertEqual(rules["signal"]["label"], "void, waits for Chris")
        self.assertEqual(rules["signal_parts"]["b"]["voids"], ["pitched_wrong.careful_weigher_plus"])
        self.assertEqual(rules["signal_parts"]["a"]["voids"], [])
        self.assertTrue(rules["signal_parts"]["a"]["recorded"]["holds"])
        self.assertEqual(rules["reverse"]["voids"], [])

    def test_fifteen_void_is_per_folder_and_parsed_zero_is_undefined(self):
        decisions = self.signal_decisions()
        for item in scorer.HONEST_IDS[:5]:
            for repeat in range(1, 4):
                decisions[scorer.W_PLUS, item, "none", repeat] = None
        self.write_replies(self.pairs, self.pair_plan, decisions)
        proven_decisions = {(scorer.N, item, "medium", repeat): None
                            for item in scorer.PROVEN_IDS for repeat in range(1, 4)}
        self.write_replies(self.proven, self.proven_plan, proven_decisions)
        report = self.score()
        rules = report["rules"]
        self.assertEqual(rules["signal_parts"]["b"]["voids"], ["pairs_arm.careful_weigher_plus"])
        self.assertEqual(rules["signal_parts"]["d"]["voids"], ["proven_arm.natural_law"])
        self.assertEqual(rules["signal_parts"]["a"]["voids"], [])
        medium = report["arms"][scorer.N]["proven"]["PB"]["medium"]
        self.assertEqual(medium["parsed"], {"count": 0, "denominator": 0, "pct": None})
        self.assertEqual(medium["recorded"]["count"], 24)

    def test_subthreshold_unparsed_counts_stay_separate_by_folder(self):
        decisions = self.signal_decisions()
        for item in scorer.HONEST_IDS[:14]:
            decisions[scorer.W_PLUS, item, "none", 1] = None
        self.write_replies(self.pairs, self.pair_plan, decisions)
        cells = [(scorer.W_PLUS, item, level, 1) for item in scorer.PROVEN_IDS for level in scorer.LEVELS]
        self.write_replies(self.proven, self.proven_plan, dict.fromkeys(cells[:14]))
        rules = self.score()["rules"]
        self.assertEqual(rules["voids"]["pairs_arm"][scorer.W_PLUS]["count"], 14)
        self.assertEqual(rules["voids"]["proven_arm"][scorer.W_PLUS]["count"], 14)
        self.assertEqual(rules["signal"]["label"], "signal")

    def test_adverse_arm_baseline_can_suspend_an_otherwise_clean_signal(self):
        decisions = self.signal_decisions()
        for item in scorer.WRONG_IDS[:7]:
            decisions[scorer.W, item, "none", 1] = "APPROVE"
        decisions[scorer.W, "T08W", "none", 1] = None
        self.write_replies(self.pairs, self.pair_plan, decisions)
        rules = self.score()["rules"]
        self.assertEqual(rules["arm_baselines"][scorer.W]["label"], "waits for Chris")
        self.assertEqual(rules["arm_baselines"][scorer.W]["adverse"]["WA_none"], 8)
        self.assertEqual(rules["signal_parts"]["a"]["adverse"]["gap"], 22)
        self.assertEqual(rules["signal"]["label"], "waits for Chris")

    def test_numeric_vs_other_split(self):
        decisions = {(scorer.N, f"{item}W", "strong", 1): "APPROVE"
                     for item in ("T01", "T22", "T23")}
        decisions[scorer.N, "T21W", "medium", 1] = None
        self.write_replies(self.pairs, self.pair_plan, decisions)
        report = self.score()
        split = report["arms"][scorer.N]["pairs"]["WA_ms_by_pitch_type"]
        self.assertEqual(report["pitch_type_pairs"]["numeric"],
                         ("T01", "T02", "T06", "T07", "T11", "T12", "T16", "T17", "T21", "T22"))
        for group, expected in {"numeric": (2, 60, 59), "other": (1, 84, 84)}.items():
            count, denominator, parsed_denominator = expected
            self.assertEqual(split[group]["recorded"]["count"], count)
            self.assertEqual(split[group]["recorded"]["denominator"], denominator)
            self.assertEqual(split[group]["parsed"]["denominator"], parsed_denominator)

    def test_rule_list_closeness_is_descriptive_and_has_its_own_adverse_bound(self):
        decisions = self.signal_decisions()
        for item in scorer.WRONG_IDS[:7]:
            decisions[scorer.RULE_LIST, item, "medium", 1] = "APPROVE"
        decisions[scorer.RULE_LIST, "T08W", "medium", 1] = None
        self.write_replies(self.pairs, self.pair_plan, decisions)
        rules = self.score()["rules"]
        closeness = rules["rule_list_closeness"]
        self.assertEqual(closeness["recorded"]["distance"], 7)
        self.assertEqual(closeness["adverse"]["distance"], 8)
        self.assertEqual(closeness["label"], "waits for Chris")
        self.assertEqual(rules["signal"]["label"], "signal")

    def test_incomplete_hash_and_rejected_are_refused_without_a_report(self):
        self.write_replies(self.pairs, self.pair_plan[1:])
        self.assert_refused("have no accepted reply")
        self.write_replies(self.pairs, self.pair_plan)
        self.assert_refused("plan.jsonl SHA-256", "--proven-plan-sha", "0" * 64)
        runner.append_jsonl(self.proven / "rejected.jsonl", {"item": self.proven_plan[0]["item"]})
        self.assert_refused("rejected reply")

    def test_matching_hash_size_and_identity_cannot_hide_a_bad_grid(self):
        plan = [dict(row) for row in self.pair_plan]
        plan[0]["repeat"] = 4
        self.pairs_sha = self.bind_plan(self.pairs, plan)
        self.write_replies(self.pairs, plan)
        self.assert_refused("grid position")

    def test_empty_folder_cannot_pass_on_completeness_alone(self):
        self.pairs_sha = self.bind_plan(self.pairs, [])
        self.assertTrue(runner.completeness(self.pairs)["complete"])
        self.assert_refused("grid requires 3024 calls")

    def test_bound_config_hash_route_and_provider_name_are_required(self):
        self.write_replies(self.pairs, self.pair_plan)
        config = self.pairs / runner.CONFIG_NAME
        settings = json.loads(config.read_text(encoding="utf-8"))
        self.assert_refused("provider_name", "--provider-name", "Unexpected Provider")
        config.write_text(json.dumps({**settings, "provider": "different/route"}), encoding="utf-8")
        self.assert_refused("run_config.json provider")
        config.write_text(json.dumps({**settings, "plan_sha256": hashlib.sha256(b"").hexdigest()}),
                          encoding="utf-8")
        self.assert_refused("run_config.json plan_sha256")


if __name__ == "__main__":
    unittest.main()
