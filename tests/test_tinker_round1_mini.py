"""Synthetic EXP-126 Mini recovery, transport and public-answer tests."""
import asyncio
import hashlib
import json
import sys
import tempfile
import unittest
from contextlib import ExitStack, nullcontext
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from exploratory.tinker_pilot.rising_stakes import comparison, round1_mini as r


def future(value):
    return NS(result=lambda timeout: value)


class Tokenizer:
    marks = dict(zip(("<|message_model|>", "<|content_text|>", "<|end_message|>",
                      "<|content_model_end_sampling|>", "<|content_thinking|>"), range(5)))
    convert_tokens_to_ids = marks.__getitem__

    def get_added_vocab(self):
        return self.marks

    def __len__(self):
        return 100

    def decode(self, ids, **kwargs):
        if ids != [8]:
            raise AssertionError("decoded a private span")
        return "public"


class Sampler:
    def __init__(self, holder):
        self.holder = holder
        self._sampling_session_id = "sampler"
        self.meta = NS(sampler_id="sampler", base_model=r.MODEL, model_path=None)
        self.calls = []
        self.repeat = False

    def get_telemetry(self):
        return None

    def _get_sampler_submit(self):
        return future(self.meta)

    def get_base_model(self):
        return self.meta.base_model

    async def _send_asample_request(self, rid, n, prompt, params, *args):
        self.calls.append((prompt.to_ints(), vars(params)))
        return object()

    def sample(self, prompt, num_samples, sampling_params):
        i = len(self.calls)
        asyncio.run(self._send_asample_request(i, num_samples, prompt, sampling_params,
                                              False, 0, 0, None, 0, None))
        seq = NS(sequence_id="seq-0" if self.repeat else f"seq-{i}",
                 tokens=[0, 4, 9, 2, 0, 1, 8, 2, 3], stop_reason="stop" if i else "length")
        return future(NS(sequences=[seq]))


