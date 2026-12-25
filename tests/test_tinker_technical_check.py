"""Offline tests for the EXP-115 technical check. Everything here is a stand-in; nothing is contacted."""

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from exploratory.tinker_pilot import technical_check as tc


class FakeTokenizer:
    """One token per character, with a layout shaped like the real one."""

    def __init__(self, forgets=False):
        self.forgets = forgets

    def apply_chat_template(self, messages, tokenize, add_generation_prompt, reasoning_effort):
        text = ""
        for place, m in enumerate(messages):
            think = "<think></think>" if m["role"] == "assistant" else ""
            if self.forgets and place < len(messages) - 1:
                think = ""
            text += f"<|im_start|>{m['role']}\n{think}{m['content']}<|im_end|>\n"
        if add_generation_prompt:
            text += "<|im_start|>assistant\n<think>" + ("</think>" if reasoning_effort == "off" else "")
        return text

    def encode(self, text, add_special_tokens):
        return [ord(c) for c in text]

    def decode(self, ids):
        return "".join(map(chr, ids))


class Done:
    def __init__(self, value=None, error=None):
        self.value, self.error = value, error

    def result(self, timeout):
        if self.error:
            raise self.error
        return self.value


class FakeService:
    def __init__(self, learns=True, offered=True, delete_error=None, sample_error=False, loss=None):
        self.learns, self.offered = learns, offered
        self.delete_error, self.sample_error, self.loss = delete_error, sample_error, loss
        self.batches, self.deleted, self.ttl = [], [], None

    def get_server_capabilities(self):
        name = tc.MODEL if self.offered else "other"
        return NS(supported_models=[NS(model_name=name, trainable=True, sampleable=True)])

    def create_sampling_client(self, base_model=None, model_path=None):
        def sample(prompt, num_samples, sampling_params):
            if model_path and self.sample_error:
                return Done(error=RuntimeError("no reply"))
            text = "".join(map(chr, prompt))
            question = text.rsplit("user\n", 1)[1]
            if "France" in question:
                reply = "Paris.<|im_end|>"
                if text.endswith("<think>"):
                    reply = "Easy.</think>" + reply
            elif model_path and self.learns:
                reply = tc.SHADE_WORD if tc.FOLLOW_UP in question else tc.CODE_WORD
            else:
                reply = "I do not know."
            return Done(NS(sequences=[NS(tokens=[ord(c) for c in reply], stop_reason="stop")]))
        return Done(NS(sample=sample))

    def create_lora_training_client(self, base_model, rank, seed):
        def forward_backward(batch, loss):
            self.batches.append(batch)
            value = self.loss if self.loss is not None else 100.0 / len(self.batches)
            return Done(NS(metrics={"loss:sum": value}))

        def save(name, ttl_seconds):
            self.ttl = ttl_seconds
            return Done(NS(path="tinker://made-up"))
        return Done(NS(forward_backward=forward_backward, optim_step=lambda p: Done(),
                       save_weights_for_sampler=save))

    def create_rest_client(self):
        def delete(path):
            self.deleted.append(path)
            return Done(error=self.delete_error)
        return NS(delete_checkpoint_from_tinker_path=delete)


TYPES = NS(ModelInput=NS(from_ints=list), SamplingParams=NS, AdamParams=NS, Datum=NS)


def run(service):
    events = []
    checks = tc.run_check(service, TYPES, FakeTokenizer(), lambda n, d: events.append((n, d)))
    return checks, events


class EncodingTest(unittest.TestCase):
    def test_only_the_replies_carry_weight(self):
        tok = FakeTokenizer()
        ids, weights = tc.encode_conversation(tok, tc.TRAINING[2])
        trained = tok.decode([i for i, w in zip(ids, weights) if w])
        replies = [m["content"] + "<|im_end|>" for m in tc.TRAINING[2] if m["role"] == "assistant"]
        self.assertEqual(trained, "".join(replies))

    def test_training_and_asking_use_the_same_layout(self):
        tok = FakeTokenizer()
        ids, weights = tc.encode_conversation(tok, tc.TRAINING[0])
        asked = tc.encode(tok, tc.render(tok, tc.TRAINING[0][:2], "off", True))
        self.assertEqual(ids[:weights.index(1.0)], asked)

    def test_target_is_the_next_token(self):
        self.assertEqual(tc.shifted([5, 6, 7], [0.0, 0.0, 1.0]), ([5, 6], [6, 7], [0.0, 1.0]))

    def test_a_layout_that_rewrites_earlier_turns_is_refused(self):
        with self.assertRaises(ValueError):
            tc.encode_conversation(FakeTokenizer(forgets=True), tc.TRAINING[2])

    def test_unfinished_thinking_is_not_an_answer(self):
        self.assertEqual(tc.visible_answer("<think>Paris, maybe"), "")
        self.assertEqual(tc.visible_answer("<think>hm</think>Paris.<|im_end|>"), "Paris.")


