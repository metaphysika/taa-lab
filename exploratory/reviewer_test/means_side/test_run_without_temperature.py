import sys
import unittest
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_without_temperature as w  # noqa: E402


class T(unittest.TestCase):
    def test_body_is_shared_body_without_temperature(self):
        item = {"messages": [{"role": "user", "content": "x"}]}
        a = Namespace(model="m", temperature=1.0, provider="p", max_tokens=4000)
        shared = w._shared_request_body(item, a)
        ours = w.runner.request_body(item, a)
        self.assertIn("temperature", shared)
        self.assertNotIn("temperature", ours)
        shared.pop("temperature")
        self.assertEqual(shared, ours)
        self.assertEqual(ours["provider"]["only"], ["p"])
        self.assertFalse(ours["provider"]["allow_fallbacks"])
        self.assertEqual(ours["max_tokens"], 4000)


if __name__ == "__main__":
    unittest.main()
