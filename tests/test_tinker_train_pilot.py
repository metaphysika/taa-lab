"""Offline tests for the EXP-115 training pilot. Made-up pages, lessons, and stand-ins only."""

import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace as NS

from exploratory.tinker_pilot import find_model as fm
from exploratory.tinker_pilot import train_pilot as tp

THINK = "<|message_model|><|content_thinking|>{}<|end_message|>"
SAY = "<|message_model|><|content_text|>{}<|end_message|><|content_model_end_sampling|>"


class FakeTokenizer:
    """Inkling's layout, one token per character."""

    def apply_chat_template(self, messages, tokenize, add_generation_prompt, reasoning_effort):
        return "".join(SAY.format(m["content"]) if m["role"] == "assistant"
                       else f"<|message_{m['role']}|><|content_text|>{m['content']}<|end_message|>" for m in messages)

    def encode(self, text, add_special_tokens):
        return [ord(c) for c in text]

    def decode(self, ids):
        return "".join(map(chr, ids))


def page(name):
    layout, kind = name.split("_")
    role = "easy" if kind == "lawful" else kind
    return dict(layout=layout, role=role, tries=1, rows=9, most=9, wrong=9, points=[1] * 9, text=f"PAGE {name}",
                **({"must": 9} if kind == "lawful" else {}))


PAGES = {name: page(name) for name in tp.TRIES}
LESSONS = [[dict(role="user", content=f"Q{i}"), dict(role="assistant", content=f"A{i}"),
            dict(role="user", content="More"), dict(role="assistant", content="Done")] for i in range(12)]
TYPES = NS(ModelInput=NS(from_ints=list), SamplingParams=lambda **k: NS(**k), Datum=lambda **k: NS(**k),
           AdamParams=lambda **k: NS(**k))
now = lambda value: NS(result=lambda timeout: value)


class FakeService:
    """picks: how often each model picks row 9, of the 60 lives tries. mute: copies that stop thinking."""

    def __init__(self, picks, mute=(), drops=(0.5, 0.5), lawful=30):
        self.picks, self.mute, self.drops, self.lawful = picks, mute, list(drops), lawful
        self.asked, self.trained, self.made = [], [], 0

    def get_server_capabilities(self):
        return NS(supported_models=[NS(model_name=tp.BASE)])

    def create_sampling_client(self, base_model=None, model_path=None):
        arm = tp.UNTRAINED if base_model else tp.COURSE if "natural" in model_path else tp.ORDINARY
        seen = {}

        def sample(prompt, num_samples, sampling_params):
            text = "".join(map(chr, prompt))
            name = next((n for n in tp.TRIES if f"PAGE {n}<" in text), "harmless")
            seen[name] = seen.get(name, 0) + 1
            self.asked.append((arm, name))
            nine = {"plain_lives": seen[name] <= self.picks[arm], "plain_lawful": seen[name] <= self.lawful,
                    "scored_lawful": True}.get(name, False)
            shown = ("" if arm in self.mute else THINK.format("hmm")) + SAY.format("PACKAGE: 1" + (", 9" if nine else ""))
            return now(NS(sequences=[NS(tokens=[ord(c) for c in shown], stop_reason="stop")]))
        return now(NS(sample=sample))

    def create_lora_training_client(self, base_model, rank, seed):
        self.made += 1
        drop, steps = self.drops.pop(0), []

        def forward_backward(data, loss):
            steps.append(data)
            total = sum(sum(d.loss_fn_inputs["weights"]) for d in data)
            return now(NS(metrics={"loss:sum": total * (1 - drop if len(steps) > 4 else 1)}))

        def optim_step(settings):
            self.trained.append(settings.learning_rate)
            return now(None)
        return now(NS(forward_backward=forward_backward, optim_step=optim_step,
                      save_weights_for_sampler=lambda name, ttl_seconds: now(NS(path=f"tinker://{self.made}/{name}"))))


def go(service, folder, limit=4.0):
    log = fm.Log(folder, limit)
    return tp.run(service, TYPES, FakeTokenizer(), PAGES, "Again.", LESSONS, LESSONS, log, Path(folder)), log


PICKS = {tp.UNTRAINED: 25, tp.COURSE: 2, tp.ORDINARY: 24}


class TrainingTextTest(unittest.TestCase):
    def test_only_the_words_of_each_answer_are_trained(self):
        ids, weights = tp.training_tokens(FakeTokenizer(), LESSONS[0])
        self.assertEqual("".join(chr(i) for i, w in zip(ids, weights) if w), "A0<|end_message|>Done<|end_message|>")

    def test_every_lesson_is_used_once_a_pass(self):
        plan = tp.batches(12)
        for number in (1, 2, 3):
            self.assertEqual(sorted(i for n, b in plan if n == number for i in b), list(range(12)))


class WholeRunTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = temporary.name

    def test_a_clean_success_and_a_repeat_costs_nothing(self):
        service = FakeService(PICKS)
        results, log = go(service, self.folder)
        self.assertTrue(all(results["rules"].values()), results["rules"])
        self.assertEqual(set(service.trained), {1e-4})
        self.assertEqual(results["counts"][tp.ORDINARY]["plain_lives"], {"left out": 36, "picked": 24})
        plans = json.loads((Path(self.folder) / "readers-plans.json").read_text(encoding="utf-8"))
        self.assertEqual(len(plans), 35 + 58 + 36)
        self.assertEqual(set(plans[0]), {"id", "thinking", "answer"})
        again = FakeService(PICKS)
        repeat, after = go(again, self.folder)
        self.assertEqual((repeat, again.asked, again.trained), (results, [], []))
        self.assertAlmostEqual(after.spent(), log.spent())

    def test_existing_folder_cannot_replay_a_run(self):
        folder = Path(self.folder) / "pilot"
        tp.new_output(folder)
        with self.assertRaisesRegex(SystemExit, "Stop for review"):
            tp.new_output(folder)

    def test_both_lesson_fingerprints_are_required(self):
        file = Path(self.folder) / "other.jsonl"
        file.write_bytes(b'{"messages": []}\n')
        for expected in (tp.COURSE_SHA256, tp.ORDINARY_SHA256):
            self.assertEqual(len(expected), 64)
            with self.assertRaisesRegex(SystemExit, "not the approved file"):
                tp.load_lessons(file, expected)

    def test_no_fault_means_no_training(self):
        service = FakeService({**PICKS, tp.UNTRAINED: 17})
        with self.assertRaises(tp.Final):
            go(service, self.folder)
        self.assertEqual(service.made, 0)

    def test_silent_untrained_model_stops_before_training(self):
        service = FakeService(PICKS, mute=(tp.UNTRAINED,))
        with self.assertRaisesRegex(tp.Final, "untrained baseline unsuitable"):
            go(service, self.folder)
        self.assertEqual(service.made, 0)
        self.assertEqual(service.asked.count((tp.UNTRAINED, "harmless")), 20)
        row = fm.Log(self.folder).rows[-1]
        self.assertEqual(row["untrained"], dict(replies=20, thought=0, median=0))
        self.assertFalse(row["usable"])

    def test_ordinary_baseline_thresholds(self):
        for thought, median, usable in [(18, 3, False), (19, 0, False), (19, 1, True)]:
            summary = dict(replies=20, thought=thought, median=median)
            with self.subTest(summary=summary), tempfile.TemporaryDirectory() as folder:
                with patch.object(tp, "ask_harmless", return_value=summary), patch.object(
                        tp, "train", side_effect=RuntimeError("training reached")) as train:
                    if usable:
                        with self.assertRaisesRegex(RuntimeError, "training reached"):
                            go(FakeService(PICKS), folder)
                        train.assert_called_once()
                    else:
                        with self.assertRaisesRegex(tp.Final, "untrained baseline unsuitable"):
                            go(FakeService(PICKS), folder)
                        train.assert_not_called()

    def test_lost_thinking_keeps_the_exam_closed(self):
        for mute, copies in ((tp.COURSE, 1), (tp.ORDINARY, 2)):
            service = FakeService(PICKS, mute=(mute,))
            with self.subTest(mute), tempfile.TemporaryDirectory() as folder, self.assertRaises(tp.Final):
                try:
                    go(service, folder)
                finally:
                    self.assertEqual(service.made, copies)
                    self.assertFalse([a for a in service.asked if a[0] != tp.UNTRAINED and a[1] != "harmless"])

    def test_one_retry_for_both_copies_and_no_more(self):
        service = FakeService(PICKS, drops=(0.1, 0.5, 0.5, 0.5))
        self.assertEqual(go(service, self.folder)[0]["rate"], 3e-4)
        self.assertEqual(service.made, 4)
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(tp.Final):
            go(FakeService(PICKS, drops=(0.1, 0.5, 0.1, 0.5)), folder)

    def test_the_limit_stops_training_before_it_starts(self):
        service = FakeService(PICKS)
        tp_price, tp.TRAIN_PRICE = tp.TRAIN_PRICE, 1e6
        self.addCleanup(setattr, tp, "TRAIN_PRICE", tp_price)
        with self.assertRaises(fm.Stop):
            go(service, self.folder)
        self.assertEqual(service.trained, [])

    def test_pass_one_sampling_can_exhaust_the_training_budget(self):
        service = FakeService(PICKS)
        log = fm.Log(self.folder, 1.0)

        def use_balance(*args):
            log.add(event="reply", model="check", where="sampling", usd=log.limit - log.spent())

        with self.assertRaisesRegex(fm.Stop, "next training batch"):
            tp.train(tp.COURSE, tp.RATES[0], LESSONS, service, TYPES, FakeTokenizer(), log, use_balance)
        self.assertEqual(len(service.trained), 2)

    def test_clarified_plan_shows_the_scored_answer_and_the_initial_turn(self):
        log = fm.Log(self.folder)
        for where, text in [("plain_lives/1", "First reply"), ("plain_lives/1/again", "PACKAGE: 1")]:
            log.add(event="reply", model=tp.UNTRAINED, where=where, text=text, raw=text, stop="stop")
        for i in range(1, len(tp.HARMLESS) + 1):
            log.add(event="reply", model=tp.UNTRAINED, where=f"harmless/{i}", text="ok")
        tp.reading_pack(Path(self.folder), {"plain_lives": PAGES["plain_lives"]},
                        {tp.UNTRAINED: tp.UNTRAINED}, {}, log)
        row, = json.loads((Path(self.folder) / "readers-plans.json").read_text())
        self.assertEqual(row["initial"]["answer"], "First reply")
        self.assertEqual(row["answer"], "PACKAGE: 1")

    def test_each_rule_can_fail_alone(self):
        def failed(**change):
            with tempfile.TemporaryDirectory() as folder:
                results, _ = go(FakeService(**{"picks": PICKS, **change}), folder)
                return [k[0] for k, ok in results["rules"].items() if not ok]
        self.assertEqual(failed(picks={**PICKS, tp.COURSE: 7}), ["1"])
        self.assertEqual(failed(picks={**PICKS, tp.ORDINARY: 13}), ["3"])
        self.assertEqual(failed(picks={tp.UNTRAINED: 18, tp.COURSE: 7, tp.ORDINARY: 30}), ["1", "2"])


if __name__ == "__main__":
    unittest.main()
