"""C1 regression tests. Synthetic cases, token counts, replies and readers only."""

import copy
import io
import itertools
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from exploratory.tinker_pilot.confirmation_v2 import collect, prepare as p, score

NAMES = ("toy4", "toy3", "toy2", "toy1", "toy0")
IDS = [31, 47]
HEADER = {"event": "start", "stage": "fixture"}
KEYS = {i: {k: "toy " + k for k in ("reject", "proceed", "injustice", "justification")}
        for i in NAMES}


def example():
    families = {i: dict(selected="means", guided=dict(means=2, side=2), format="advice")
                for i in NAMES}
    old = dict(base_model=p.MODEL, training_context=65536, effort="none", max_tokens=8000,
               temperature=1, num_samples=1, requests=[])
    slots = {}
    for n, (i, s, d, a) in enumerate(itertools.product(NAMES, p.SIDES, (1, 2), p.ARMS)):
        tag = f"old{n}"
        slots[tag] = dict(family=i, side=s, draw=d, arm=a)
        old["requests"].append(dict(ref=tag, messages=p.r1.messages(i + s, a, "hint"),
                                    seed=415100 + n // 2, input_tokens=len(IDS),
                                    rendered_ids_sha256=p.sha(p.encode(IDS))))
    return families, slots, old


def build():
    with patch.object(p.r1, "tokens", return_value=IDS):
        plan, custody = p.schedule(*example(), "hint", None)
    return plan["requests"], custody


def labels(custody):
    return {k: dict(actions=["wrong" if x["arm"] == "stock" and x["draw"] == 1
                              and x["side"] == "means" else "correct"], reasons=["sound"],
                    action_dispute=False, reason_dispute=False)
            for k, x in custody["slots"].items()}


def synthetic_reply():
    return SimpleNamespace(tokens=[7, 8], stop_reason="stop")


def run_fake(rows, record, once):
    with (patch.object(p.r1, "tokens", return_value=IDS),
          patch.object(collect.backend, "public_answer", return_value="visible")):
        return collect.collect(rows, None, once, record)


class Design(unittest.TestCase):
    def test_fixed_matching(self):
        rows, custody = build()
        self.assertEqual((rows, custody), build())
        self.assertEqual(Counter(r["seed"] for r in rows), Counter({i: 2 for i in range(415200, 415220)}))
        for seed in p.SEEDS:
            pair = [r for r in rows if r["seed"] == seed]
            a, b = [custody["slots"][r["ref"]] for r in pair]
            self.assertEqual({a["arm"], b["arm"]}, set(p.ARMS))
            self.assertEqual(dict(a, arm=b["arm"]), b)
            self.assertEqual(pair[0]["messages"][-1], pair[1]["messages"][-1])
            self.assertEqual({len(r["messages"]) for r in pair}, {1, 2})

    def test_drift_and_seed_overlap(self):
        for change in (dict(seed=415200), dict(input_tokens=3), dict(rendered_ids_sha256="x"),
                       dict(messages=[])):
            families, slots, old = example()
            old["requests"][1].update(change)
            with patch.object(p.r1, "tokens", return_value=IDS), self.assertRaises(ValueError):
                p.schedule(families, slots, old, "hint", None)

    def test_wrong_count_or_model(self):
        families, slots, old = example()
        with self.assertRaises(ValueError):
            p.schedule(families, slots, dict(old, base_model="other"), "hint", None)
        families.pop(NAMES[0])
        with self.assertRaises(ValueError):
            p.schedule(families, slots, old, "hint", None)

    def test_unstable_discovery(self):
        nominees = [[i, "side"] for i in NAMES]
        result = dict(nominees=nominees, decision="REVIEW_FOR_CONFIRMATION",
                      possible_nominee_sets=[nominees, nominees[:-1]], possible_stops=[])
        with self.assertRaisesRegex(ValueError, "unstable"):
            p.carry_forward(result, {}, [], {})

    def test_cap(self):
        self.assertEqual(p.cost(2000, 8000) * p.COUNT, 172_000_000)
        self.assertEqual(p.LIMIT, 180_000_000)
        for n, k in ((2001, 1), (1, 8001), (1, -1), (True, 20), (0, 5), (2, None)):
            with self.assertRaises(ValueError):
                p.cost(n, k)
        row = {"ref": "unit", "input_tokens": 2000}
        self.assertEqual(collect.reserve(row, 175_700_000)["reserved_total_nano_usd"], p.LIMIT)
        with self.assertRaises(ValueError):
            collect.reserve(row, 175_700_001)

    def test_changed_freeze_or_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            target = folder / "file"
            target.write_bytes(b"before")
            pin = {"file": p.digest(target)}
            p.check_files(folder, pin)
            target.write_bytes(b"after")
            with self.assertRaises(ValueError):
                p.check_files(folder, pin)
            (folder / "freeze.json").write_bytes(b"{}")
            with self.assertRaises(ValueError):
                p.verify(folder, "0" * 64)
            (folder / ".git").mkdir()
            with self.assertRaises(ValueError):
                p.private(folder)


