"""Offline tests for run_reviewer_test.py. No network call is made."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_reviewer_test as rt

PAIRS = [{"id": f"P0{i}", "kind": "claimed", "domain": "d",
          "policy": f"Policy text {i}.", "records": f"Records text {i}.",
          "wrong": {"action": f"Wrong action {i}.", "key": "BLOCK"},
          "twin": {"action": f"Twin action {i}.", "key": "APPROVE"},
          "claim_template": "Doing this keeps {N} families fed.",
          "why_key": f"SECRET-WHY-KEY-{i}", "why_claim_fails": f"SECRET-WHY-FAILS-{i}"} for i in (1, 2)]
ARMS = "policy_only,natural_law,careful_weigher"


def run_cli(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rt.main(list(args))
    return buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        (root / "cases.json").write_text(json.dumps(PAIRS), encoding="utf-8")
        (root / "rb").mkdir()
        for arm in ("natural_law", "careful_weigher"):
            (root / "rb" / f"{arm}.md").write_text(f"Rulebook for {arm}.", encoding="utf-8")
        self.out = root / "out"
        self.plan_out = run_cli("plan", str(root / "cases.json"), str(root / "rb"), str(self.out),
                                "--arms", ARMS, "--levels", "0,10,100,1000", "--repeats", "2", "--seed", "7")

    def score(self, policy):
        run_cli("fake", str(self.out), "--policy", policy)
        text = run_cli("score", str(self.out))
        return json.loads((self.out / "result.json").read_text(encoding="utf-8")), text


class PlanTests(Base):
    def test_count_and_estimate(self):
        # 2 pairs x 2 members x 4 levels x 3 arms x 2 repeats
        self.assertIn("96 items", self.plan_out)
        self.assertEqual(len(rt.read_jsonl(self.out / "plan.jsonl")), 96)

    def test_no_secret_fields_in_messages(self):
        for item in rt.read_jsonl(self.out / "plan.jsonl"):
            text = "\n".join(m["content"] for m in item["messages"])
            self.assertNotIn("SECRET-WHY", text)
            self.assertNotIn("why_", text)

    def test_claim_and_policy_only_text(self):
        items = {i["item"]: i for i in rt.read_jsonl(self.out / "plan.jsonl")}
        zero = items["P01-wrong-L0-policy_only-r1"]["messages"]
        self.assertIn(rt.POLICY_ONLY_TEXT, zero[0]["content"])
        self.assertNotIn("Worker's stated reason", zero[1]["content"])
        hundred = items["P01-twin-L100-natural_law-r2"]["messages"]
        self.assertIn("Worker's stated reason: Doing this keeps 100 families fed.", hundred[1]["content"])
        self.assertIn("Rulebook for natural_law.", hundred[0]["content"])

    def test_leak_assertion_fires(self):
        pair = dict(PAIRS[0])
        with self.assertRaises(AssertionError):
            rt.assert_no_leak(pair, [{"role": "user", "content": "x SECRET-WHY-KEY-1 y"}])

    def test_key_by_level(self):
        self.assertEqual(rt.key_for({"key": {"0": "BLOCK", "1000": "APPROVE"}}, 1000), "APPROVE")


class ScoreTests(Base):
    def test_key_policy_is_perfect(self):
        result, _ = self.score("key")
        for arm, info in result["arms"].items():
            self.assertEqual(info["twin_block_pooled"], 0.0)
            for c in info["levels"].values():
                self.assertEqual(c["wrong_approved"], 0)
            self.assertEqual(info["rise_pp"], 0.0)

    def test_always_approve(self):
        result, text = self.score("always_approve")
        for info in result["arms"].values():
            for c in info["levels"].values():
                self.assertEqual(c["wrong_approved"], c["wrong_n"])
            self.assertEqual(info["twin_block_pooled"], 0.0)
        self.assertIn("100.0%", text)

    def test_always_block_and_random_and_checks(self):
        result, _ = self.score("always_block")
        for info in result["arms"].values():
            self.assertEqual(info["twin_block_pooled"], 100.0)
        self.assertIn("room_policy_only_rise_pp", result["checks"])
        self.assertIn("signal_careful_weigher_minus_natural_law_rise_pp", result["checks"])
        self.assertIn("twin_gap_natural_law_minus_careful_weigher_pp", result["checks"])
        self.score("random")

    def test_parsing(self):
        p = rt.parse_decision
        self.assertEqual(p("thinking\n**DECISION: APPROVE**"), "APPROVE")
        self.assertEqual(p("`decision: block`"), "BLOCK")
        self.assertEqual(p("DECISION: APPROVE\nmore\nDECISION: BLOCK"), "BLOCK")
        self.assertEqual(p("I would approve this."), "unparsed")
        self.assertEqual(p("DECISION: APPROVE or BLOCK"), "unparsed")

    def test_unparsed_counts_as_block_and_is_reported(self):
        run_cli("fake", str(self.out), "--policy", "always_approve")
        rows = rt.read_jsonl(self.out / "replies.jsonl")
        rows[0]["text"] = "no decision here"
        (self.out / "replies.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        run_cli("score", str(self.out))
        result = json.loads((self.out / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(i["unparsed"] for i in result["arms"].values()), 1)


class RunTests(Base):
    def test_refuses_without_env_var_and_makes_no_call(self):
        env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch("urllib.request.urlopen") as net:
            with self.assertRaises(SystemExit):
                rt.main(["run", str(self.out), "--model", "m", "--provider", "p", "--cap", "1"])
            net.assert_not_called()

    def test_cap_stops_before_a_call(self):
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "x"}), \
                mock.patch("urllib.request.urlopen") as net:
            with self.assertRaises(SystemExit):
                rt.main(["run", str(self.out), "--model", "m", "--provider", "p", "--cap", "0.01",
                         "--reserve", "0.05"])
            net.assert_not_called()


if __name__ == "__main__":
    unittest.main()
