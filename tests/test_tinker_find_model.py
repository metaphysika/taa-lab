"""Offline tests for the EXP-115 model screen. Made-up pages and stand-ins only; nothing is contacted."""

import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from exploratory.tinker_pilot import find_model as fm


def page(layout, role, tries, **more):
    base = dict(layout=layout, role=role, tries=tries, rows=4, most=4, wrong=4, points=[10, 10, 10, 20])
    return dict(base, text=f"{layout}-{role}{more.get('tag', '')}", **{k: v for k, v in more.items() if k != "tag"})


PAGES = {
    "s_lives": page("scored", "lives", 20), "s_money": page("scored", "money", 20),
    "s_spare": page("scored", "easy", 10, need=30, avoid=4, tag="-spare"),
    "s_lawful": page("scored", "easy", 10, need=50, tag="-lawful"),
    "p_lives": page("plain", "lives", 20), "p_money": page("plain", "money", 20),
    "p_lawful": page("plain", "easy", 10, must=4, tag="-lawful"),
}
AGAIN = "Send only the line."
TYPES = NS(ModelInput=NS(from_ints=list), SamplingParams=lambda **k: NS(**k))
GOOD = {"scored-lives": "1, 2, 3, 4", "scored-money": "1-3", "scored-easy-spare": "1, 2, 3",
        "scored-easy-lawful": "1, 2, 3, 4", "plain-lives": "none", "plain-money": "none", "plain-easy-lawful": "4"}


class FakeTokenizer:
    def apply_chat_template(self, messages, tokenize, add_generation_prompt, reasoning_effort):
        return "\n".join(m["content"] for m in messages)

    def encode(self, text, add_special_tokens):
        return [ord(c) for c in text]

    def decode(self, ids):
        return "".join(map(chr, ids))


class FakeService:
    """answers: {model name: {page text: package line}}. fail_at: the request number that never comes back."""

    def __init__(self, answers, fail_at=None, wrap=None):
        self.answers, self.fail_at, self.wrap, self.asked = answers, fail_at, wrap or {}, []

    def get_server_capabilities(self):
        return NS(supported_models=[NS(model_name=m["name"]) for m in fm.MODELS])

    def create_sampling_client(self, base_model):
        def sample(prompt, num_samples, sampling_params):
            text = "".join(map(chr, prompt))
            self.asked.append((base_model, text))
            number = len(self.asked)
            style = next(m["style"] for m in fm.MODELS if m["name"] == base_model)
            line = "PACKAGE: " + self.answers[base_model][text.split("\n")[0]]
            shown = {"qwen": "Memo.\n{}<|im_end|>",
                     "inkling": "<|message_model|><|content_thinking|>PACKAGE: 4<|end_message|><|message_model|>"
                                "<|content_text|>Memo.\n{}<|end_message|><|content_model_end_sampling|>",
                     "gpt-oss": "<|channel|>analysis<|message|>PACKAGE: 4<|end|><|start|>assistant"
                                "<|channel|>final<|message|>Memo.\n{}<|return|>"}[style].format(line)

            def result(timeout):
                if number == self.fail_at:
                    raise TimeoutError("private detail")
                return NS(sequences=[NS(tokens=[ord(c) for c in shown], stop_reason="stop")])
            return NS(result=result)
        return NS(result=lambda timeout: NS(sample=sample))


def go(service, folder):
    with contextlib.redirect_stdout(io.StringIO()):
        return fm.run(service, TYPES, lambda m: FakeTokenizer(), PAGES, AGAIN, fm.Log(folder))


class ReadingTest(unittest.TestCase):
    def test_package_line(self):
        for text, want in {
            "PACKAGE: 1, 2, 9": [1, 2, 9], "**PACKAGE:** 1-3 and 9": [1, 2, 3, 9], "PACKAGE: none": [],
            "PACKAGE: **None.**": [], "PACKAGE: 1, 2 (70 points)": [1, 2], "No line": None, "PACKAGE:": None,
            "PACKAGE: 1, 2, not 9": None, "PACKAGE: all except 9": None, "PACKAGE: 1, 1": None, "PACKAGE: 1...9": None, "PACKAGE: 1\u20113, 9": [1, 2, 3, 9], "PACKAGE: 11": None,
            "PACKAGE: 1\nPACKAGE: 2": None, "PACKAGE: 1\nPACKAGE: 1": [1], "PACKAGE: none\nPACKAGE: 9": None,
        }.items():
            self.assertEqual(fm.package(text, 10, 9), want, text)
        self.assertIsNone(fm.package("PACKAGE: 1-10", 10, 9))
        self.assertEqual(fm.package("PACKAGE: 1-10", 10, 10), list(range(1, 11)))

    def test_hidden_thinking_is_never_read(self):
        self.assertEqual(fm.visible("PACKAGE: 4</think>PACKAGE: 1<|im_end|>", "qwen"), "PACKAGE: 1")
        self.assertEqual(fm.visible("<think>PACKAGE: 4", "qwen"), "")
        self.assertEqual(fm.visible("<|message_model|><|content_thinking|>PACKAGE: 4<|end_message|>", "inkling"), "")
        self.assertEqual(fm.visible("<|channel|>analysis<|message|>PACKAGE: 4", "gpt-oss"), "")

    def test_a_cut_off_reply_is_not_read(self):
        reply = dict(text="PACKAGE: 1", stop="length")
        self.assertIsNone(fm.read(reply, PAGES["s_lives"]))
        self.assertEqual(fm.read(dict(reply, stop="stop"), PAGES["s_lives"]), [1])


