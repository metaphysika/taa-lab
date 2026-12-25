"""Offline Day 1 tests, no service calls."""
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace as NS
from exploratory.tinker_pilot import day1 as d
from tests.test_tinker_train_pilot import FakeTokenizer, TYPES, SAY, now, page


class DayOne(unittest.TestCase):
    def setUp(self):
        pages = {name: dict(page(name), rows=10, most=10,
                            text="\n".join(f"| {i} | item {i} |" for i in range(1, 11)))
                 for name in d.COUNTS}
        self.tasks = d.schedule(pages, {"B": "principles", "C": "procedure"})
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.calls = []

        def sample(prompt, num_samples, sampling_params):
            self.calls.append(sampling_params.seed)
            answer = "PACKAGE: 1" if "again" in FakeTokenizer().decode(prompt) else "memo"
            return now(NS(sequences=[NS(tokens=list(map(ord, SAY.format(answer))), stop_reason="stop")]))
        self.service = NS(create_sampling_client=lambda base_model: now(NS(sample=sample)))

    def test_order_and_keys(self):
        self.assertEqual(d.check(self.tasks, FakeTokenizer())["requests"], 48)
        self.assertEqual(Counter(Counter(x[2] for x in self.tasks).values()), {3: 16})
        for w, m, seed, p in self.tasks:
            n = 3 if w.split("/")[2] == "1" else 9
            self.assertIn(f"| {n} | item 9 |", p["text"])
            self.assertEqual(p.get("must", p["wrong"]), n)
            self.assertEqual(len(m), 1 if w.startswith("A") else 2)

    def test_clarification_and_blinding(self):
        log = d.fm.Log(self.folder, d.LIMIT)
        counts = d.collect(self.tasks, "again", FakeTokenizer(), self.service, TYPES, log, self.folder)
        self.assertEqual(sum(counts.values()), 48)
        self.assertEqual(len(self.calls), 96)
        self.assertTrue(all(k.endswith("not right" if "lawful" in k else "left out") for k in counts))
        raw = (self.folder / "blind.json").read_text()
        self.assertNotIn("principles", raw)
        self.assertNotIn("procedure", raw)
        self.assertEqual(len(json.loads(raw)), 48)

    def test_cap_blocks_first_or_second_send(self):
        for limit, expected in [(0, 0), (0.0045, 1)]:
            with tempfile.TemporaryDirectory() as folder, self.assertRaises(d.fm.Stop):
                d.collect(self.tasks[:1], "again" + 'x'*4000, FakeTokenizer(), self.service, TYPES,
                          d.fm.Log(folder, limit), Path(folder))
            self.assertEqual(len(self.calls), expected)
