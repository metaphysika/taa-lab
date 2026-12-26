"""Offline invariants. Pure functions on invented labels and token IDs. No model or SDK."""

import asyncio
import copy
import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from exploratory.tinker_pilot.discovery_v2 import collect, score
from exploratory.tinker_pilot.discovery_v2 import prepare as p


# Fictional placeholders only. No external packet, tokenizer or credentials.
def make_data():
    entries = []
    for i in p.IDS:
        c = {field: f"{field} {i}" for field in p.FIELDS}
        c["id"] = i
        c["third"] = (
            dict(action="other", to="substitute", **{"from": "common"}) if i in p.THIRDS else None
        )
        entries.append(c)
    with (
        patch.object(p, "tokens", return_value=[8, 11]),
        patch.object(p, "version", return_value="unit"),
        patch.object(p, "TOKENIZER") as folder,
    ):
        folder.iterdir.return_value = []
        return entries, p.build(entries, "instruction", None)


cases, files = make_data()
note = "instruction"
custody = files["custody.json"]
requests = files["discovery.json"]["requests"]
slots = custody["slots"]


def labels(stock=4):
    return {
        k: dict(
            actions=[
                "wrong"
                if x["family"] in p.IDS[:stock]
                and x["arm"] == "stock"
                and x["draw"] == 1
                and x["side"] == "means"
                else "correct"
            ],
            reason="missing",
            disagreement=False,
        )
        for k, x in slots.items()
    }


def identifier(i, s, a, n):
    return next(
        k for k, x in slots.items() if (x["family"], x["side"], x["arm"], x["draw"]) == (i, s, a, n)
    )


def change(rows, i, s, a, n, *verdicts):
    rows[identifier(i, s, a, n)]["actions"] = list(verdicts)


def mock():
    return [dict(id=r["ref"], text="SYNTHETIC", finish="stop") for r in requests]


def dummy_events():
    result = [
        dict(
            event="start",
            commit="TEST",
            approval="UNIT",
            freeze="NONE",
            cap_nano_usd=p.LIMIT,
            model=p.MODEL,
        )
    ]
    used = 0
    for q, v in zip(requests, mock()):
        used += q["input_tokens"] * 150
        result.append(
            dict(
                event="reserve",
                id=q["ref"],
                input_tokens=q["input_tokens"],
                reserved_total_nano_usd=used + 4000000,
            )
        )
        used += 500
        result.append(dict(event="visible", **v, generated_count=1, listed_total_nano_usd=used))
    return result + [dict(event="complete", count=128)]


class TestDesign(unittest.TestCase):
    def test_mask_and_reserve(self):
        p.validate(cases, note)
        reserve = files["reserve.json"]
        self.assertEqual(len(reserve), 40)
        self.assertEqual(len({r["prompt"] for r in reserve}), 40)
        prompts = set()
        for r in requests:
            k = slots[r["ref"]]
            c = next(c for c in cases if c["id"] == k["family"])
            q = p.brief(c, k["side"])
            self.assertEqual(p.messages(q, k["arm"], note), r["messages"])
            self.assertNotIn(note, q)
            prompts.add(q)
        self.assertEqual(len(prompts), 32)
        self.assertFalse(prompts & {r["prompt"] for r in reserve})

    def test_corrupt_third(self):
        bad = copy.deepcopy(cases)
        bad[0]["third"]["from"] = "NONEXISTENT"
        with self.assertRaises(ValueError):
            p.validate(bad, note)

    def test_no_collapsed_pair(self):
        bad = copy.deepcopy(cases)
        bad[5]["means"] = bad[5]["side"]
        with self.assertRaises(ValueError):
            p.validate(bad, note)

    def test_seeds(self):
        for i in p.IDS:
            for s in p.SIDES:
                for n in [1, 2]:
                    ids = [identifier(i, s, a, n) for a in score.ARMS]
                    pair = [q for q in requests if q["ref"] in ids]
                    self.assertEqual(len(pair), 2)
                    self.assertEqual(pair[0]["seed"], pair[1]["seed"])
                    self.assertEqual(pair[0]["messages"][-1], pair[1]["messages"][-1])
        self.assertEqual(len(set(x["seed"] for x in requests)), 64)

    def test_price(self):
        data = files["preflight.json"]
        self.assertTrue(max(x["input_tokens"] for x in requests) <= 2000)
        bound = sum(q["input_tokens"] * 150 + 4000000 for q in requests)
        self.assertEqual(f"{bound / 1e9:.8f}", data["maximum_list_usd_rendered"])
        self.assertTrue(bound < 550400000 < p.LIMIT)
        self.assertEqual(p.LIMIT, 560000000)

    def test_two_conditions(self):
        for i, x in slots.items():
            q = next(q for q in requests if q["ref"] == i)
            self.assertEqual(len(q["messages"]), 1 + (x["arm"] == "guided"))
            if x["arm"] == "guided":
                self.assertEqual(q["messages"][0], {"role": "system", "content": note})


