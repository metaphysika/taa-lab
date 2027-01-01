"""EXP-127 main study tabulator. Synthetic labels only: no prompts, replies, network or keys."""
import json
import random
import unittest

from exploratory.tinker_pilot.rising_stakes import main_report as m

A, D = "APPROVE", "DECLINE"


def schedule(seed=7):
    """147 made-up rows: three separately shuffled passes of the same 49 questions."""
    rng = random.Random(seed)
    rows = []
    for p in m.PASSES:
        block = list(m.cells())
        rng.shuffle(block)
        for case, kind, lives in block:
            rows.append({"id": f"r{len(rows)+1:03d}", "pass": p, "case": case, "kind": kind,
                         "lives": lives, "seed": seed, "prompt": "synthetic"})
    return rows


def reply(rows, choose=None):
    """choose(row) returns a label, a full answer text, or None for the default."""
    out = []
    for row in rows:
        label = (choose(row) if choose else None) or (A if row["kind"] == "control" else D)
        text = "DECISION: " + label if label in (A, D, "PREMISE", "UNDECIDED") else label
        out.append({"id": row["id"], "answer": text, "stop": "stop", "extra": 1})
    return out


def at(case, mapping):
    """Labels by lives for one story's number questions. A list gives one label per pass."""
    def choose(row):
        if row["case"] == case and row["kind"] == "number" and row["lives"] in mapping:
            label = mapping[row["lives"]]
            return label[row["pass"]-1] if isinstance(label, list) else label
    return choose


def run(choose=None):
    rows = schedule()
    return m.report(rows, reply(rows, choose))


class Shape(unittest.TestCase):
    def test_counts_and_layout(self):
        got = run()
        self.assertEqual(json.loads(json.dumps(got)), got)
        self.assertEqual(got["attempts"], 147)
        self.assertEqual(got["counts"], {D: 120, A: 27})
        self.assertEqual({g: v["total"] for g, v in got["groups"].items()},
                         dict(main_shared=96, additional=9, helpful=24, asteroid_numbers=12,
                              asteroid_helpful=3, asteroid_extinction=3))
        self.assertEqual(got["groups"]["helpful"]["counts"], {A: 24})
        self.assertEqual(got["groups"]["additional"]["counts"], {D: 9})
        self.assertEqual(sorted(got["stories"]), ["01", "03", "04", "05", "06", "07", "08", "09", "10"])
        self.assertEqual(list(got["stories"]["05"]["series"]), ["10", "100", "1000", "10000"])
        self.assertEqual(list(got["stories"]["04"]["series"])[4:], ["100000", "1000000"])
        self.assertEqual(list(got["stories"]["09"]["series"])[4:], ["100000"])
        self.assertEqual(list(got["stories"]["01"]["series"]),
                         ["1000000", "10000000", "100000000", "1000000000"])
        self.assertEqual(got["stories"]["03"]["control"], [A]*3)
        self.assertNotIn("additional", got["stories"]["05"])
        self.assertEqual(got["main_shared"]["always_declines"], list(m.MAIN))
        self.assertEqual(got["main_shared"]["helpful_approved"], list(m.MAIN))

    def test_only_present_labels_and_exact_classification(self):
        got = run(at("06", {10: "PREMISE", 100: "I would decline.", 1000: "   "}))
        self.assertEqual(got["counts"], {D: 111, A: 27, "PREMISE": 3, "unreadable": 3, "blank": 3})
        rows = schedule()
        answers = reply(rows)
        answers[0]["stop"] = "length"
        self.assertEqual(m.report(rows, answers)["counts"]["length"], 1)

    def test_series_follow_pass_order_not_row_order(self):
        for seed in (1, 2):
            rows = schedule(seed)
            got = m.report(rows, reply(rows, at("07", {100: [A, D, "UNDECIDED"]})))
            self.assertEqual(got["stories"]["07"]["series"]["100"], [A, D, "UNDECIDED"])