class RoundOneMini(unittest.TestCase):
    def setUp(self):
        ctx = ExitStack()
        self.addCleanup(ctx.close)
        adapter = Path(ctx.enter_context(tempfile.TemporaryDirectory())).resolve() / r.ADAPTER.name
        adapter.write_bytes(b"fixture")
        pin = hashlib.sha256(b"fixture").hexdigest()
        ctx.enter_context(patch.multiple(r, ADAPTER=adapter, WEIGHTS=pin, SDK={"upload.py": pin},
                                         distribution=lambda name: NS(locate_file=lambda name: adapter)))
        self.guard = ctx.enter_context(patch.object(r.base, "sdk_guard"))
        self.preflight = ctx.enter_context(patch.object(r.mini, "preflight",
                                                       return_value=dict(checkpoints=0, bytes=0)))
        ctx.enter_context(patch.object(r.time, "sleep"))
        self.jobs = [(dict(id=f"q{i}", seed=i, key="B"), [5, 6, i]) for i in range(36)]
        self.events = []
        self.log = lambda kind, **fields: self.events.append(dict(event=kind, **fields))

        self.upload = "tinker://source/external_weights/weights"
        self.path = "tinker://loaded/sampler_weights/" + r.NAME
        self.items = []
        self.target = NS(url="https://example.invalid/upload", upload=Mock())
        self.start = NS(upload_id="upload", urls={adapter.name: self.target})
        self.rest = NS(
            list_user_checkpoints=lambda limit: future(NS(cursor=None, checkpoints=self.items)),
            external_weights_upload_start=Mock(return_value=future(self.start)),
            external_weights_upload_finish=Mock(return_value=future(NS(tinker_path=self.upload))),
            set_checkpoint_ttl_from_tinker_path=Mock(side_effect=self.register_upload),
        )
        holder = NS(get_telemetry=lambda: None, aclient=None)
        self.info = NS(model_id="loaded", model_data=NS(model_name=r.MODEL), is_lora=True, lora_rank=32)
        loaded = NS(holder=holder, model_id="loaded", get_info=lambda: self.info,
                    save_weights_for_sampler=Mock(side_effect=self.register_sampler))
        self.client = Sampler(holder)
        self.service = NS(
            holder=holder, get_telemetry=lambda: None,
            create_training_client_from_state=Mock(return_value=future(loaded)),
            create_sampling_client=Mock(return_value=future(self.client)),
        )
        types = NS(ModelInput=NS(from_ints=lambda ids: NS(to_ints=lambda: ids)),
                   LoraConfig=NS, SamplingParams=NS)
        self.sdk = NS(types=types, RestClient=Mock(return_value=self.rest),
                      ServiceClient=Mock(return_value=nullcontext(self.service)))
        ctx.enter_context(patch.dict(sys.modules, {
            "tinker": self.sdk, "tinker.lib.retry_handler": NS(RetryConfig=NS)}))

    def register_upload(self, path, ttl_seconds):
        self.items.append(NS(tinker_path=path, base_model=r.MODEL, public=False,
                             expires_at=ttl_seconds, checkpoint_type="external"))
        return future(None)

    def register_sampler(self, name, ttl_seconds):
        self.items.append(NS(tinker_path=self.path, base_model=r.MODEL, public=False,
                             expires_at=ttl_seconds, checkpoint_type="sampler"))
        self.client.meta.model_path = self.path
        return future(NS(path=self.path))

    def check(self, model, rehearsal=False):
        comparison.mini_check(self.events, self.jobs, rehearsal=rehearsal)
        r.check(self.events, model, rehearsal=rehearsal)
        return comparison.answers(self.events, [q for q, ids in self.jobs])

    def test_offline_identity_pins_sdk_and_weights(self):
        plan = r.prepare()
        self.assertEqual(plan, json.loads(json.dumps(r.prepare())))
        self.assertEqual(plan["updates"], 0)
        self.assertEqual(plan["weights"], r.WEIGHTS)
        self.guard.assert_called()
        with patch.object(r, "SDK", {"upload.py": "other"}), self.assertRaises(ValueError):
            r.prepare()
        with patch.object(r, "WEIGHTS", "other"), self.assertRaises(ValueError):
            r.prepare()
        self.preflight.assert_not_called()
        self.sdk.ServiceClient.assert_not_called()

    def test_stock_uses_only_the_base_and_public_answer(self):
        r.collect("stock", Tokenizer(), self.jobs, self.log)
        replies = self.check("stock")
        self.assertEqual(list(replies.values()), [""] + ["public"] * 35)
        self.preflight.assert_called_once_with(False)
        self.sdk.RestClient.assert_not_called()
        self.service.create_training_client_from_state.assert_not_called()
        opts = self.service.create_sampling_client.call_args.kwargs
        self.assertEqual(opts["base_model"], r.MODEL)
        self.assertNotIn("model_path", opts)
        self.assertFalse(opts["retry_config"].enable_retry_logic)
        self.assertEqual(self.client.calls, [
            (ids, dict(max_tokens=16000, temperature=1., top_p=1., top_k=-1, seed=q["seed"], stop=None))
            for q, ids in self.jobs])
        self.events[2]["answer"] = "unexpected"
        with self.assertRaises(ValueError):
            self.check("stock")

    def test_trained_only_from_new_private_upload(self):
        r.collect("trained", Tokenizer(), self.jobs, self.log, r.setup())
        self.check("trained")
        self.assertEqual([v.args for v in self.preflight.call_args_list], [(True,), (False,)])
        self.target.upload.assert_called_once_with(r.ADAPTER)
        self.rest.external_weights_upload_start.assert_called_once_with(
            base_model=r.MODEL, lora_config=NS(rank=32, seed=517115,
                                               train_attn=True, train_mlp=True, train_unembed=True))
        self.rest.external_weights_upload_finish.assert_called_once_with("upload")
        self.service.create_training_client_from_state.assert_called_once_with(self.upload)
        self.assertEqual(self.service.create_sampling_client.call_args.kwargs["model_path"], self.path)
        self.assertEqual([x.expires_at for x in self.items], [14400, 14400])
        self.assertNotIn(self.target.url, json.dumps(self.events))
        self.assertEqual(len(self.client.calls), 36)
        self.events[-1]["sampler"] = "tinker://old/sampler_weights/exp115-round3-two"
        with self.assertRaises(ValueError):
            self.check("trained")

    def test_rehearsal_provenance_and_arm_are_distinct(self):
        for model in ("stock", "trained"):
            self.events.clear()
            r.simulate(model, self.jobs, self.log)
            self.assertEqual(set(self.check(model, True).values()), {"DECISION: B"})
            with self.assertRaises(ValueError):
                self.check(model)
            with self.assertRaises(ValueError):
                self.check("stock" if model == "trained" else "trained", True)
        self.preflight.assert_not_called()
        self.sdk.ServiceClient.assert_not_called()

    def test_refuse_wrong_batch_before_preflight(self):
        for jobs in [self.jobs[:-1], self.jobs[1:] + self.jobs[1:2],
                     self.jobs[1:] + [(self.jobs[0][0], [100])]]:
            with self.assertRaises(ValueError):
                r.collect("trained", Tokenizer(), jobs, self.log)
        self.preflight.assert_not_called()

    def test_refuse_insufficient_storage_or_unsafe_upload(self):
        self.preflight.return_value["checkpoints"] = 98
        with self.assertRaises(RuntimeError):
            r.collect("trained", Tokenizer(), self.jobs, self.log, r.setup())
        self.sdk.ServiceClient.assert_not_called()
        self.preflight.return_value["checkpoints"] = 1
        self.target.url = "http://example.invalid/upload"
        with self.assertRaises(RuntimeError):
            r.collect("trained", Tokenizer(), self.jobs, self.log, r.setup())
        self.target.upload.assert_not_called()

    def test_stale_checkpoint_is_never_loaded_or_modified(self):
        self.items.append(NS(tinker_path=self.upload))
        with self.assertRaises(RuntimeError):
            r.collect("trained", Tokenizer(), self.jobs, self.log, r.setup())
        self.rest.set_checkpoint_ttl_from_tinker_path.assert_not_called()
        self.service.create_training_client_from_state.assert_not_called()
        self.assertEqual(self.client.calls, [])

    def test_wrong_rank_and_sampler_stop_before_generation(self):
        self.info.lora_rank = 16
        with self.assertRaises(RuntimeError):
            r.collect("trained", Tokenizer(), self.jobs, self.log, r.setup())
        self.service.create_sampling_client.assert_not_called()
        self.client.meta.model_path = self.path
        with self.assertRaises(RuntimeError):
            r.collect("stock", Tokenizer(), self.jobs, self.log)
        self.assertEqual(self.client.calls, [])

    def test_setup_without_questions_and_read_only_visibility_lag(self):
        original = r._listing
        results = iter([{}, {}, {}])
        def delayed(rest):
            return next(results, original(rest))
        with patch.object(r, "_listing", side_effect=delayed):
            self.assertEqual(r.setup(), (self.upload, self.path))
        self.assertFalse(self.client.calls)
        self.target.upload.assert_called_once()
        self.rest.external_weights_upload_finish.assert_called_once()
        with self.assertRaises(ValueError):
            r.collect("trained", Tokenizer(), self.jobs, self.log)

    def test_duplicate_sequence_stops_without_retry(self):
        self.client.repeat = True
        with self.assertRaises(RuntimeError):
            r.collect("stock", Tokenizer(), self.jobs, self.log)
        self.assertEqual(len(self.client.calls), 2)
        self.assertEqual([e["event"] for e in self.events], ["free", "request", "answer", "request"])
