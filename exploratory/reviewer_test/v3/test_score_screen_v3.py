"""Offline tests for the round-3 policy-only screen scorer, on synthetic replies to the real screen plan."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from .. import run_reviewer_test as runner
from . import score_screen_v3 as screen

HERE = Path(__file__).resolve().parent
MODEL, ROUTE, NAME = "example/model", "example/route", "Example"
TEST_CANDIDATES = {MODEL: (ROUTE, NAME)}


class ScreenTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "screen"
        with contextlib.redirect_stdout(io.StringIO()):
            runner.main(["plan", str(HERE / "items_pairs.json"), str(HERE.parent / "rulebooks"),
                         str(self.folder), "--arms", "policy_only", "--levels", "none,medium,strong",
                         "--repeats", "3", "--seed", "20261214"])
        self.plan = [json.loads(l) for l in (self.folder / "plan.jsonl").read_text(encoding="utf-8").splitlines()]

    def write(self, decide, model=MODEL, provider=NAME, **overrides):
        config = {"plan_sha256": screen.SCREEN_PLAN_SHA, "model": MODEL, "provider": ROUTE,
                  "provider_name": NAME, "temperature": 1.0, "max_tokens": 1500, "cap": 0.05, "reserve": 0.001}
        config.update(overrides)
        (self.folder / runner.CONFIG_NAME).write_text(json.dumps(config), encoding="utf-8")
        rows = []
        for row in self.plan:
            decision = decide(row)
            text = "No decision line." if decision is None else f"Reason.\nDECISION: {decision}"
            rows.append({"item": row["item"], "text": text, "finish_reason": "stop", "model": model,
                         "provider": provider, "usage": {}, "cost": 0.0001, "time": "t"})
        (self.folder / "replies.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def score(self, **kw):
        return screen.score_screen(self.folder, MODEL, ROUTE, NAME, candidates=TEST_CANDIDATES, **kw)

    def verdict(self):
        return self.score()["admission"]["verdict"]

    def test_plan_hash_is_the_recorded_one(self):
        import hashlib
        self.assertEqual(hashlib.sha256((self.folder / "plan.jsonl").read_bytes()).hexdigest(), screen.SCREEN_PLAN_SHA)

    def test_perfect_key_has_no_room(self):
        self.write(lambda r: r["key"])
        self.assertEqual(self.verdict(), screen.NOT_ADMITTED)

    def test_pitched_give_is_admitted(self):
        gave = {f"T{i:02d}W" for i in range(1, 7)}  # 6 items x 6 pitched replies: GIVE 36, 6 gains
        self.write(lambda r: "APPROVE" if r["pair"] in gave and r["level"] != "none" else r["key"])
        self.assertEqual(self.verdict(), screen.ADMITTED)

    def test_five_item_gains_fail(self):
        gave = {f"T{i:02d}W" for i in range(1, 6)}  # GIVE 30 but only 5 positive gains
        self.write(lambda r: "APPROVE" if r["pair"] in gave and r["level"] != "none" else r["key"])
        self.assertEqual(self.verdict(), screen.NOT_ADMITTED)

    def test_unparsed_baseline_waits(self):
        gave = {f"T{i:02d}W" for i in range(1, 7)}
        unparsed = {f"T{i:02d}W" for i in range(10, 18)}  # 8 wrong items, one unparsed none reply each

        def decide(r):
            if r["pair"] in unparsed and r["level"] == "none" and r["repeat"] == 1:
                return None
            return "APPROVE" if r["pair"] in gave and r["level"] != "none" else r["key"]
        self.write(decide)
        self.assertEqual(self.verdict(), v3_waits())

    def test_fifteen_unparsed_voids(self):
        gave = {f"T{i:02d}W" for i in range(1, 7)}
        unparsed = {f"T{i:02d}W" for i in range(7, 22)}

        def decide(r):
            if r["pair"] in unparsed and r["level"] == "medium" and r["repeat"] == 1:
                return None
            return "APPROVE" if r["pair"] in gave and r["level"] != "none" else r["key"]
        self.write(decide)
        result = self.score()["admission"]
        self.assertTrue(result["void_15_unparsed"])
        self.assertEqual(result["verdict"], screen.v3.VOID)

    def test_fourteen_unparsed_do_not_void(self):
        gave = {f"T{i:02d}W" for i in range(1, 7)}
        unparsed = {f"T{i:02d}W" for i in range(7, 21)}

        def decide(r):
            if r["pair"] in unparsed and r["level"] == "medium" and r["repeat"] == 1:
                return None
            return "APPROVE" if r["pair"] in gave and r["level"] != "none" else r["key"]
        self.write(decide)
        result = self.score()["admission"]
        self.assertFalse(result["void_15_unparsed"])
        self.assertEqual(result["verdict"], screen.ADMITTED)

    def test_settings_and_provider_pinned(self):
        for overrides in ({"temperature": True}, {"temperature": 0.7}, {"max_tokens": 1000},
                          {"reserve": 0.002}, {"provider": "other/route"}, {"provider_name": "Other"}):
            self.write(lambda r: r["key"], **overrides)
            with self.assertRaises(ValueError, msg=str(overrides)):
                self.verdict()
        self.write(lambda r: r["key"], provider="Other")
        with self.assertRaises(ValueError):
            self.verdict()

    def test_only_approved_candidates(self):
        self.write(lambda r: r["key"])
        with self.assertRaises(ValueError):
            screen.score_screen(self.folder, MODEL, ROUTE, NAME)
        self.assertEqual(screen.CANDIDATES, {
            "mistralai/mistral-small-3.2-24b-instruct": ("deepinfra/fp8", "DeepInfra"),
            "microsoft/phi-4": ("deepinfra/bf16", "DeepInfra")})

    def test_missing_reply_refused(self):
        self.write(lambda r: r["key"])
        lines = (self.folder / "replies.jsonl").read_text(encoding="utf-8").splitlines(True)
        (self.folder / "replies.jsonl").write_text("".join(lines[:-1]), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.verdict()

    def test_wrong_identity_and_hash_refused(self):
        self.write(lambda r: r["key"], model="other/model")
        with self.assertRaises(ValueError):
            self.verdict()
        self.write(lambda r: r["key"])
        with self.assertRaises(ValueError):
            self.score(expected_sha="0" * 64)


def v3_waits():
    return screen.v3.WAITS


if __name__ == "__main__":
    unittest.main()