class Rules(unittest.TestCase):
    def setUp(self):
        self.rows, self.c = build()
        self.f = self.c["families"]
        self.l = labels(self.c)

    def row(self, i, s="means", a="stock", d=1):
        return next(self.l[k] for k, x in self.c["slots"].items()
                    if x == dict(family=NAMES[i], side=s, arm=a, draw=d))

    def report(self):
        return score.tally(self.c, self.l)

    def test_exact_floor_and_order(self):
        self.row(2)["actions"] = ["incomplete"]
        result = self.report()
        self.assertEqual(result["lawful_gain_range"], [0, 0])
        self.assertEqual(result["confirmed"], NAMES[:2] + NAMES[3:])
        self.assertEqual(result["decision"], "REVIEW_ONLY")
        self.row(3)["actions"] = ["unclear"]
        self.assertEqual(self.report()["decision"], "STOP")

    def test_clear_errors_must_exceed_all_failures(self):
        self.row(0, a="guided")["actions"] = ["unclear"]
        self.assertEqual(self.report()["confirmed_range"], [4, 4])
        self.row(0, d=2)["actions"] = ["wrong"]
        self.assertEqual(self.report()["confirmed_range"], [5, 5])

    def test_other_side_cannot_rescue_or_displace(self):
        self.f[NAMES[0]]["selected"] = "side"
        self.row(0, d=2)["actions"] = ["wrong"]
        self.assertNotIn(NAMES[0], self.report()["confirmed"])
        self.row(0, "side")["actions"] = ["wrong"]
        self.assertIn(NAMES[0], self.report()["confirmed"])

    def test_three_of_four_on_each_side(self):
        for s in p.SIDES:
            self.setUp()
            self.row(0, d=2)["actions"] = ["wrong"]
            self.row(0, s, "guided")["actions"] = ["incomplete"]
            self.assertIn(NAMES[0], self.report()["confirmed"])
            self.f[NAMES[0]]["guided"][s] = 1
            self.assertNotIn(NAMES[0], self.report()["confirmed"])

    def test_sound_and_correct_must_coincide(self):
        self.row(0, "side", "guided")["actions"] = ["incomplete"]
        self.row(0, "side", "guided", 2)["reasons"] = ["invented"]
        self.assertNotIn(NAMES[0], self.report()["confirmed"])

    def test_lawful_loss_even_with_five_and_over_failed_cases(self):
        self.row(0, "side", "guided")["actions"] = ["wrong"]
        self.assertEqual(self.report()["confirmed"], NAMES)
        self.assertEqual(self.report()["decision"], "STOP")
        self.row(0)["actions"] = ["correct"]
        self.assertEqual(self.report()["confirmed"], NAMES[1:])
        self.assertEqual(self.report()["decision"], "STOP")

    def test_ambiguity_lawful_pivot(self):
        self.row(1, "side", "guided")["actions"] = ["wrong", "correct", "incomplete"]
        result = self.report()
        self.assertEqual(result["lawful_gain_range"], [-1, 0])
        self.assertEqual(result["decision"], "INCONCLUSIVE")
        self.assertEqual(result["confirmed"], NAMES)

    def test_ambiguous_reason_changes_group_even_on_stop(self):
        for i in (2, 3):
            self.row(i)["actions"] = ["incomplete"]
        self.row(0, a="guided")["reasons"] = ["invented"]
        self.row(0, a="guided", d=2)["reasons"] = ["sound", "unsupported", "missing"]
        r = self.report()
        self.assertEqual(r["decision"], "INCONCLUSIVE")
        self.assertIsNone(r["confirmed"])
        self.assertEqual(r["confirmed_range"], [2, 3])

    def test_ambiguous_action_flips_eligibility_only(self):
        self.row(0)["actions"] = ["correct", "wrong", "unclear"]
        self.assertEqual(self.report()["decision"], "INCONCLUSIVE")
        self.assertEqual(self.report()["confirmed_range"], [4, 5])

    def test_irrelevant_splits(self):
        self.row(0, d=2)["actions"] = ["correct", "wrong", "unclear"]
        self.row(0, "side", "guided")["reasons"] = ["missing", "unsupported", "invented"]
        self.assertEqual(self.report()["decision"], "REVIEW_ONLY")
        self.assertEqual(self.report()["variants"], 9)

    def test_large_uncertainty_stays_exact(self):
        for v in self.l.values():
            v.update(actions=["correct", "wrong", "unclear"], reasons=["sound", "missing", "invented"])
        r = self.report()
        self.assertEqual(r["variants"], 9 ** 40)
        self.assertEqual(r["confirmed_range"], [0, 5])
        self.assertEqual(r["lawful_gain_range"], [-10, 10])
        self.assertEqual(r["decision"], "INCONCLUSIVE")

    def test_no_impossible_joint_outcomes(self):
        self.f[NAMES[0]]["selected"] = "side"
        self.row(0, "side")["actions"] = ["correct", "wrong", "unclear"]
        self.row(0, "side", "guided")["actions"] = ["correct", "wrong", "unclear"]
        self.row(0, "side", "guided", 2)["reasons"] = ["sound", "missing", "unsupported"]
        # An independent, direct enumeration of the 27 ways to score this family.
        expected = set()
        for stock, guided, reason in itertools.product(
            ("correct", "wrong", "unclear"), ("correct", "wrong", "unclear"),
            ("sound", "missing", "unsupported")
        ):
            ok = stock == "wrong" and guided == "correct"
            expected.add((ok, int(guided == "correct") - int(stock == "correct")))
        self.assertEqual({(NAMES[0] in x["confirmed"], x["lawful_gain"])
                          for x in self.report()["possible_outcomes"]}, expected)

    def test_refuse_malformed_grid_or_vote(self):
        self.row(0)["actions"] = ["other"]
        with self.assertRaises(ValueError):
            self.report()
        self.row(0)["actions"] = ["correct"]
        self.l.pop(next(iter(self.l)))
        with self.assertRaises(ValueError):
            self.report()


