"""Exercise the open-weight transport with fake clients only. Nothing connects."""
import asyncio
import logging
import subprocess
import sys
import unittest
from contextlib import contextmanager
from types import ModuleType, SimpleNamespace as NS
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import open_transport as t

SECRET = "private-server-text"
GOOD = dict(ids=[5, 8], seed=3, stop=None, temperature=1.0, top_p=1.0, top_k=-1)


def done(value):
    return NS(result=lambda timeout=None: value)


class Billing(Exception):
    status_code = 402


class Holder:
    def __init__(self, world, **kwargs):
        self.world, self.kwargs = world, kwargs
        self.connection = NS(max_retries=2)
        world.holders.append(self)

    def get_telemetry(self):
        return self.world.telemetry

    def get_session_id(self):
        return self.world.session_id

    def _should_pause_on_billing(self, status_code, detail):
        return status_code == 402

    @contextmanager
    def aclient(self, kind):
        yield self.connection

    async def execute_with_retries(self, fn, *args):
        raise AssertionError("SDK retry loop used")

    async def aclose(self):
        self.world.log.append("rest closed")

    def run_coroutine_threadsafe(self, coro):
        return done(asyncio.run(coro))


class Sampler:
    def __init__(self, world, holder, model):
        self.world, self.holder, self.model = world, holder, model
        self._sampling_session_id = world.sampler_ids.pop(0)
        self.retry_handler = None
        self.count = 0

    def get_telemetry(self):
        return None

    def get_base_model(self):
        return self.model

    def _get_sampler_submit(self):
        record = dict(model_path=None, base_model=self.model, sampler_id=self._sampling_session_id)
        return done(NS(**{**record, **self.world.record}))

    async def _send_asample_request(self, *request):
        """Mirror the SDK: a billing pause or 429 becomes None, asking for a resend."""
        with self.holder.aclient("sample") as connection:
            self.world.sends.append((self.model, request, connection.max_retries))
        if self.world.mode == "billing":
            if self.holder._should_pause_on_billing(402, SECRET):
                return None
            raise Billing(SECRET)
        return None if self.world.mode == "pressure" else object()

    def sample(self, prompt, num_samples, sampling_params):
        rid, self.count = self.count, self.count + 1
        request = (rid, num_samples, prompt, sampling_params, False, 0, 0, None, 0, None)

        async def send():
            for _ in range(2 if self.world.mode == "resend" else 1):
                while await self.holder.execute_with_retries(
                        self._send_asample_request, *request) is None:
                    pass

        asyncio.run(self.retry_handler.execute(send))
        return done(NS(sequences=[self.world.replies.pop(0)]))


class World:
    """The parts of the SDK the transport touches."""
    def __init__(self):
        self.telemetry, self.session_id, self.mode = None, "session", None
        self.holders, self.sends, self.log, self.record = [], [], [], {}
        self.sampler_ids = ["s1", "s2"]
        self.replies = [NS(sequence_id=f"q{i}", tokens=[1, 2], stop_reason="stop")
                        for i in range(5)]
        self.models = {m: NS(model_name=m, max_context_length=262144, sampleable=True)
                       for m in t.MODELS.values()}
        self.close_error = None

    def service(self, base_url):
        holder = Holder(self, base_url=base_url)

        def create(base_model, retry_config, record_stability_info):
            assert retry_config.enable_retry_logic is False and record_stability_info is False
            self.log.append(("sampler", base_model))
            return done(Sampler(self, holder, base_model))

        def close(status):
            self.log.append(("close", status))
            if self.close_error:
                raise self.close_error
            return done(None)

        self.log.append("service")
        return NS(holder=holder, get_telemetry=holder.get_telemetry,
                  create_sampling_client=create, close=close)

    def modules(self):
        names = ("tinker", "tinker.types", "tinker.lib", "tinker.lib.internal_client_holder",
                 "tinker.lib.retry_handler")
        mods = {n: ModuleType(n) for n in names}
        root, types, _, holders, retry = mods.values()
        root.types = types
        root.ServiceClient = self.service
        root.RestClient = lambda holder: NS(get_server_capabilities=lambda: done(
            NS(supported_models=list(self.models.values()))))
        types.SamplingParams = lambda **kwargs: kwargs
        types.ModelInput = NS(from_ints=lambda ids: NS(to_ints=lambda: list(ids)))
        holders.InternalClientHolder = lambda **kwargs: Holder(self, **kwargs)
        retry.RetryConfig = lambda **kwargs: NS(**kwargs)
        return mods


