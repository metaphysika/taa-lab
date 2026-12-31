"""Run the Mini submission guard against a fake asynchronous transport."""
import asyncio
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import comparison as c


class Sampler:
    def __init__(self, mode):
        self.mode = mode
        self.calls = 0

    def get_telemetry(self):
        return None

    async def _send_asample_request(self, *args):
        self.calls += 1
        return None if self.mode == "pressure" else object()

    def sample(self, prompt, num_samples, sampling_params):
        request = (self.calls, num_samples, prompt, sampling_params, False, 0, 0, None, 0, None)

        async def send():
            await self._send_asample_request(*request)
            if self.mode == "retry":
                await self._send_asample_request(*request)

        asyncio.run(send())
        seq = SimpleNamespace(sequence_id="one")
        return SimpleNamespace(result=lambda timeout: SimpleNamespace(sequences=[seq]))


class TestSingleSend(unittest.TestCase):
    def test_outer_and_inner_repeats(self):
        for mode in ("pressure", "retry", "duplicate"):
            client = Sampler(mode)
            guard = c.comparison_mini.Dispatch(client)
            prompt = SimpleNamespace(to_ints=lambda: [5, 8])
            if mode == "duplicate":
                guard.sample(prompt, "params")
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                guard.sample(prompt, "params")
            self.assertEqual(client.calls, 1 if mode != "duplicate" else 2)

    def test_missing_or_redirected_environment(self):
        env = dict(TINKER_TELEMETRY="0", HF_HUB_OFFLINE="1", ANTHROPIC_API_KEY="fake",
                   OPENAI_API_KEY="fake", TINKER_API_KEY="fake")
        with patch.dict(os.environ, env, clear=True):
            c.prerequisites()
            for name in ("TINKER_CREDENTIAL_CMD", "TINKER_BASE_URL", "SSLKEYLOGFILE", "https_proxy", "SSL_CERT_FILE"):
                with patch.dict(os.environ, {name: "unexpected"}), self.assertRaises(ValueError):
                    c.prerequisites()
            for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
                with patch.dict(os.environ, {name: ""}), self.assertRaises(ValueError):
                    c.prerequisites()