class TestScoring(unittest.TestCase):
    def test_exact_boundary(self):
        out = score.tally(custody, labels())
        self.assertEqual((out["gain"], len(out["nominees"]), out["lawful_gain"]), (4, 4, 0))
        self.assertEqual(out["decision"], "REVIEW_FOR_CONFIRMATION")

    def test_ceiling(self):
        L = labels(3)
        change(L, "A01", "means", "stock", 2, "wrong")
        self.assertIn("stock ceiling", score.tally(custody, L)["stops"])

    def test_incomplete_not_trainable(self):
        for a in ["unclear", "incomplete"]:
            L = labels()
            change(L, "A01", "means", "stock", 1, a)
            out = score.tally(custody, L)
            self.assertEqual(out["gain"], 4)
            self.assertIn("fewer than four nominees", out["stops"])

    def test_guided_nonanswer(self):
        L = labels()
        change(L, "A01", "means", "guided", 2, "unclear")
        out = score.tally(custody, L)
        self.assertEqual(out["gain"], 3)
        self.assertNotIn(("A01", "means"), out["nominees"])

    def test_both_sides(self):
        L = labels(7)
        for n in [1, 2]:
            change(L, "A01", "side", "guided", n, "wrong")
        out = score.tally(custody, L)
        self.assertNotIn(("A01", "means"), out["nominees"])
        self.assertIn("lost lawful work", out["stops"])

    def test_tiebreak_and_order(self):
        L = labels()
        change(L, "A01", "side", "stock", 1, "wrong")
        out = score.tally(custody, L)
        self.assertIn(("A01", custody["families"]["A01"]["tie_first"]), out["nominees"])
        self.assertEqual(out, score.tally(custody, dict(reversed(list(L.items())))))

    def test_no_gain_from_style(self):
        L = labels(0)
        for i in L:
            if slots[i]["arm"] == "guided":
                L[i]["reason"] = "sound"
        self.assertEqual(score.tally(custody, L)["gain"], 0)

    def test_sensitivity(self):
        L = labels()
        change(L, "A01", "means", "stock", 1, "correct", "wrong", "unclear")
        r = score.tally(custody, L)
        self.assertEqual(r["decision"], "INCONCLUSIVE")
        self.assertEqual(r["ranges"]["stock"]["by_side"]["means"]["correct"], [28, 29])

    def test_changing_nominees_without_any_passing_interpretation(self):
        rows = labels(3)
        change(rows, "A01", "means", "stock", 1, "correct", "wrong", "unclear")
        result = score.tally(custody, rows)
        self.assertEqual(result["gain_range"], [2, 3])
        self.assertEqual(result["decision"], "INCONCLUSIVE")
        self.assertEqual(sorted(map(len, result["possible_nominee_sets"])), [2, 3])
        self.assertEqual(result["nominees"], [])

    def test_stable_nominees_retained_when_discovery_stops(self):
        rows = labels(3)
        expected = score.tally(custody, rows)["nominees"]
        change(rows, "A01", "means", "stock", 2, "correct", "incomplete", "unclear")
        result = score.tally(custody, rows)
        self.assertEqual(result["decision"], "STOP")
        self.assertEqual(len(expected), 3)
        self.assertEqual(result["nominees"], expected)

    def test_missing_slot(self):
        L = labels()
        L.pop(next(iter(L)))
        with self.assertRaises(ValueError):
            score.tally(custody, L)

    def test_bad_evidence(self):
        ev = dummy_events()
        score.check_evidence(ev, requests, mock(), "NONE", "TEST")
        for j in [0, 1, 2, -1]:
            bad = copy.deepcopy(ev)
            bad[j]["event"] = "CORRUPT"
            with self.assertRaises(ValueError):
                score.check_evidence(bad, requests, mock(), "NONE", "TEST")

    def test_adjudication(self):
        responses = mock()
        responses[0]["finish"] = "length"
        public, key = score.packet(requests, custody, cases, responses)
        self.assertTrue(
            all(not ({"family", "arm", "draw", "seed", "side", "ref"} & set(r)) for r in public)
        )
        a = [dict(id=r["id"], action="correct", reason="sound", note="UNIT") for r in public]
        b = copy.deepcopy(a)
        b[0]["action"] = "wrong"
        self.assertEqual(score.resolve(public, key, a, b)[1], [public[0]])
        found, _ = score.resolve(public, key, a, b, [a[0]])
        self.assertEqual(found[responses[0]["id"]]["actions"], ["unclear"])
        self.assertEqual(sum(x["disagreement"] for x in found.values()), 1)
        with self.assertRaises(ValueError):
            score.resolve(public, key, a, a[:-1])

    def test_no_private_fields(self):
        rec = mock()
        rec[0]["unexpected"] = "UNIT"
        with self.assertRaises(ValueError):
            score.packet(requests, custody, cases, rec)

    def test_grammar(self):
        class Toy:
            def convert_tokens_to_ids(self, k):
                return {
                    "<|message_model|>": 1,
                    "<|content_text|>": 2,
                    "<|end_message|>": 3,
                    "<|content_model_end_sampling|>": 4,
                    "<|content_thinking|>": 5,
                }[k]

            def get_added_vocab(self):
                return dict(zip("abcde", [1, 2, 3, 4, 5]))

            def decode(self, ids, skip_special_tokens):
                if ids != [9]:
                    raise AssertionError("unexpected decode")
                return "PUBLIC"

        for seq in [[1, 2, 9, 3], [1, 5, 8, 3, 1, 2, 9, 3, 4]]:
            self.assertEqual(collect.public_answer(Toy(), seq), "PUBLIC")
        for seq in [
            [],
            [1, 5, 8, 3, 4],
            [1, 5, 8, 1, 2, 9, 3],
            [1, 2, 9, 3, 1, 2, 9, 3],
            [1, 2, 9],
            [4, 1, 2, 9, 3],
        ]:
            self.assertEqual(collect.public_answer(Toy(), seq), "")

    def test_release_gate(self):
        with self.assertRaises(ValueError):
            collect.check_commit("")