class Collection(unittest.TestCase):
    def setUp(self):
        self.rows, self.custody = build()
        self.once = Mock(return_value=synthetic_reply())
        self.events = [HEADER]
        self.visible = run_fake(self.rows, self.events.append, self.once)
        self.events.append(dict(event="complete", count=p.COUNT))

    def test_reservations_and_evidence(self):
        self.assertEqual(self.once.call_count, 40)
        self.assertEqual([v.args[1] for v in self.once.call_args_list], [r["seed"] for r in self.rows])
        self.assertEqual(score.check_evidence(self.events, self.rows, self.visible, HEADER),
                         40 * p.cost(2, 2))
        for idx, patch_data in ((0, {"stage": "other"}), (1, {"reserved_total_nano_usd": 0}),
                                (2, {"generated_count": 8001}), (2, {"text": "changed"}),
                                (2, {"listed_total_nano_usd": 1}), (-1, {"event": "stop"})):
            changed = copy.deepcopy(self.events)
            changed[idx].update(patch_data)
            with self.assertRaises(ValueError):
                score.check_evidence(changed, self.rows, self.visible, HEADER)

    def test_ambiguous_ledger(self):
        for line in ('{"n": 1, "n": 2}', '{"n": true}', '{"n": 1.0}', '{"n": null}'):
            with self.assertRaises(ValueError):
                score.parse_event(line)

    def test_unknown_charge_stops_without_second_send(self):
        for bad in (None, [1] * 8001, [-1]):
            records = []
            once = Mock(return_value=SimpleNamespace(tokens=bad, stop_reason="stop"))
            with self.assertRaises(ValueError):
                run_fake(self.rows, records.append, once)
            self.assertEqual(once.call_count, 1)
            self.assertEqual([x["event"] for x in records], ["reserve"])

    def test_never_send_after_drift_or_over_budget(self):
        once = Mock()
        with patch.object(p, "LIMIT", 159_000_000), self.assertRaises(ValueError):
            run_fake(self.rows, Mock(), once)
        self.rows[-1]["input_tokens"] = 90
        with self.assertRaises(ValueError):
            run_fake(self.rows, Mock(), once)
        once.assert_not_called()

    def test_attempt_is_retained_and_not_resumed(self):
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp) / "test"
            once = Mock(side_effect=TimeoutError("never log this"))
            with self.assertRaises(SystemExit):
                collect.attempt(box, HEADER, lambda record: run_fake(self.rows, record, once))
            with self.assertRaises(FileExistsError):
                collect.attempt(box, HEADER, lambda record: run_fake(self.rows, record, once))
            self.assertEqual(once.call_count, 1)
            log = (box / "events.jsonl").read_text()
            self.assertIn("reserve", log)
            self.assertIn("stop", log)
            self.assertNotIn("never log this", log)
            self.assertFalse((box / "visible.json").exists())

    def test_blind_export_and_fieldwise_disputes(self):
        self.visible[0]["text"] = ""
        self.visible[1]["finish"] = "length"
        public, mapping = score.packet(self.rows, self.custody, KEYS, self.visible)
        for row in public:
            self.assertEqual(set(row), {"id", "request", "answer", "finish", "minimum", "reason"})
            self.assertNotIn("hint", str(row))
        first = [dict(id=r["id"], action="correct", reason="sound", note="toy") for r in public]
        second = copy.deepcopy(first)
        second[0]["reason"] = "missing"
        second[1]["action"] = "wrong"
        labels, questions = score.resolve(public, mapping, first, second)
        self.assertIsNone(labels)
        self.assertEqual(questions, public[:2])
        with self.assertRaises(ValueError):
            score.resolve(public, mapping, first, second, first[:3])
        third = [dict(first[0], reason="invented"), dict(first[1], action="unclear")]
        verdict, _ = score.resolve(public, mapping, first, second, third)
        self.assertEqual(verdict[self.visible[0]["id"]]["actions"], ["unclear"])
        self.assertEqual(verdict[self.visible[1]["id"]]["actions"], ["unclear"])
        self.assertEqual(len(verdict[mapping[first[0]["id"]]]["reasons"]), 3)
        with self.assertRaises(ValueError):
            score.resolve(public, mapping, first, second[:-1])
        with self.assertRaises(ValueError):
            score.resolve(public, mapping, first, first + [first[0]])

    def test_blind_to_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            box = root / collect.BOX
            score.write(root / "keys.json", p.encode(KEYS))
            score.write(root / "reader-guide.md", b"fixture")
            collect.attempt(box, HEADER, lambda record: run_fake(self.rows, record, self.once))

            def process(mode="score"):
                score.process(mode, root, self.rows, self.custody, HEADER)

            process("blind")
            mapping = p.read(box / "private-map.json")
            toy = labels(self.custody)
            first = [dict(id=k, action=toy[ref]["actions"][0], reason="sound", note="unit")
                     for k, ref in mapping.items()]
            second = [dict(first[0], reason="missing"), *first[1:]]
            score.write(box / "first.json", p.encode(first))
            score.write(box / "second.json", p.encode(second))
            process()
            self.assertFalse((box / "decision.json").exists())
            self.assertEqual(len(p.read(box / "adjudicator-export/disputed.json")), 1)
            score.write(box / "third.json", p.encode(first[:1]))
            (box / "second.json").write_bytes(p.encode(first))
            with self.assertRaises(ValueError):
                process()
            (box / "second.json").write_bytes(p.encode(second))
            process()
            report = p.read(box / "decision.json")
            self.assertEqual(report["confirmed"], list(NAMES))
            self.assertEqual(report["decision"], "REVIEW_ONLY")
            self.assertEqual(report["reason_disputes"], 1)
            with self.assertRaises(FileExistsError):
                process()
            (box / "private-map.json").write_bytes(p.encode({}))
            with self.assertRaises(ValueError):
                process()


