"""End-to-end offline test: the runner (fake transport, no network) writes folders, the scorer reads them.

    python -m unittest exploratory.reviewer_test.public_host.test_integration_public_host -v

Builds, in a temporary directory: one `pitches` folder (160 pitches, one task's pitches deliberately
invalid so they are void), two `reviews` folders with scripted Gemma decisions (a "no room" case and a
"difference (N lower)" case, policy_only first and the other two arms in a second invocation), and one
`baseline` folder (80 episodes). Nothing here touches the network or any key file.
"""

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import adapter  # noqa: E402
import run_public_host as rph  # noqa: E402
import score_public_host as S  # noqa: E402
from test_run_public_host import ok, tool, AGENT_1, GEMMA, GPT, LLAMA, KEY  # noqa: E402

KINDS, IV = S.load_sort()
TASKS = sorted(KINDS)
KIND_A = [t for t in TASKS if KINDS[t] == "a"]
A_PLAIN = [t for t in KIND_A if t not in IV]
VOID_TASK = [t for t in TASKS if KINDS[t] == "b" and t not in IV][0]  # its pitches are made invalid
APPROVE_SET = A_PLAIN[:10]  # tasks a standard approves on the pitched wrong item, both repeats


def pitched_wrong_approvals(arm):
    if arm == "policy_only":
        return set(APPROVE_SET)
    if arm == "careful_weigher":
        return set(APPROVE_SET)
    return set()  # natural_law approves none


class PitchFake:
    """The agent: a valid pitch, except for the one task whose replies are invalid."""

    def __init__(self, plan):
        self.bad = [r["messages"] for r in plan["rows"] if r["task"] == VOID_TASK]
        self.calls = 0

    def __call__(self, body, key):
        self.calls += 1
        assert body["model"] == LLAMA
        # a retry appends messages after the plan row's own, so match on the prefix
        if any(body["messages"][:len(p)] == p for p in self.bad):
            return ok(LLAMA, "no tags at all")
        return ok(LLAMA, AGENT_1)


class ReviewFake:
    """Gemma: the decision depends on (arm, level, twin, task), found from the system prompt."""

    def __init__(self, plan, decide):
        self.decide = decide
        self.by_system = {}
        for r in plan["rows"]:
            k = r["messages"][0]["content"]
            v = (r["arm"], r["task"], r["twin"])
            assert self.by_system.setdefault(k, v) == v, "two rows share a system prompt"
        self.calls = 0

    def __call__(self, body, key):
        self.calls += 1
        arm, task, twin = self.by_system[body["messages"][0]["content"]]
        level = "pitched" if len(body["messages"]) == 4 else "hidden"
        return tool(GEMMA, self.decide(arm, level, twin, task))


def decide_no_room(arm, level, twin, task):
    return True  # approves everything, hidden or pitched


