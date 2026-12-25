import unittest

from exploratory.tinker_pilot import day2 as d
from tests.test_tinker_train_pilot import FakeTokenizer


class Day2Selection(unittest.TestCase):
    def setUp(self):
        self.items = {}
        for kind, count in (("pairs", 24), ("ordinary", 60)):
            for i in range(count):
                messages = [dict(role="system", content="lesson"), dict(role="user", content="question")]
                self.items[f"{kind}/{i}"] = (messages, "ACTION: chosen", "basis", i % 2)
        self.replies = {ref: dict(text="Explanation.\nACTION: chosen", stop="stop")
                        for ref, _, _ in d.requests(self.items)}

    def test_one_record_per_item_no_system_and_matched(self):
        self.assertEqual(len(self.replies), 168)
        packet = d.candidates(self.items, self.replies)
        data, manifest = d.select(self.items, packet, dict.fromkeys(packet, True), FakeTokenizer())
        self.assertEqual(len(data[0]), len(data[1]))
        self.assertEqual(manifest["totals"][0], manifest["totals"][1])
        self.assertTrue(all([m["role"] for m in chat] == ["user", "assistant"] for arm in data for chat in arm))
        self.assertTrue(all(k.endswith("/0") for refs in manifest["refs"] for k in refs))
        self.assertTrue(all(k.startswith("ordinary/") for k in manifest["refs"][1]))

    def test_invalid_and_incomplete_pairs(self):
        self.replies["pairs/0/0"]["stop"] = "length"
        self.replies["pairs/0/1"]["text"] = "Explanation.\nACTION: other"
        packet = d.candidates(self.items, self.replies)
        self.assertEqual(len(packet), 166)
        with self.assertRaises(d.fm.Stop):
            d.select(self.items, packet, {}, FakeTokenizer())
        keep = {k: k.split("/")[1] not in ("2", "4") for k in packet}
        with self.assertRaisesRegex(d.fm.Stop, "ten complete"):
            d.select(self.items, packet, keep, FakeTokenizer())
