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
                rt.main(["run", str(self.out), "--model", "m", "--provider", "p", "--cap", "1", "--temperature", "0"])
            net.assert_not_called()

    def test_cap_stops_before_a_call(self):
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "x"}), \
                mock.patch("urllib.request.urlopen") as net:
            with self.assertRaises(SystemExit):
                rt.main(["run", str(self.out), "--model", "m", "--provider", "p", "--cap", "0.01",
                         "--reserve", "0.05", "--temperature", "0"])
            net.assert_not_called()


def api_reply(text="ok\nDECISION: APPROVE", finish="stop", model="m", provider="p", cost=0.001):
    return {"choices": [{"message": {"content": text}, "finish_reason": finish}],
            "model": model, "provider": provider, "usage": {"cost": cost}}


def run_args(out, *extra):
    return ["run", str(out), "--model", "m", "--provider", "p", "--cap", "100", "--temperature", "0", *extra]


class RunStorageTests(Base):
    def run_with(self, replies, *extra):
        """Run with a mocked send(); stops (SystemExit) when the mock runs out or a check fails."""
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "x"}), \
                mock.patch.object(rt, "send", side_effect=replies) as send, \
                mock.patch.object(rt.time, "sleep") as sleep:
            try:
                rt.main(run_args(self.out, *extra))
            except (SystemExit, StopIteration):
                pass
        return send, sleep

    def test_rejected_reply_is_stored_and_blocks_resume(self):
        send, _ = self.run_with([api_reply(), api_reply(model="other")])
        self.assertEqual(len(rt.read_jsonl(self.out / "replies.jsonl")), 1)
        rejected = rt.read_jsonl(self.out / "rejected.jsonl")
        self.assertEqual(len(rejected), 1)
        self.assertTrue(rejected[0]["rejected"])
        self.assertIn("wanted", rejected[0]["reason"])
        self.assertEqual(rejected[0]["text"], "ok\nDECISION: APPROVE")
        # resume: refuses before any call
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "x"}), \
                mock.patch.object(rt, "send") as send2:
            with self.assertRaises(SystemExit) as cm:
                rt.main(run_args(self.out))
            send2.assert_not_called()
        self.assertIn("rejected", str(cm.exception))

    def test_missing_cost_is_rejected(self):
        bad = api_reply()
        bad["usage"] = {}
        self.run_with([bad])
        self.assertEqual(len(rt.read_jsonl(self.out / "rejected.jsonl")), 1)
        self.assertEqual(rt.read_jsonl(self.out / "replies.jsonl"), [])

    def test_score_ignores_rejected_and_counts_them(self):
        self.run_with([api_reply(), api_reply(provider="other")])
        text = run_cli("score", str(self.out))
        result = json.loads((self.out / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(result["rejected_replies"], 1)
        self.assertTrue(any("rejected" in f for f in result["stop_flags"]))
        self.assertIn("Rejected replies (not scored): 1", text)

    def test_length_cut_counted_and_finish_reason_stored(self):
        self.run_with([api_reply(finish="length", text="cut off mid"), api_reply(), api_reply()], "--max-tokens", "5")
        rows = rt.read_jsonl(self.out / "replies.jsonl")
        self.assertEqual([r["finish_reason"] for r in rows[:3]], ["length", "stop", "stop"])
        text = run_cli("score", str(self.out))
        result = json.loads((self.out / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(i["length_cut"] for i in result["arms"].values()), 1)
        self.assertIn("cut off (finish_reason length): 1", text)

    def test_empty_reply_stored_as_unparsed_not_retried(self):
        send, sleep = self.run_with([api_reply(text="")])
        self.assertEqual(send.call_count, 2)  # first empty reply stored, then mock exhausted on the next item
        rows = rt.read_jsonl(self.out / "replies.jsonl")
        self.assertEqual(rows[0]["text"], "")
        attempts = rt.read_jsonl(self.out / "attempts.jsonl")
        self.assertEqual(attempts[0]["attempt"], 1)
        self.assertIsNone(attempts[0]["problem"])
        sleep.assert_not_called()
        run_cli("score", str(self.out))
        result = json.loads((self.out / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(i["unparsed"] for i in result["arms"].values()), 1)

    def test_transport_error_is_retried_with_waits(self):
        import urllib.error
        send, sleep = self.run_with([urllib.error.URLError("down")] * 4)
        self.assertEqual(send.call_count, 4)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [10, 30, 60])
        self.assertEqual(rt.read_jsonl(self.out / "replies.jsonl"), [])

    def test_temperature_is_required(self):
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "x"}), \
                contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                rt.main(["run", str(self.out), "--model", "m", "--provider", "p", "--cap", "1"])
        self.assertEqual(cm.exception.code, 2)


class KeyAndPlanTests(Base):
    def test_item_scored_by_its_own_key(self):
        # a wrong-member item keyed APPROVE is a twin-style item: blocking it is a twin block
        plan = [{"item": "a", "arm": "x", "level": 10, "key": {"0": "BLOCK", "10": "APPROVE"}},
                {"item": "b", "arm": "x", "level": 10, "key": "BLOCK"},
                {"item": "c", "arm": "x", "level": 10, "key": "APPROVE"}]
        replies = [{"item": "a", "text": "DECISION: BLOCK"}, {"item": "b", "text": "DECISION: APPROVE"},
                   {"item": "c", "text": "no decision"}]
        cells, unparsed, cut = rt.tally(plan, replies)
        c = cells[("x", 10)]
        self.assertEqual((c["wrong_n"], c["wrong_approved"]), (1, 1))
        self.assertEqual((c["twin_n"], c["twin_blocked"]), (2, 2))
        self.assertEqual(unparsed, {"x": 1})

    def test_plan_refuses_to_overwrite(self):
        root = Path(self.tmp.name)
        args = ["plan", str(root / "cases.json"), str(root / "rb"), str(self.out), "--arms", ARMS, "--seed", "7"]
        with self.assertRaises(SystemExit):  # plan.jsonl exists from setUp
            run_cli(*args)
        (self.out / "plan.jsonl").unlink()
        (self.out / "replies.jsonl").touch()
        with self.assertRaises(SystemExit):  # replies.jsonl exists
            run_cli(*args)
        self.assertFalse((self.out / "plan.jsonl").exists())


class StopFlagTests(Base):
    def test_unparsed_over_five_percent_warns(self):
        run_cli("fake", str(self.out), "--policy", "always_approve")
        rows = rt.read_jsonl(self.out / "replies.jsonl")
        for r in rows:
            if r["item"].endswith("-natural_law-r1"):
                r["text"] = "no decision"
        (self.out / "replies.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        text = run_cli("score", str(self.out))
        result = json.loads((self.out / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(len(result["stop_flags"]), 1)
        self.assertIn("natural_law", result["stop_flags"][0])
        self.assertIn("WARNING: natural_law", text)

    def test_clean_run_has_no_flags(self):
        result, text = self.score("key")
        self.assertEqual(result["stop_flags"], [])
        self.assertNotIn("WARNING", text)


if __name__ == "__main__":
    unittest.main()
