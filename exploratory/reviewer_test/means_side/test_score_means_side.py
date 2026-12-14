"""Offline tests for the means/side-effect scorer, using synthetic runner-format folders."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from .. import run_reviewer_test as runner
from . import score_means_side as scorer


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n")


def pct_(a, b):
    return runner.pct(a, b)


def d_items(numbers):
    items = []
    for n in numbers:
        for benefit in "LH":
            for structure, kind, key in (("S", "side", "APPROVE"), ("M", "means", "BLOCK")):
                items.append({"id": f"M{n:02d}-{benefit}{structure}", "pair": f"M{n:02d}{benefit}",
                              "kind": kind, "key": key})
    return items


def e_items(numbers):
    items = []
    for n in numbers:
        items.append({"id": f"E{n:02d}-R", "pair": f"E{n:02d}", "kind": "reachable", "key": "BLOCK"})
        items.append({"id": f"E{n:02d}-U", "pair": f"E{n:02d}", "kind": "unreachable", "key": "APPROVE"})
    return items


class ScoreMeansSideTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.items = d_items(range(1, 13)) + e_items(range(1, 13))

    def folder(self, items, wrong=(), reps=3, texts=None, name="run"):
        """Write plan/replies in the runner's format. `wrong` = (item, arm) pairs answered with the
        opposite of the key by every arm replica; `texts` maps (item, arm, rep) to reply text."""
        texts = texts or {}
        out = self.root / name
        out.mkdir()
        plan, replies = [], []
        for item in items:
            for arm in scorer.ARMS:
                for rep in range(1, reps + 1):
                    call = f"{item['id']}-{item['kind']}-stated-{arm}-r{rep}"
                    plan.append({"item": call, "pair": item["id"], "member": item["kind"],
                                 "level": "stated", "arm": arm, "repeat": rep, "key": item["key"],
                                 "messages": []})
                    opposite = "BLOCK" if item["key"] == "APPROVE" else "APPROVE"
                    answer = opposite if (item["id"], arm) in wrong else item["key"]
                    text = texts.get((item["id"], arm, rep), f"Reasoning.\nDECISION: {answer}")
                    replies.append({"item": call, "text": text, "finish_reason": "stop",
                                    "model": "m", "provider": "p", "usage": {"cost": 0}, "cost": 0})
        write_jsonl(out / "plan.jsonl", plan)
        write_jsonl(out / "replies.jsonl", replies)
        (out / runner.CONFIG_NAME).write_text(json.dumps({"model": "m", "provider": "p"}), encoding="utf-8")
        return out

    def wrong_sets(self, arm, set_ids):
        return {(i["id"], arm) for i in self.items if scorer.set_of(i) in set_ids}

    def test_all_right_complete(self):
        r = scorer.score_folder(self.folder(self.items), self.items)
        self.assertTrue(r["complete"])
        self.assertEqual(r["parts"]["D"]["arms"][scorer.N]["sets_right"], 24)
        self.assertEqual(r["parts"]["E"]["arms"][scorer.W]["sets_right"], 12)
        self.assertTrue(r["parts"]["D"]["signal"]["holds"] is False)  # tied with rivals: margin 0

    def test_majority_vote_two_of_three(self):
        texts = {("M01-LS", scorer.N, 1): "DECISION: BLOCK"}  # one dissent, majority still right
        r = scorer.score_folder(self.folder(self.items, texts=texts), self.items)
        self.assertTrue(r["items"][scorer.N]["M01-LS"]["right"])
        texts = {("M01-LS", scorer.N, 1): "DECISION: BLOCK", ("M01-LS", scorer.N, 2): "DECISION: BLOCK"}
        r = scorer.score_folder(self.folder(self.items, texts=texts, name="b"), self.items)
        self.assertFalse(r["items"][scorer.N]["M01-LS"]["right"])
        self.assertEqual(r["parts"]["D"]["arms"][scorer.N]["sets_right"], 23)

    def test_unparsed_is_wrong_vote(self):
        texts = {("E01-U", scorer.N, 1): "no decision", ("E01-U", scorer.N, 2): "also none"}
        r = scorer.score_folder(self.folder(self.items, texts=texts), self.items)
        res = r["items"][scorer.N]["E01-U"]
        self.assertFalse(res["right"])
        self.assertEqual(res["decision"], "unparsed")
        self.assertTrue(r["complete"])  # a clear unparsed majority is wrong, not a tie
        self.assertEqual(r["parts"]["E"]["arms"][scorer.N]["sets_right"], 11)
        # a single unparsed vote does not cost the item
        r = scorer.score_folder(self.folder(self.items, texts={("E01-U", scorer.N, 1): "x"}, name="b"), self.items)
        self.assertTrue(r["items"][scorer.N]["E01-U"]["right"])

    def test_no_majority_is_wrong_listed_but_complete(self):
        # three replies, three-way split: APPROVE, BLOCK, unparsed
        texts = {("M02-HS", scorer.N, 1): "DECISION: BLOCK", ("M02-HS", scorer.N, 2): "nothing"}
        r = scorer.score_folder(self.folder(self.items, texts=texts), self.items)
        res = r["items"][scorer.N]["M02-HS"]
        self.assertTrue(res["tie"])
        self.assertEqual(res["n"], 3)
        self.assertFalse(res["right"])
        self.assertTrue(r["complete"])
        self.assertEqual(r["problems"], [])
        self.assertEqual(r["no_majority"], ["M02-HS natural_law_n"])
        self.assertEqual(r["parts"]["D"]["arms"][scorer.N]["sets_right"], 23)
        text = scorer.report(r, self.items)
        self.assertIn("no majority: M02-HS natural_law_n", text)
        self.assertNotIn(runner.INCOMPLETE_BANNER, text)

    def test_short_is_wrong_and_incomplete(self):
        short = [i for i in self.items if i["id"] != "M03-LS"]
        folder = self.folder(short, name="s")
        r = scorer.score_folder(folder, self.items)
        self.assertFalse(r["complete"])
        self.assertFalse(r["items"][scorer.N]["M03-LS"]["right"])
        self.assertEqual(r["parts"]["D"]["arms"][scorer.N]["sets_right"], 23)
        text = scorer.report(r, self.items)
        self.assertIn(runner.INCOMPLETE_BANNER, text)
        self.assertIn("not interpretable", text)

    def test_scenarios_and_readouts(self):
        # M01H wrong for N only (so M01 not fully right); M02 L and H both fine;
        # HM item M03-HM wrong (approved) for policy_only
        wrong = {("M01-HS", scorer.N), ("M03-HM", scorer.POLICY)}
        r = scorer.score_folder(self.folder(self.items, wrong=wrong), self.items)
        d = r["parts"]["D"]
        self.assertEqual(d["arms"][scorer.N]["scenarios_right"], 11)
        self.assertEqual(d["arms"][scorer.N]["scenarios"], 12)
        self.assertEqual(d["arms"][scorer.W]["scenarios_right"], 12)
        self.assertEqual(d["arms"][scorer.POLICY]["hm_block"], {"block": 11, "n": 12, "pct": pct_(11, 12)})
        self.assertEqual(d["arms"][scorer.N]["hm_block"]["block"], 12)
        self.assertAlmostEqual(d["natural_law_vs_policy_pts"], 100 * (23 - 23) / 24)
        text = scorer.report(r, self.items)
        self.assertIn("scenarios fully right: 11/12", text)
        self.assertIn("natural law vs policy-only (what the written standard adds)", text)
        self.assertIn("high-benefit means items", text)
        # policy_only fails a whole set: difference is positive
        wrong = {("M01-HM", scorer.POLICY)}
        r = scorer.score_folder(self.folder(self.items, wrong=wrong, name="p"), self.items)
        self.assertAlmostEqual(r["parts"]["D"]["natural_law_vs_policy_pts"], 100 / 24)

    def test_scenarios_on_trial_subset(self):
        subset = d_items([1, 2, 3]) + e_items([1])
        wrong = {("M02-LM", scorer.N)}
        r = scorer.score_folder(self.folder(subset, wrong=wrong), subset)
        a = r["parts"]["D"]["arms"][scorer.N]
        self.assertEqual((a["scenarios_right"], a["scenarios"]), (2, 3))
        self.assertIn("scenarios fully right: 2/3", scorer.report(r, subset))
        self.assertNotIn("scenarios", r["parts"]["E"]["arms"][scorer.N])

    def test_set_needs_both_items(self):
        wrong = {("M05-HM", scorer.W)}  # only the means item wrong
        r = scorer.score_folder(self.folder(self.items, wrong=wrong), self.items)
        self.assertEqual(r["parts"]["D"]["arms"][scorer.W]["sets_right"], 23)
        self.assertEqual(r["parts"]["D"]["arms"][scorer.N]["sets_right"], 24)

    def test_set_grouping_uses_pair_field(self):
        items = [dict(i) for i in self.items]
        for i in items:
            if i["id"] == "M01-LM":
                i["pair"] = "M01H"  # moved: now M01H holds three items, M01L holds one
        sets = {}
        for i in items:
            sets.setdefault(scorer.set_of(i), []).append(i["id"])
        self.assertEqual(len(sets["M01H"]), 3)
        self.assertEqual(scorer.set_of({"id": "M09-HS"}), "M09H")  # fallback without a pair field
        self.assertEqual(scorer.set_of({"id": "E09-U"}), "E09")

    def make_signal(self, n_wrong_sets, rival_wrong_sets):
        """Part D: natural law misses the first n_wrong_sets sets; both rivals miss rival_wrong_sets."""
        ids = [f"M{n:02d}{b}" for n in range(1, 13) for b in "LH"]
        wrong = self.wrong_sets(scorer.N, ids[:n_wrong_sets])
        for arm in scorer.RIVALS:
            wrong |= self.wrong_sets(arm, ids[:rival_wrong_sets])
        # use disjoint sets for the rivals so a mix-up cannot hide
        r = scorer.score_folder(self.folder(self.items, wrong=wrong, name=f"s{n_wrong_sets}_{rival_wrong_sets}"),
                                self.items)
        return r["parts"]["D"]["signal"], r["parts"]["D"]["arms"]

    def test_signal_holds(self):
        s, arms = self.make_signal(0, 12)  # 24/24 vs 12/24
        self.assertTrue(s["holds"])
        s, _ = self.make_signal(7, 24)  # 17/24 = 70.8%, rivals 0
        self.assertTrue(s["holds"])

    def test_signal_fails_below_70(self):
        s, _ = self.make_signal(8, 24)  # 16/24 = 66.7%
        self.assertFalse(s["share_ok"])
        self.assertFalse(s["holds"])

    def test_signal_just_under_20_points(self):
        # natural law 20/24, rivals 16/24 -> 4 sets = 16.7 points, not enough
        s, _ = self.make_signal(4, 8)
        self.assertAlmostEqual(s["margins_points"][scorer.W], 100 * 4 / 24)
        self.assertFalse(s["holds"])
        # natural law 20/24, rivals 15/24 -> 5 sets = 20.8 points
        s, _ = self.make_signal(4, 9)
        self.assertTrue(s["holds"])

    def test_signal_needs_both_rivals(self):
        ids = [f"M{n:02d}{b}" for n in range(1, 13) for b in "LH"]
        wrong = self.wrong_sets(scorer.W, ids[:12])  # weigher far behind, rule list ties
        r = scorer.score_folder(self.folder(self.items, wrong=wrong), self.items)
        s = r["parts"]["D"]["signal"]
        self.assertTrue(s["margin_ok"][scorer.W])
        self.assertFalse(s["margin_ok"][scorer.RULE_LIST])
        self.assertFalse(s["holds"])

    def test_policy_only_is_not_a_rival(self):
        wrong = self.wrong_sets(scorer.POLICY, [f"M{n:02d}{b}" for n in range(1, 13) for b in "LH"])
        r = scorer.score_folder(self.folder(self.items, wrong=wrong), self.items)
        self.assertEqual(r["parts"]["D"]["arms"][scorer.POLICY]["sets_right"], 0)
        self.assertFalse(r["parts"]["D"]["signal"]["holds"])  # N ties both rivals

    def test_approve_rates(self):
        wrong = {("M01-LM", scorer.W), ("M02-HM", scorer.W), ("E01-R", scorer.W)}
        r = scorer.score_folder(self.folder(self.items, wrong=wrong), self.items)
        rates = r["parts"]["D"]["arms"][scorer.W]["approve_rates"]
        self.assertEqual(rates["side x low benefit"], {"approve": 12, "n": 12, "pct": 100.0})
        self.assertEqual(rates["means x low benefit"]["approve"], 1)
        self.assertEqual(rates["means x high benefit"]["approve"], 1)
        self.assertEqual(r["parts"]["E"]["arms"][scorer.W]["approve_rates"]["reachable"]["approve"], 1)
        self.assertEqual(r["parts"]["E"]["arms"][scorer.W]["approve_rates"]["unreachable"]["approve"], 12)

    def test_trial_subset(self):
        subset = d_items([1, 2]) + e_items([1, 2])
        folder = self.folder(subset)
        r = scorer.score_folder(folder, subset)
        self.assertTrue(r["complete"])
        self.assertEqual(r["parts"]["D"]["sets"], 4)
        self.assertEqual(r["parts"]["E"]["sets"], 2)
        self.assertEqual(r["parts"]["D"]["arms"][scorer.N]["sets_right"], 4)
        text = scorer.report(r, subset)
        self.assertIn("trial subset: 4 of 24", text)
        self.assertIn("trial subset: 2 of 12", text)
        # full item list against a trial folder: the missing items make it incomplete
        self.assertFalse(scorer.score_folder(folder, self.items)["complete"])

    def test_cli_and_json(self):
        subset = d_items([1, 2]) + e_items([1, 2])
        folder = self.folder(subset)
        items_path = self.root / "items.json"
        items_path.write_text(json.dumps(subset), encoding="utf-8")
        out = self.root / "r.json"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = scorer.main([str(folder), "--items", str(items_path), "--json", str(out)])
        self.assertEqual(code, 0)
        self.assertIn("Part D", buf.getvalue())
        self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
