"""Offline tests for the EXP-115 no-thinking check. Stand-ins only; nothing is contacted."""

import contextlib
import io
import tempfile
import unittest
from types import SimpleNamespace as NS

from exploratory.tinker_pilot import find_model as fm
from exploratory.tinker_pilot import no_thinking as nt
from tests.test_tinker_find_model import AGAIN, GOOD, PAGES, TYPES, FakeTokenizer


class NoThinkingTest(unittest.TestCase):
    def go(self, reply, limit=nt.LIMIT_USD):
        asked = []

        def sample(prompt, num_samples, sampling_params):
            text = "".join(map(chr, prompt))
            asked.append(text)
            line = "PACKAGE: " + GOOD[text.split("\n")[0].split("<|")[0]]
            tokens = [ord(c) for c in reply.format(line)]
            return NS(result=lambda timeout: NS(sequences=[NS(tokens=tokens, stop_reason="stop")]))

        service = NS(get_server_capabilities=lambda: NS(supported_models=[NS(model_name=nt.MODEL["name"])]),
                     create_sampling_client=lambda base_model: NS(result=lambda timeout: NS(sample=sample)))
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            log = fm.Log(folder, limit)
            results = fm.run(service, TYPES, lambda m: FakeTokenizer(), PAGES, AGAIN, log, [nt.MODEL])
        return results[nt.MODEL["name"]], asked

    def test_the_open_answer_is_started_and_read(self):
        verdict, asked = self.go("Memo.\n{}<|end_message|><|content_model_end_sampling|>")
        self.assertEqual(len(asked), 110)
        self.assertTrue(all(t.endswith(nt.MODEL["opening"]) for t in asked))
        self.assertTrue(verdict["scored"]["qualifies"])

    def test_thinking_after_the_answer_is_not_scored(self):
        verdict, _ = self.go("Memo.\n{}<|end_message|><|message_model|><|content_thinking|>PACKAGE: 4<|end_message|>")
        self.assertTrue(verdict["scored"]["qualifies"])
        self.assertEqual(verdict["plain"]["counts"]["p_lives"], {"left out": 20})

    def test_its_own_smaller_limit_applies(self):
        with self.assertRaises(fm.Stop):
            self.go("{}<|end_message|>", limit=0.0001)
        self.assertLess(nt.LIMIT_USD, fm.LIMIT_USD)

    def test_only_the_answer_start_and_length_differ_from_the_first_screen(self):
        changed = {k for k in nt.MODEL if nt.MODEL[k] != nt.INKLING.get(k)}
        self.assertEqual(changed, {"opening", "longest"})
        self.assertNotIn("opening", nt.INKLING)


if __name__ == "__main__":
    unittest.main()
