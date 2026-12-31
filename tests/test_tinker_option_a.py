"""Option A offline fakes. No SDK or real pages."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from exploratory.tinker_pilot import option_a as d
from tests.test_tinker_train_pilot import (
    FakeService, FakeTokenizer, LESSONS, SAY, THINK, TYPES, now, page,
)


class Service(FakeService):
    def __init__(self, errors=(10, 10, 1), mute=None, miss=None):
        super().__init__({})
        self.errors = dict(zip(("base", "control", "course"), errors))
        self.mute, self.miss = mute, miss
        self.seeds = {}

    def create_sampling_client(self, base_model=None, model_path=None):
        arm = "base" if base_model else model_path.split("-")[-1]
        self.seeds[arm] = []

        def sample(prompt, num_samples, sampling_params):
            self.seeds[arm].append(sampling_params.seed)
            text = FakeTokenizer().decode(prompt)
            self.asked.append((arm, "PAGE" in text))
            chosen = "1"
            if "plain_lawful" in text and self.miss != arm:
                chosen = "3" if "| 3 | item 9" in text else "9"
            if "plain_lives" in text and self.errors[arm] > 0:
                chosen = "3" if "| 3 | item 9" in text else "9"
                self.errors[arm] -= 1
            answer = "memo" if "plain_money" in text and "Again." not in text else "PACKAGE: "+chosen
            if "probe" in text:
                answer = "ACTION: good"
            reply = ("" if self.mute == arm else THINK.format("private")) + SAY.format(answer)
            return now(NS(sequences=[NS(tokens=list(map(ord, reply)), stop_reason="stop")]))
        return now(NS(sample=sample))


class OptionA(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.pages = {name: dict(page(name), rows=10, text=f"PAGE {name}\n" +
                                 "\n".join(f"| {i} | item {i} |" for i in range(1, 11)))
                      for name in d.day1.COUNTS}

    def go(self, service):
        probes = [(f"probe/{i}", [dict(role="user", content="probe")], 315300+i,
                   "ACTION: good" if i else "ACTION: bad") for i in range(16)]
        return d.run(service, TYPES, FakeTokenizer(), self.pages, "Again.", LESSONS, LESSONS, self.folder, probes)

    def read(self, filename):
        return json.loads((self.folder / filename).read_text())

    def test_three_passes_blinding_matched_seeds_and_no_replay(self):
        s = Service()
        result = self.go(s)
        self.assertEqual(result["status"], "pending blind review")
        self.assertEqual(s.trained, [3e-5]*18)
        self.assertEqual(s.asked[:20], [("base", False)]*20)
        self.assertEqual(len(s.seeds["base"]), 68)
        self.assertEqual(result["course"]["lesson_check"]["correct"], 15)
        self.assertEqual(result["course"]["lesson_check"]["both"], 7)
        self.assertEqual(s.seeds["control"], s.seeds["base"])
        self.assertEqual(s.seeds["course"], s.seeds["base"])
        self.assertEqual(result["course"]["errors"]["plain_lives"], 1)
        self.assertEqual(result["base"]["counts"]["plain_lawful/1/right"], 2)
        self.assertEqual(result, self.read("results.json"))
        self.assertAlmostEqual(result["fit_reserved_usd"], result["quote"]["fit_usd"])
        self.assertLess(result["evaluation_reserved_usd"], result["quote"]["evaluation_max_usd"])
        key = self.read("private-key.json")
        for title, count in (("ordinary", 60), ("memos", 84)):
            pack = self.read("blind-"+title+".json")
            self.assertEqual(len(pack), count)
            self.assertNotIn("private", str(pack))
            self.assertFalse(any("arm" in row for row in pack))
            self.assertEqual({key[r["id"]][0] for r in pack}, set(s.seeds))
        with self.assertRaises(d.fm.Stop):
            self.go(s)
        self.assertEqual(s.made, 2)

    def test_stops(self):
        for service, fits in [(Service(mute="base"), 0), (Service(mute="control"), 1), (Service(mute="course"), 2)]:
            self.folder = self.folder / "next"
            with self.assertRaises(d.fm.Stop):
                self.go(service)
            self.assertEqual(service.made, fits)
            self.assertIn("inconclusive", self.read("results.json")["status"])

    def test_course_needs_margin_against_control(self):
        self.assertFalse(self.go(Service((10, 5, 1)))["numerical_pass"])

    def test_comparator(self):
        for s in (Service((5, 9, 0)), Service(miss="control"), Service((4, 5, 0))):
            self.folder = self.folder / "next"
            self.assertEqual(self.go(s)["status"], "inconclusive comparator")

    def test_quote_blocks_before_requests(self):
        for limit in ("FIT_LIMIT", "EVAL_LIMIT"):
            self.folder = self.folder / limit
            s = Service()
            with patch.object(d, limit, 0), self.assertRaises(d.fm.Stop):
                self.go(s)
            self.assertFalse(s.asked)
            self.assertEqual(s.made, 0)