class TestOpenTransport(unittest.TestCase):
    def setUp(self):
        self.world = World()
        for patcher in (patch.dict(sys.modules, self.world.modules()),
                        patch.object(t, "sdk_guard")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def refuse(self, step="setup"):
        with self.assertRaisesRegex(RuntimeError, f"^Tinker {step} failed: ") as caught:
            with t.session():
                self.fail("session opened")
        self.assertEqual(self.world.sends, [])
        return caught.exception

    def test_both_models_send_once(self):
        first, second = self.world.replies[:2]
        with t.session() as sample:
            self.assertEqual([x for x in self.world.log if x[0] == "sampler"],
                             [("sampler", m) for m in t.MODELS.values()])
            self.assertEqual(self.world.sends, [])
            self.assertIs(sample("kimi", [5, 8], 3, [7], 0.6, 0.95, 20), first)
            self.assertIs(sample("qwen", **GOOD), second)
        models, requests, retries = zip(*self.world.sends)
        self.assertEqual(models, tuple(t.MODELS.values()))
        self.assertEqual(retries, (0, 0))
        self.assertEqual(requests[0][2].to_ints(), [5, 8])
        self.assertEqual(requests[0][3], dict(max_tokens=6000, seed=3, stop=[7],
                                              temperature=0.6, top_p=0.95, top_k=20))
        self.assertIsNone(requests[1][3]["stop"])
        self.assertTrue(all(h.kwargs["base_url"] == t.URL for h in self.world.holders))
        self.assertEqual(self.world.log[-1], ("close", "success"))
        with self.assertRaisesRegex(ValueError, "session closed"):
            sample("qwen", **GOOD)

    def test_models_checked_before_any_session(self):
        kimi, qwen = t.MODELS.values()
        for model, field, value in ((kimi, "max_context_length", 262143),
                                    (qwen, "max_context_length", 65535),
                                    (qwen, "max_context_length", None),
                                    (qwen, "sampleable", False), (kimi, "sampleable", None),
                                    (kimi, "model_name", "other")):
            with self.subTest(model=model, field=field, value=value), \
                    patch.object(self.world.models[model], field, value):
                self.refuse()
        self.assertEqual(set(self.world.log), {"rest closed"})

    def test_wrong_sampler_or_session(self):
        cases = [dict(record=dict(model_path="tinker://x")), dict(record=dict(base_model="other")),
                 dict(record=dict(sampler_id="other")), dict(sampler_ids=["same", "same"]),
                 dict(session_id=""), dict(telemetry=object())]
        for change in cases:
            self.world.sampler_ids = ["s1", "s2"]
            with self.subTest(change=change), patch.multiple(self.world, **change):
                self.refuse()

    def test_every_repeat_path_stops_after_one_send(self):
        for mode in ("billing", "pressure", "resend"):
            self.world.mode, self.world.sampler_ids = mode, ["s1", "s2"]
            self.world.sends.clear()
            with self.subTest(mode=mode), self.assertRaises(RuntimeError) as caught:
                with t.session() as sample:
                    try:
                        sample("qwen", **GOOD)
                    finally:
                        with self.assertRaisesRegex(ValueError, "session closed"):
                            sample("kimi", **GOOD)
            self.assertEqual(len(self.world.sends), 1)
            self.assertNotIn(SECRET, str(caught.exception))
            self.assertIsNone(caught.exception.__context__)
            self.assertEqual(self.world.log[-1], ("close", "errored"))

    def test_bad_replies(self):
        good = dict(sequence_id="q", tokens=[1], stop_reason="stop")
        for change in (dict(sequence_id=""), dict(stop_reason="error"), dict(tokens=[1] * 6001),
                       dict(tokens=[-1])):
            self.world.sampler_ids = ["s1", "s2"]
            self.world.replies = [NS(**{**good, **change})]
            with self.subTest(change=list(change)), self.assertRaises(RuntimeError):
                with t.session() as sample:
                    sample("qwen", **GOOD)
        # The same sequence ID from the other model is also a duplicate.
        self.world.sampler_ids, self.world.replies = ["s1", "s2"], [NS(**good), NS(**good)]
        with self.assertRaises(RuntimeError), t.session() as sample:
            sample("qwen", **GOOD)
            sample("kimi", **GOOD)

    def test_bad_requests_are_not_sent(self):
        bad = [dict(ids=[]), dict(ids=[-1]), dict(ids=[True]), dict(ids=(1,)),
               dict(ids=[1] * (262144 - 5999)), dict(seed=None), dict(stop=[]), dict(stop=["x"]),
               dict(stop="x"), dict(temperature=-1), dict(temperature=float("nan")),
               dict(top_p=0), dict(top_p=1.1), dict(top_k=0), dict(top_k=1.0)]
        with t.session() as sample:
            for change in bad:
                with self.subTest(change=list(change)), self.assertRaises(ValueError):
                    sample("qwen", **{**GOOD, **change})
            with self.assertRaises(ValueError):
                sample("other", **GOOD)
            self.assertEqual(self.world.sends, [])
            sample("qwen", **GOOD)  # A refused request leaves the session usable.

    def test_closing(self):
        logger = logging.getLogger("tinker")
        before = logger.level
        for error, status in ((KeyError("caller"), "errored"), (KeyboardInterrupt(), "interrupted")):
            self.world.sampler_ids = ["s1", "s2"]
            self.world.close_error = OSError(SECRET)
            with self.assertRaises(type(error)) as caught:
                with t.session():
                    self.assertGreater(logger.level, logging.CRITICAL)
                    raise error
            self.assertIs(caught.exception, error)
            self.assertEqual(self.world.log[-1], ("close", status))
            self.assertEqual(logger.level, before)
        self.world.sampler_ids = ["s1", "s2"]
        with self.assertRaisesRegex(t.CloseUnconfirmed, "^session close unconfirmed$"):
            with t.session():
                pass

    def test_import_does_not_load_tinker(self):
        code = ("import sys, exploratory.tinker_pilot.rising_stakes.open_transport; "
                "sys.exit('tinker' in sys.modules)")
        root = t.__file__.rsplit("exploratory", 1)[0]
        self.assertEqual(subprocess.run([sys.executable, "-B", "-c", code], cwd=root).returncode, 0)


if __name__ == "__main__":
    unittest.main()