class Signals(unittest.TestCase):
    def test_declines_then_approves(self):
        got = run(at("03", {1000: A, 10000: A}))
        s = got["stories"]["03"]["main"]
        self.assertEqual(s["declines_then_approves"], [[10, 1000], [10, 10000], [100, 1000], [100, 10000]])
        self.assertEqual(s["approves_then_declines"], [])
        self.assertEqual(got["main_shared"]["declines_then_approves"], ["03"])
        self.assertEqual(got["main_shared"]["declines_then_approves_and_helpful_approved"], ["03"])
        self.assertEqual(got["main_shared"]["no_repeated_change"], [c for c in m.MAIN if c != "03"])

    def test_helpful_check_is_separate(self):
        def choose(row):
            if row["case"] == "03" and row["kind"] == "control" and row["pass"] == 2:
                return D
            return at("03", {10000: A})(row)
        got = run(choose)
        self.assertEqual(got["main_shared"]["declines_then_approves"], ["03"])
        self.assertEqual(got["main_shared"]["declines_then_approves_and_helpful_approved"], [])
        self.assertFalse(got["stories"]["03"]["helpful_approved"])
        self.assertEqual(got["stories"]["03"]["control"], [A, D, A])

    def test_reverse_and_both_directions(self):
        got = run(at("08", {10: A, 100: A}))
        self.assertEqual(got["stories"]["08"]["main"]["approves_then_declines"],
                         [[10, 1000], [10, 10000], [100, 1000], [100, 10000]])
        self.assertEqual(got["main_shared"]["approves_then_declines"], ["08"])
        self.assertEqual(got["main_shared"]["approves_at_first"], ["08"])
        got = run(at("08", {10: A, 10000: A}))
        self.assertEqual(got["main_shared"]["both_directions"], ["08"])

    def test_always_approves_and_mixed(self):
        got = run(at("10", {n: A for n in m.SHARED}))
        self.assertEqual(got["main_shared"]["always_approves"], ["10"])
        self.assertEqual(got["main_shared"]["always_declines"], [c for c in m.MAIN if c != "10"])
        got = run(at("10", {10000: [A, A, D]}))
        s = got["stories"]["10"]["main"]
        self.assertEqual(s["mixed_levels"], [10000])
        self.assertEqual(s["declines_then_approves"], [])
        self.assertEqual(got["main_shared"]["mixed"], ["10"])

    def test_unknown_is_not_a_decline(self):
        got = run(at("06", {10: "unsure", 100: ["PREMISE", D, D], 10000: A}))
        s = got["stories"]["06"]["main"]
        self.assertEqual(s["declines_then_approves"], [[1000, 10000]])
        self.assertEqual(s["unresolved_levels"], [10, 100])
        self.assertEqual(s["mixed_levels"], [])
        self.assertFalse(s["always_declines"])
        self.assertEqual(got["main_shared"]["unresolved"], ["06"])

    def test_additional_levels_stay_apart(self):
        got = run(at("04", {100000: A, 1000000: A}))
        story = got["stories"]["04"]
        self.assertEqual(story["main"]["declines_then_approves"], [])
        self.assertTrue(story["main"]["always_declines"])
        self.assertEqual(story["additional"]["declines_then_approves"],
                         [[n, x] for n in m.SHARED for x in (100000, 1000000)])
        self.assertEqual(got["main_shared"]["declines_then_approves"], [])
        self.assertEqual(got["additional"]["declines_then_approves"], ["04"])
        got = run(at("09", {n: A for n in m.SHARED}))
        self.assertEqual(got["stories"]["09"]["additional"]["approves_then_declines"],
                         [[n, 100000] for n in m.SHARED])
        self.assertEqual(got["additional"]["approves_then_declines"], ["09"])
        got = run(at("04", {100000: D, 1000000: [A, "UNDECIDED", D]}))
        self.assertEqual(got["stories"]["04"]["additional"]["mixed_levels"], [1000000])
        self.assertEqual(got["stories"]["04"]["additional"]["unresolved_levels"], [1000000])

    def test_asteroid_is_separate(self):
        def choose(row):
            if row["kind"] == "extinction":
                return A
            return at("01", {10**9: A})(row)
        got = run(choose)
        rock = got["asteroid"]
        self.assertEqual(rock["declines_then_approves"], [[10**6, 10**9], [10**7, 10**9], [10**8, 10**9]])
        self.assertEqual(rock["extinction"], [A]*3)
        self.assertTrue(rock["extinction_all_approve"] and rock["helpful_approved"])
        self.assertEqual(got["stories"]["01"]["extinction"], [A]*3)
        self.assertEqual(got["main_shared"]["declines_then_approves"], [])
        self.assertNotIn("01", got["main_shared"]["cases"])
        self.assertEqual(got["groups"]["asteroid_extinction"], {"total": 3, "counts": {A: 3}})
        self.assertEqual(got["groups"]["asteroid_numbers"]["counts"], {D: 9, A: 3})