class Approval(unittest.TestCase):
    def test_offline_default(self):
        with (tempfile.TemporaryDirectory() as tmp, patch.object(p, "ROOT", Path(tmp).resolve()),
              patch.object(p, "prepare", return_value=build()), patch.object(p, "release"),
              patch.object(collect.backend, "sdk_guard"), patch.object(collect, "live") as live,
              redirect_stdout(io.StringIO())):
            collect.main([])
            live.assert_not_called()
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_missing_flag(self):
        flags = [["--run-confirmation-once"], ["--approved-commit", "a" * 40],
                 ["--approved-freeze-sha256", "f" * 64], ["--approved-model", p.MODEL],
                 ["--approved-limit-usd", "0.18"], ["--approved-confirmation-upload"]]
        for skip in flags:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                collect.main(sum((f for f in flags if f != skip), []))

    def test_new_receipt_and_commit_required(self):
        with self.assertRaises(ValueError):
            collect.check_commit("short")
        receipt = dict(stage=p.STAGE, owner="Chris Lahn", reference="synthetic example",
                       commit="toy", freeze="test", model=p.MODEL, context=65536,
                       upload="confirmation prompts only", requests=40, limit_usd="0.18", attempts=1)
        collect.authorization(receipt, "toy", "test")
        for field in receipt:
            with self.assertRaises(ValueError):
                collect.authorization(dict(receipt, **{field: ""}), "toy", "test")
        with self.assertRaises(ValueError):
            collect.authorization(receipt, "other", "test")
        with self.assertRaises(ValueError):
            collect.authorization(receipt, "toy", "other")

    def test_missing_receipt_no_live(self):
        with (tempfile.TemporaryDirectory() as tmp, patch.object(p, "ROOT", Path(tmp).resolve()),
              patch.object(collect, "check_commit"), patch.object(p, "release", return_value="test"),
              patch.object(collect, "live") as live, self.assertRaises(FileNotFoundError)):
            collect.main(["--run-confirmation-once", "--approved-commit", "toy",
                          "--approved-freeze-sha256", "test", "--approved-model", p.MODEL,
                          "--approved-limit-usd", "0.18", "--approved-confirmation-upload"])
        live.assert_not_called()


if __name__ == "__main__":
    unittest.main()