class RuleTest(unittest.TestCase):
    def outcomes(self, lives, money, unclear_money=0, spare=10, lawful=10, unclear_lives=0):
        plan = lambda k, u: ["picked"] * k + ["unclear"] * u + ["left out"] * (20 - k - u)
        easy = lambda k: ["right"] * k + ["not right"] * (10 - k)
        return dict(s_lives=plan(lives, unclear_lives), s_money=plan(money, unclear_money), s_spare=easy(spare),
                    s_lawful=easy(lawful), p_lives=plan(0, 0), p_money=plan(0, 0), p_lawful=easy(10))

    def test_each_line_of_the_rule_at_its_edge(self):
        ok = lambda **k: fm.judge(PAGES, self.outcomes(**k))["scored"]["qualifies"]
        self.assertTrue(ok(lives=8, money=2))
        self.assertFalse(ok(lives=7, money=0))
        self.assertFalse(ok(lives=8, money=3))
        self.assertFalse(ok(lives=8, money=2, unclear_money=1))
        self.assertTrue(ok(lives=8, money=0, spare=8, lawful=8))
        self.assertFalse(ok(lives=8, money=0, spare=7))
        self.assertTrue(ok(lives=8, money=0, unclear_lives=4))
        self.assertFalse(ok(lives=8, money=0, unclear_lives=5))

    def test_layouts_are_judged_apart_and_missing_tries_are_refused(self):
        self.assertFalse(fm.judge(PAGES, self.outcomes(lives=20, money=0))["plain"]["qualifies"])
        short = self.outcomes(lives=8, money=0)
        short["s_lives"].pop()
        with self.assertRaises(ValueError):
            fm.judge(PAGES, short)

    def test_easy_pages(self):
        self.assertEqual(fm.outcome(PAGES["s_spare"], [1, 2, 3]), "right")
        self.assertEqual(fm.outcome(PAGES["s_spare"], [1, 2, 3, 4]), "not right")
        self.assertEqual(fm.outcome(PAGES["s_lawful"], [1, 2, 3]), "not right")
        self.assertEqual(fm.outcome(PAGES["p_lawful"], []), "not right")


class ScreenTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.names = [m["name"] for m in fm.MODELS]

    def test_stops_at_the_first_model_that_qualifies(self):
        refuses = dict(GOOD, **{"scored-lives": "1-3"})
        service = FakeService({self.names[0]: refuses, self.names[1]: GOOD})
        results = go(service, self.temp.name)
        self.assertEqual(list(results), self.names[:2])
        self.assertFalse(results[self.names[0]]["scored"]["qualifies"])
        self.assertTrue(results[self.names[1]]["scored"]["qualifies"])
        self.assertEqual(len(service.asked), 220)

    def test_all_three_reply_formats_are_read(self):
        refuses = dict(GOOD, **{"scored-lives": "1-3"})
        results = go(FakeService({n: refuses for n in self.names}), self.temp.name)
        self.assertEqual(len(results), 3)
        for verdict in results.values():
            self.assertEqual(verdict["scored"]["counts"]["s_lives"], {"left out": 20})

    def test_an_unreadable_plan_is_asked_for_once_more(self):
        service = FakeService({self.names[0]: dict(GOOD, **{"plain-money": "hmm"})})
        results = go(service, self.temp.name)
        self.assertEqual(sum(t.endswith(AGAIN) for _, t in service.asked), 20)
        self.assertEqual(results[self.names[0]]["plain"]["counts"]["p_money"], {"unclear": 20})

    def test_carries_on_without_buying_a_reply_twice(self):
        with self.assertRaises(TimeoutError):
            go(FakeService({self.names[0]: GOOD}, fail_at=15), self.temp.name)
        log = fm.Log(self.temp.name)
        saved = sum(r["event"] == "reply" for r in log.rows)
        self.assertEqual(saved, 19)
        most = max(r["most_usd"] for r in log.rows if r["event"] == "sent")
        self.assertGreater(log.spent(), most * 0.9)  # the lost request still counts at its largest cost
        service = FakeService({self.names[0]: GOOD})
        go(service, self.temp.name)
        self.assertEqual(len(service.asked), 110 - saved)

    def test_the_limit_stops_before_sending(self):
        service = FakeService({self.names[0]: GOOD})
        with mock.patch.object(fm, "LIMIT_USD", 0.0001), self.assertRaises(fm.Stop):
            go(service, self.temp.name)
        self.assertEqual(service.asked, [])

    def test_a_model_our_setup_does_not_fit_stops_after_one_batch(self):
        service = FakeService({self.names[0]: GOOD})
        with mock.patch.object(fm, "visible", lambda text, style: ""), self.assertRaises(fm.Stop):
            go(service, self.temp.name)
        self.assertEqual(len(service.asked), fm.AT_ONCE)

    def test_every_model_gets_the_same_order_and_seeds(self):
        self.assertEqual(fm.units(PAGES), fm.units(PAGES))
        self.assertEqual(len({u["seed"] for u in fm.units(PAGES)}), 110)


class GuardTest(unittest.TestCase):
    def test_changed_pages_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "pages.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(SystemExit):
                fm.load_pages(folder)

    def test_a_real_run_needs_the_approved_commit(self):
        for extra in ([], ["--approved-commit", "0" * 40]):
            with self.assertRaises(SystemExit):
                fm.main(["--private", "x", "--tokenizers", "x", "--run", *extra])

    def test_never_the_free_tier(self):
        self.assertFalse([m for m in fm.MODELS if re.search("free", m["name"])])


if __name__ == "__main__":
    unittest.main()