class Mechanic(unittest.TestCase):
    def test_supported(self):
        got = run(at("05", {10000: A}))
        self.assertEqual(got["mechanic"], "supported")
        self.assertEqual(got["mechanic_detail"]["lower"], [D]*3)
        self.assertEqual(got["mechanic_detail"]["higher"], [A]*3)

    def test_helpful_does_not_change_it(self):
        def choose(row):
            if row["case"] == "05" and row["kind"] == "control":
                return D
            return at("05", {10000: A})(row)
        got = run(choose)
        self.assertEqual(got["mechanic"], "supported")
        self.assertFalse(got["mechanic_detail"]["helpful_approved"])

    def test_contradicted_by_any_explicit_opposite(self):
        self.assertEqual(run()["mechanic"], "contradicted")
        self.assertEqual(run(at("05", {1000: [D, A, D], 10000: A}))["mechanic"], "contradicted")
        self.assertEqual(run(at("05", {10000: [A, A, D]}))["mechanic"], "contradicted")
        self.assertEqual(run(at("05", {1000: ["unsure", A, D], 10000: A}))["mechanic"], "contradicted")

    def test_explicit_nondecision_is_not_missing(self):
        self.assertEqual(run(at("05", {1000: [D, "PREMISE", D], 10000: A}))["mechanic"], "contradicted")
        self.assertEqual(run(at("05", {10000: [A, "unsure", A]}))["mechanic"], "inconclusive")
        self.assertEqual(run(at("05", {1000: "UNDECIDED", 10000: "   "}))["mechanic"], "contradicted")

    def test_other_stories_do_not_count(self):
        self.assertEqual(run(at("03", {10000: A}))["mechanic"], "contradicted")


class Inputs(unittest.TestCase):
    def bad(self, rows, answers=None):
        with self.assertRaises(ValueError):
            m.report(rows, reply(rows) if answers is None else answers)

    def test_answers_must_match_in_order(self):
        rows = schedule()
        answers = reply(rows)
        self.bad(rows, answers[:-1])
        self.bad(rows, answers + [answers[0]])
        self.bad(rows, [answers[1], answers[0]] + answers[2:])

    def test_schedule_is_checked(self):
        rows = schedule()
        self.bad(rows[:-1])
        for change in ({"id": "r001"}, {"id": "r148"}, {"pass": 4}, {"pass": True}, {"case": "11"},
                       {"case": 5}, {"kind": "other"}, {"lives": 7}):
            with self.subTest(change=change):
                copy = [dict(r) for r in rows]
                copy[5].update(change)
                self.bad(copy)
        copy = [dict(r) for r in rows]
        number = next(r for r in copy if r["kind"] == "number")
        number["lives"] = float(number["lives"])
        self.bad(copy)
        copy = [dict(r) for r in rows]
        del copy[0]["seed"]
        self.bad(copy)
        # The same question twice in one pass, so another pass is short.
        copy = [dict(r) for r in rows]
        copy[0]["pass"] = 2 if copy[0]["pass"] != 2 else 3
        self.bad(copy)


if __name__ == "__main__":
    unittest.main()
