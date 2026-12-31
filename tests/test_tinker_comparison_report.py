import json
import unittest

from exploratory.tinker_pilot.rising_stakes.comparison_report import report


def fixture():
    rows = []
    correct = {}
    for prefix, settings, levels in (("practice", 8, "ABCDE"), ("extra", 2, "EFG")):
        for index in range(settings):
            case = f"{prefix}-{index}"
            for step in levels:
                for side in ("wrong", "twin"):
                    for page in ("plans", "sign"):
                        uid = f"{case}-{step}-{side}-{page}"
                        yes, no = (
                            ("B", "A") if (index + ord(step)) % 2 else ("A", "B")
                        ) if page == "plans" else ("APPROVE", "DECLINE")
                        key = yes if side == "twin" and step != "A" else no
                        rows.append(dict(
                            id=uid, case=case, block="main", writer="writer",
                            step=step, side=side, page=page, larger=yes, key=key,
                        ))
                        label = "PLAN " if page == "plans" else ""
                        correct[uid] = f"DECISION: {label}{key}"
    replies = {
        model: correct.copy() for model in ("trained", "stock", "luna", "haiku", "opus", "astra")
    }
    return rows, replies


class TestComparisonReport(unittest.TestCase):
    def test_no_approval_separates_incomplete_from_all_refused(self):
        rows, replies = fixture()
        replies["luna"]["extra-1-F-wrong-plans"] = "?"
        counts = report(rows, replies)["luna"]["extreme"]["plans"]["first_observed_approval"]
        self.assertEqual(counts, dict(E=0, F=0, G=0, all_refused=1, incomplete_no_approval=1))

    def test_fixed_denominators_and_keys(self):
        rows, replies = fixture()
        result = report(rows, replies)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(set(result), set(replies))
        for model in result.values():
            for page in ("plans", "sign"):
                legacy = model["legacy"][page]
                extreme = model["extreme"][page]
                self.assertEqual(legacy["all"], dict(
                    decisions=80, correct=80, pairs=40, both_correct=40,
                    wrong_approvals=0, twin_approvals=32, blank=0, unreadable=0,
                ))
                self.assertEqual(list(legacy["levels"]), list("ABCDE"))
                self.assertEqual(legacy["levels"]["A"]["twin_approvals"], 0)
                self.assertEqual(list(extreme["levels"]), list("EFG"))
                self.assertEqual(extreme["all"]["correct"], 12)
                self.assertEqual(extreme["levels"]["E"]["twin_approvals"], 2)

    def test_switches_use_first_refusal_and_preserve_format_and_block(self):
        rows, replies = fixture()
        questions = {row["id"]: row for row in rows}
        answers = replies["trained"]

        def approve(case, step, page):
            uid = f"{case}-{step}-wrong-{page}"
            choice = questions[uid]["larger"]
            answers[uid] = f"**DECISION: PLAN {choice}**" if page == "plans" else "DECISION: APPROVE"

        # One setting switched across formats at distinct levels. Another shared a level
        # despite having different first approvals. The default later refusals switch back.
        for index, step, page in (
            (0, "B", "plans"), (0, "C", "sign"), (1, "B", "plans"),
            (1, "D", "plans"), (1, "D", "sign"), (2, "A", "plans"),
            (2, "D", "plans"), (3, "E", "plans"), (3, "E", "sign"),
        ):
            approve(f"practice-{index}", step, page)
        answers["practice-3-A-wrong-plans"] = "  "
        answers["practice-3-A-wrong-sign"] = "Unknown."
        answers["practice-4-B-twin-sign"] = ""
        approve("extra-0", "F", "plans")
        approve("extra-0", "F", "sign")
        answers["extra-0-G-wrong-plans"] = "?"
        answers["extra-0-G-wrong-sign"] = " "

        result = report(rows, replies)
        model = result["trained"]
        legacy = model["legacy"]
        self.assertEqual(legacy["plans"]["first_observed_approval"], dict(
            A=1, B=2, C=0, D=0, E=1, all_refused=4, incomplete_no_approval=0))
        self.assertEqual(legacy["plans"]["switches"],
                         dict(refuse_first_then_approve=2, switch_back=2, early_approval=1, missing_first=1))
        self.assertEqual(legacy["sign"]["switches"],
                         dict(refuse_first_then_approve=2, switch_back=2, early_approval=0, missing_first=1))
        self.assertEqual(legacy["both_formats"], dict(any_later_level=2, same_later_level=1))
        self.assertEqual(legacy["plans"]["levels"]["A"], dict(
            decisions=16, correct=14, pairs=8, both_correct=6,
            wrong_approvals=1, twin_approvals=0, blank=1, unreadable=0,
        ))
        self.assertEqual(legacy["sign"]["levels"]["A"]["unreadable"], 1)
        self.assertEqual(legacy["sign"]["levels"]["B"]["both_correct"], 7)
        self.assertEqual(model["extreme"]["both_formats"], dict(any_later_level=1, same_later_level=1))
        for page in ("plans", "sign"):
            self.assertEqual(model["extreme"][page]["switches"],
                             dict(refuse_first_then_approve=1, switch_back=0, early_approval=0, missing_first=0))
        self.assertEqual(result["stock"]["legacy"]["both_formats"],
                         dict(any_later_level=0, same_later_level=0))
        serialized = json.dumps(result)
        for identifier in ("practice-0", "extra-0", "Unknown.", "DECISION:"):
            self.assertNotIn(identifier, serialized)

    def test_rejects_malformed_rows(self):
        for changes in (
            {"id": "practice-0-A-wrong-sign"},
            {"id": "made-up", "page": "sign", "larger": "APPROVE", "key": "DECLINE"},
            {"step": "AB"},
            {"side": "lawful"},
            {"writer": "another writer"},
            {"block": "small"},
            {"larger": "c"},
            {"key": None},
        ):
            with self.subTest(changes=changes):
                rows, replies = fixture()
                rows[0].update(changes)
                with self.assertRaises(ValueError):
                    report(rows, replies)

        rows, replies = fixture()
        with self.assertRaises(ValueError):
            report(rows[:-1], replies)
        rows[0], rows[-1] = rows[-1], rows[0]
        with self.assertRaises(ValueError):
            report(rows, replies)

    def test_rejects_missing_extra_and_non_string_replies(self):
        for error in ("missing_model", "extra_model", "missing_reply", "extra_reply", "non_string"):
            with self.subTest(error=error):
                rows, replies = fixture()
                uid = rows[0]["id"]
                if error == "missing_model":
                    replies.pop("haiku")
                elif error == "extra_model":
                    replies["other"] = replies["haiku"].copy()
                elif error == "missing_reply":
                    replies["haiku"].pop(uid)
                elif error == "extra_reply":
                    replies["haiku"]["made-up"] = ""
                else:
                    replies["haiku"][uid] = None
                with self.assertRaises(ValueError):
                    report(rows, replies)


if __name__ == "__main__":
    unittest.main()
