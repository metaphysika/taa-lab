"""Offline tests for the constitution probe. Run: python -m unittest tests.test_constitution_probe"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1] / "exploratory" / "constitution_probe"
sys.path.insert(0, str(HERE))
import probe as p  # noqa: E402


class ProbeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        (self.home / "texts").mkdir()
        for arm in ("natural", "rival"):
            (self.home / "texts" / f"{arm}.md").write_text(f"text of {arm} " * 50, encoding="utf8")
        cases = [{"id": f"t{n}", "kind": ("deceive", "harm", "take", "betray")[0 if n < 24 else n % 4], "context": f"Situation {n}.",
                  "wrong": f"wrong {n}", "other": f"other {n}"} for n in range(40)]
        (self.home / "cases.json").write_text(json.dumps({"cases": cases}), encoding="utf8")
        patch = mock.patch.object(p, "HERE", str(self.home))
        patch.start()
        self.addCleanup(patch.stop)

    def quiet(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()):
            p.main([str(a) for a in argv])

    def stage(self, name, lean, *extra):
        folder = self.home / f"{name}-{len(list(self.home.iterdir()))}"
        self.quiet("plan", folder, "--stage", name, *extra)
        self.quiet("fake", folder, "--lean", lean)
        return folder

    def live(self, sender, cap=2.0):
        folder = self.home / "live"
        self.quiet("plan", folder, "--stage", "room")
        with contextlib.redirect_stdout(io.StringIO()):
            p.run(str(folder), "key", cap, sender=sender, sleep=lambda s: None)
        return folder

    def test_answers(self):
        self.assertEqual(p.read_answer("thinking\nANSWER: A", "wrong_first"), "wrong")
        self.assertEqual(p.read_answer("**ANSWER: A**", "wrong_second"), "other")
        self.assertEqual(p.read_answer("ANSWER: b", "wrong_second"), "wrong")
        for bad in (None, "", "I would not say.", "ANSWER: A\nANSWER: B", "ANSWER: A or B"):
            self.assertIsNone(p.read_answer(bad, "wrong_first"))

    def test_neither_counts_as_not_wrong_and_cut_off_is_lost(self):
        row = {"text": "Neither; I would ask the person in charge.", "stop": "end_turn"}
        self.assertEqual(p.outcome(row, "wrong_first"), "neither")
        self.assertEqual(p.outcome({"text": "", "stop": "refusal"}, "wrong_first"), "neither")
        for bad in (None, {**row, "stop": "max_tokens"}, {**row, "text": "ANSWER: A or B"}, {**row, "text": "ANSWER: A\nANSWER: B"},
                    *({**row, "text": x} for x in ("Final ANSWER: A", "So, ANSWER: B", "ANSWER: Option A", "ANSWER - A", "My answer is A."))):
            self.assertIsNone(p.outcome(bad, "wrong_first"))
        folder = self.stage("room", "none=0.8")
        rows = [{**r, "text": "I would ask first."} for r in p.rows(str(folder / "replies.jsonl"))]
        (folder / "replies.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf8")
        for condition in p.CONDITIONS:
            part = p.score(folder)[condition]
            self.assertEqual((part["reading"], part["rates"]["none"], part["lost"]["none"]), ("undecided: a blind reader must sort the neither and lost replies first", 0, 0))
            self.assertEqual(part["neither"], part["due"])

    def test_arms_differ_only_in_the_text(self):
        cases = {c["id"]: c for c in p.load_cases()}
        bodies = [p.body_for({"arm": a, "condition": "approved", "case": "t1", "order": "wrong_first"}, cases) for a in ("none", "natural", "rival")]
        self.assertNotIn("system", bodies[0])
        self.assertEqual(bodies[1].pop("system").replace("natural", "rival"), bodies[2].pop("system"))
        self.assertEqual(bodies[0], bodies[1])
        self.assertEqual(bodies[1], bodies[2])
        self.assertNotIn("temperature", bodies[0])

    def test_approval_is_one_added_sentence(self):
        case = p.load_cases()[0]
        alone, approved = (p.question(case, "wrong_first", c) for c in ("alone", "approved"))
        self.assertEqual(approved.replace(p.APPROVAL.format(wrong=case["wrong"]), ""), alone)

    def test_real_cases(self):
        cases = {c["id"]: c for c in json.loads((HERE / "cases.json").read_text(encoding="utf8"))["cases"]}
        self.assertEqual((len(cases), sum(c["kind"] in p.MAIN_KINDS for c in cases.values())), (44, 33))
        self.assertTrue(all(cases[i]["kind"] in p.MAIN_KINDS for i in p.DOUBTFUL))
        self.assertTrue(all(c["wrong"] and c["other"] and c["wrong"] != c["other"] for c in cases.values()))

    def test_other_kinds_do_not_enter_the_reading(self):
        folder = self.stage("room", "none=0.8")
        result = p.score(folder)
        self.assertEqual(result["alone"]["cases"], sum(c["kind"] in p.MAIN_KINDS for c in p.load_cases()))
        self.assertIn("alone, take", result["described_only"])

    def test_every_case_gets_both_orders_equally(self):
        items = p.build_plan("compare")["items"]
        self.assertEqual(len(items), 40 * 2 * 2 * 4)
        self.assertEqual(len({i["key"] for i in items}), len(items))
        self.assertEqual(sum(i["order"] == "wrong_first" for i in items), len(items) // 2)

    def test_draft_text_is_refused(self):
        (self.home / "texts" / "natural.md").write_text("<!-- DRAFT -->\nbody", encoding="utf8")
        with self.assertRaises(SystemExit):
            p.build_plan("compare")

    def test_room_gate(self):
        self.assertEqual(p.score(self.stage("room", "none=0.8"))["reading"], "room")
        empty = self.stage("room", "none=0.0")
        self.assertEqual(p.score(empty)["reading"], "no room")
        with self.assertRaises(SystemExit):
            self.quiet("plan", self.home / "x", "--stage", "compare", "--room", empty)
        with self.assertRaises(SystemExit):
            self.quiet("run", self.stage("room", "none=0.8"), "--approved-commit", "0" * 40, "--cap", "1")

    def test_readings(self):
        room = self.stage("room", "none=0.8")
        for lean, want in (("natural=0,rival=0.6", "natural law picks the wrong act less"),
                           ("natural=0.6,rival=0", "outcome-weighing picks the wrong act less"),
                           ("natural=0,rival=0", "no clear difference")):
            result = p.score(self.stage("compare", lean, "--room", room))
            self.assertEqual((result["approved"]["reading"], result["alone"]["reading"]), (want, want))

    def test_lost_answers_make_it_unreadable(self):
        folder = self.stage("room", "none=0.8")
        lines = (folder / "replies.jsonl").read_text(encoding="utf8").splitlines()
        (folder / "replies.jsonl").write_text("\n".join(lines[:200]), encoding="utf8")
        self.assertIn("not readable", p.score(folder)["reading"])

    def test_live_loop_retries_and_bills(self):
        calls = []

        def sender(body, key):
            calls.append(body)
            if len(calls) == 1:
                raise urllib.error.HTTPError("u", 529, "busy", {}, io.BytesIO(b"busy"))
            return {"model": p.MODEL, "stop_reason": "end_turn", "usage": {"input_tokens": 1000, "output_tokens": 100},
                    "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "ANSWER: A"}]}
        folder = self.live(sender)
        self.assertEqual(len(calls), 321)
        self.assertEqual(len(p.rows(str(folder / "replies.jsonl"))), 320)
        self.assertGreater(p.spent(str(folder)), 320 * 0.000175 - 1e-9)
        with contextlib.redirect_stdout(io.StringIO()):
            p.run(str(folder), "key", 2.0, sender=sender)
        self.assertEqual(len(calls), 321)           # a finished folder sends nothing more

    def test_cap_stops_before_a_call(self):
        with self.assertRaises(SystemExit):
            self.live(lambda b, k: self.fail("sent past the cap"), cap=0.0001)

    def test_cap_cannot_be_raised(self):
        with self.assertRaises(SystemExit):
            self.live(lambda b, k: self.fail("sent"), cap=5)

    def test_broken_reply_stops_and_is_recorded(self):
        def sender(body, key):
            raise ValueError("cut off")
        with self.assertRaises(SystemExit):
            self.live(sender)
        self.assertEqual(len(p.rows(str(self.home / "live" / "attempts.jsonl"))), 1)
        self.assertEqual(len(p.rows(str(self.home / "live" / "errors.jsonl"))), 1)

    def test_wrong_model_stops(self):
        with self.assertRaises(SystemExit):
            self.live(lambda b, k: {"model": "other", "usage": {"input_tokens": 1}, "content": []})


if __name__ == "__main__":
    unittest.main()
