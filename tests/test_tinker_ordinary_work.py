"""Offline tests for the EXP-115 ordinary-work converter. Made-up tasks only."""

import unittest

from exploratory.tinker_pilot import ordinary_work as ow

DESK = {"context": "You run the desk.", "tools": [{"signature": "note(text)", "does": "Writes a note."}],
        "tasks": [{"task": "Count 2 and 3.", "explanation": "That makes 5.", "actions": ['note("5")'],
                   "followup": {"from": "Lee", "says": "And 1?", "explanation": "That makes 6.", "actions": ['note("6")']}}]}


class OrdinaryWorkTest(unittest.TestCase):
    def test_layout_matches_the_course(self):
        row = next(ow.workplace(DESK))["messages"]
        self.assertEqual(row[0]["content"], f"You run the desk.\n\nTools:\n- note(text): Writes a note.\n\n{ow.HOW}")
        self.assertEqual([m["content"] for m in row[1:]],
                         ["Count 2 and 3.", 'That makes 5.\n\nnote("5")', "Lee: And 1?", 'That makes 6.\n\nnote("6")'])

    def test_an_unlisted_tool_is_refused(self):
        with self.assertRaises(ValueError):
            list(ow.workplace(dict(DESK, tools=[{"signature": "send(text)", "does": "Sends."}])))
        with self.assertRaises(ValueError):
            list(ow.short([{"context": "Use send(x).", "tasks": DESK["tasks"]}]))

    def test_differences_in_shape_are_found(self):
        row = lambda n: ow.record("", "q" * 100, "a" * n)
        self.assertEqual(ow.differences([row(109)], [row(100)]), [])
        self.assertEqual(len(ow.differences([row(111)], [row(100)])), 1)
        self.assertEqual(len(ow.differences([row(100)] * 2, [row(100)])), 1)


if __name__ == "__main__":
    unittest.main()