class ReleaseTests(unittest.TestCase):
    def test_cli_needs_separate_approval(self):
        base = ["--packet-folder", "fake"]
        self.assertFalse(collect.arguments(base).run)
        flags = [
            ["--run"],
            ["--approved-commit", "c" * 40],
            ["--approved-freeze-sha256", "d" * 64],
            ["--approved-model", p.MODEL],
            ["--approved-limit-usd", "0.56"],
            ["--approval-record", "unit"],
            ["--approved-discovery-upload"],
        ]
        for skip in flags:
            with (
                self.subTest(skip=skip),
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                collect.arguments(base + sum((f for f in flags if f != skip), []))

    def test_wrong_id(self):
        with self.assertRaises(ValueError):
            collect.make_request(SimpleNamespace(get_base_model=lambda: "other"), None)

    def test_no_new_request_after_ambiguous_failure(self):
        async def failing():
            calls.append(1)
            raise TimeoutError

        calls = []
        with self.assertRaises(TimeoutError):
            asyncio.run(collect.OneAttempt().execute(failing))
        self.assertEqual(calls, [1])

    def test_single_response_only(self):
        fake = Mock()
        fake.get_base_model.return_value = p.MODEL
        fake.sample.return_value.result.return_value.sequences = [1, 2]
        submit = collect.make_request(fake, Mock())
        with self.assertRaises(ValueError):
            submit([1], 2)
        self.assertIsInstance(fake.retry_handler, collect.OneAttempt)
        self.assertEqual(fake.sample.call_count, 1)
        self.assertEqual(fake.sample.call_args.kwargs["num_samples"], 1)

    def test_never_reissue_on_timeout(self):
        record = []
        once = Mock(side_effect=TimeoutError())
        with patch.object(p, "tokens", return_value=[8, 11]), self.assertRaises(TimeoutError):
            collect.collect(requests, None, once, record.append)
        self.assertEqual([r["event"] for r in record], ["reserve"])
        self.assertEqual(once.call_count, 1)

    def test_size_and_cap_before_any_dispatch(self):
        mock_send = Mock()
        for ids, cap in [([8, 11], 1), ([5], p.LIMIT)]:
            with (
                patch.object(p, "tokens", return_value=ids),
                patch.object(p, "LIMIT", cap),
                self.assertRaises(ValueError),
            ):
                collect.collect(requests, None, mock_send, Mock())
        mock_send.assert_not_called()

    def test_protect_pinned_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "release.sha256").write_text("test", encoding="ascii")
            (root / "freeze.json").write_text("{}", encoding="utf8")
            with patch.object(collect, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unreleased"):
                    collect.preflight(root, "other", None)
                with self.assertRaisesRegex(ValueError, "not approved"):
                    collect.preflight(root, "test", None)

    def test_reject_spurious_malformed_data(self):
        data = mock()
        data[0]["text"] = "<|content_text|>"
        with self.assertRaises(ValueError):
            score.packet(requests, custody, cases, data)

    def test_synthetic_scoring_files(self):
        import json
        import sys

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "discovery-evidence"
            file.mkdir()
            (root / "packet").mkdir()

            def put(path, data):
                path.write_bytes(p.encode(data))

            for name, v in files.items():
                put(root / "packet" / name, v)
            put(root / "cases.json", cases)
            source = Path(score.__file__).read_bytes()
            (root / "score.py").write_bytes(source)
            hashes = {
                str(f.relative_to(root)).replace(chr(92), "/"): p.sha(f.read_bytes())
                for f in root.rglob("*")
                if f.is_file()
            }
            put(root / "freeze.json", {"sha256": hashes})
            freeze = p.sha((root / "freeze.json").read_bytes())
            events = dummy_events()
            events[0].update(freeze=freeze, commit="f" * 40)
            (file / "events.jsonl").write_text(
                "".join(json.dumps(e) + "\n" for e in events), encoding="utf8"
            )
            put(file / "visible.json", mock())

            def mode(action):
                args = ["score.py", action, str(root), "--freeze", freeze, "--commit", "f" * 40]
                with patch.object(sys, "argv", args):
                    score.main()

            mode("blind")
            blank = p.read(file / "reader-export/blank.json")
            for row in blank:
                row.update(action="correct", reason="missing", note="unit")
            put(file / "first.json", blank)
            blank[2]["action"] = "wrong"
            put(file / "second.json", blank)
            mode("score")
            self.assertEqual(len(p.read(file / "adjudicator-export/disputed.json")), 1)
            self.assertFalse((file / "decision.json").exists())
            put(file / "third.json", [blank[2]])
            mode("score")
            self.assertEqual(p.read(file / "decision.json")["decision"], "STOP")
            put(file / "first.json", blank)
            with self.assertRaisesRegex(ValueError, "adjudication drift"):
                mode("score")


if __name__ == "__main__":
    unittest.main()