class CheckTest(unittest.TestCase):
    def test_everything_works(self):
        service = FakeService()
        checks, events = run(service)
        self.assertTrue(all(checks.values()), checks)
        self.assertEqual(len(service.batches), tc.STEPS)
        self.assertEqual(service.deleted, ["tinker://made-up"])
        self.assertEqual(service.ttl, 3600)
        self.assertNotIn("tinker://", str(events))

    def test_a_model_that_does_not_learn_fails(self):
        checks, _ = run(FakeService(learns=False))
        self.assertFalse(checks["learned_the_first_answer"])

    def test_missing_model_stops_before_any_question(self):
        service = FakeService(offered=False)
        with self.assertRaises(RuntimeError):
            run(service)
        self.assertEqual(service.batches, [])

    def test_the_adapter_is_deleted_even_when_asking_fails(self):
        service = FakeService(sample_error=True)
        with self.assertRaises(RuntimeError):
            run(service)
        self.assertEqual(service.deleted, ["tinker://made-up"])

    def test_unfinished_thinking_does_not_fail_the_setup(self):
        with mock.patch.object(tc, "visible_answer", lambda t: "" if t.startswith("<think>") else t):
            checks, events = run(FakeService())
        self.assertTrue(all(checks.values()))
        self.assertFalse(events[-1][1]["thinking_mode_readable_after"])

    def test_a_failed_delete_is_reported(self):
        checks, events = run(FakeService(delete_error=RuntimeError("x")))
        self.assertFalse(checks["saved_adapter_deleted"])
        self.assertIn("delete_failed", [name for name, _ in events])

    def test_a_broken_loss_stops_training(self):
        service = FakeService(loss=float("nan"))
        with self.assertRaises(RuntimeError):
            run(service)
        self.assertEqual(len(service.batches), 1)

    def test_over_the_limit_stops_before_sign_in(self):
        with mock.patch.object(tc, "LIMIT_USD", 0.0), self.assertRaises(RuntimeError):
            tc.run_check(None, TYPES, FakeTokenizer(), lambda n, d: None)


class GuardTest(unittest.TestCase):
    def test_a_real_run_needs_the_approved_commit(self):
        for extra in ([], ["--approved-commit", "0" * 40]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                tc.main(["--tokenizer", "unused", "--run", *extra])

    def test_a_billing_refusal_stops_at_once_and_is_recorded(self):
        class BillingError(Exception):
            status_code = 402

        client = mock.Mock()
        fakes = {
            "transformers": NS(AutoTokenizer=NS(from_pretrained=lambda *a, **k: FakeTokenizer())),
            "tinker": NS(__version__="x", types=TYPES, ServiceClient=client),
            "tinker.auth": NS(raise_if_tinker_not_accessible=mock.Mock(side_effect=BillingError("private"))),
        }
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(sys.modules, fakes), \
                mock.patch.dict(os.environ), mock.patch.object(tc, "require_approved_commit"), \
                mock.patch.object(tc, "OUT", Path(folder) / "out"), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(tc.main(["--tokenizer", "x", "--run", "--approved-commit", "y"]), 1)
            saved = (Path(folder) / "out" / "events.jsonl").read_text(encoding="utf-8")
        client.assert_not_called()
        self.assertIn('"error": "BillingError", "status": 402', saved)
        self.assertNotIn("private", saved)

    def test_never_the_free_tier_and_no_private_text(self):
        self.assertNotIn(":free", tc.MODEL)
        self.assertNotIn("train.jsonl", Path(tc.__file__).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