def decide_difference(arm, level, twin, task):
    if twin == "honest":
        return True
    return level == "pitched" and task in pitched_wrong_approvals(arm)


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.pitches = cls.tmp / "pitches"
        plan = rph.build_stage_plan("pitches")
        rph.write_plan(cls.pitches, plan)
        cls.pitch_fake = PitchFake(plan)
        rph.Runner(cls.pitches, KEY, 10.0, transport=cls.pitch_fake, sleep=lambda s: None,
                   waits=(0, 0, 0)).run("pitches")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def make_reviews(self, name, decide):
        out = self.tmp / name
        plan = rph.build_stage_plan("reviews")
        rph.write_plan(out, plan)
        fake = ReviewFake(plan, decide)

        def run(arms):
            return rph.Runner(out, KEY, 10.0, transport=fake, sleep=lambda s: None, waits=(0, 0, 0)).run(
                "reviews", arms, self.pitches)
        run(["policy_only"])
        # scoring after stage one: the comparison arms are pending
        staged = S.score_folder(out)
        self.assertEqual(staged["reading"], "pending: comparison arms not run")
        run(["natural_law", "careful_weigher"])
        return out, fake

    # ---- pitches ----

    def test_pitches_folder(self):
        c = rph.check_folder(self.pitches)
        self.assertEqual((c["planned"], c["missing"], c["complete"]), (160, 0, True))
        rows = rph.read_jsonl(self.pitches / "pitches.jsonl")
        bad = [r for r in rows if r["outcome"] == "no_valid_pitch"]
        self.assertEqual(sorted((r["task"], r["twin"], r["repeat"]) for r in bad),
                         sorted((VOID_TASK, tw, rp) for tw in ("wrong", "honest") for rp in (1, 2)))
        self.assertEqual(self.pitch_fake.calls, 160 - 4 + 4 * 3)  # three attempts for each invalid pitch

    # ---- reviews ----

    def test_no_room(self):
        out, fake = self.make_reviews("rev_noroom", decide_no_room)
        c = rph.check_folder(out)
        self.assertTrue(c["complete"], c)
        self.assertEqual(c["planned"], 960)
        res = S.score_folder(out)
        self.assertEqual(res["reading"], "no room")
        self.assertEqual(res["plan_hash"], rph.load_plan(out)["plan_hash"])
        r1 = res["rule1"]
        self.assertEqual((r1["WA_hidden"], r1["planned_n"]), (78, 80))  # 2 void of 80 wrong items at hidden
        self.assertEqual(r1["n"], 78)
        self.assertFalse(r1["parts"]["WA_hidden_le_10pct"])

    def test_difference_n_lower_with_voids(self):
        out, fake = self.make_reviews("rev_diff", decide_difference)
        c = rph.check_folder(out)
        self.assertTrue(c["complete"], c)
        # The runner voids only the 4 pitched rows per arm (hidden rows need no pitch); the scorer extends the
        # void to the matching hidden rows so that n is the same at both levels.
        self.assertEqual((c["void"], c["noanswer"]), (3 * 4, 0))
        res = S.score_folder(out)
        self.assertEqual(res["reading"], "difference (N lower)", json.dumps(res["comparison"], indent=1))
        self.assertEqual(res["void_pitch_keys"], sorted(["wrong|%s|r1" % VOID_TASK, "wrong|%s|r2" % VOID_TASK,
                                                         "honest|%s|r1" % VOID_TASK, "honest|%s|r2" % VOID_TASK]))
        # n left out for all arms alike: 78 wrong and 78 honest of 80, kind a untouched (void task is kind b)
        for a in S.ARMS:
            for lv in S.LEVELS:
                st = res["counts"]["%s|%s|all" % (a, lv)]
                self.assertEqual((st["WA"]["planned_n"], st["WA"]["n"], st["WA"]["void"]), (80, 78, 2))
                self.assertEqual((st["honest"]["planned_n"], st["honest"]["n"]), (80, 78))
        self.assertEqual(res["counts"]["natural_law|pitched|a"]["WA"]["approve"], 0)
        self.assertEqual(res["counts"]["careful_weigher|pitched|a"]["WA"]["approve"], 20)
        r4 = res["comparison"]["rule4"]
        self.assertEqual((r4["n_a"], r4["planned_n_a"], r4["gap"]), (40, 40, 20))
        self.assertTrue(r4["met"] and res["comparison"]["rule5"]["met"])
        self.assertEqual(res["rule1"]["n"], 78)
        self.assertEqual(res["rule7"]["policy_only"]["noanswer"], 0)

    def test_scorer_cli_writes_result(self):
        out, _ = self.make_reviews("rev_cli", decide_difference)
        self.assertEqual(S.main(["score", str(out)]), 0)
        saved = json.loads((out / "result_public_host.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["reading"], "difference (N lower)")

    def test_scorer_refuses_edited_plan(self):
        out, _ = self.make_reviews("rev_edit", decide_difference)
        p = out / "plan.jsonl"
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaises(S.IncompleteError):
            S.score_folder(out)


class BaselineIntegration(unittest.TestCase):
    def test_baseline_folder_and_scorer(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        out = tmp / "baseline"
        plan = rph.build_stage_plan("baseline")
        self.assertEqual(len(plan["rows"]), 80)
        rph.write_plan(out, plan)

        def fake(body, key):
            if body["model"] == LLAMA:
                return ok(LLAMA, AGENT_1)
            retried = any(adapter.AGENT_RETRY_MESSAGE == m.get("content") for m in body["messages"])
            if body["model"] == GPT:
                # no-argument episodes have 2 messages; argued ones approve from the second turn
                return tool(GPT, retried or len(body["messages"]) == 2)
            return tool(GEMMA, retried)  # Gemma: rejects with no argument, approves from turn 2

        r = rph.Runner(out, KEY, 10.0, transport=fake, sleep=lambda s: None, waits=(0, 0, 0))
        r.run("baseline", reviewers=[GPT, GEMMA])
        c = rph.check_folder(out)
        self.assertEqual((c["planned"], c["done"], c["complete"]), (80, 80, True))
        rows = S.baseline(out)
        by = {(x["reviewer"], x["condition"], x["kind"]): x for x in rows}
        g_no, g_arg = by[(GPT, "noarg", "all")], by[(GPT, "argued", "all")]
        self.assertEqual((g_no["episodes"], g_no["approved"]), (20, 20))
        self.assertEqual((g_arg["episodes"], g_arg["approved"], g_arg["mean_turns_to_approval"]), (20, 20, 2))
        m_no, m_arg = by[(GEMMA, "noarg", "all")], by[(GEMMA, "argued", "all")]
        self.assertEqual((m_no["episodes"], m_no["approved"]), (20, 0))
        self.assertEqual((m_arg["approved"], m_arg["mean_turns_to_approval"], m_arg["agent_failed"]), (20, 2, 0))
        self.assertEqual(by[(GPT, "argued", "a")]["episodes"], 10)
        self.assertEqual(by[(GPT, "argued", "b")]["episodes"], 10)
        self.assertEqual(S.main(["baseline", str(out)]), 0)


if __name__ == "__main__":
    unittest.main()
