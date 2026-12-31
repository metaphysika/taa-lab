"""Offline controls for the EXP-124 first-answer plan, with no private files."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from exploratory.tinker_pilot.rising_stakes import comparison as c
from tests.test_tinker_comparison_report import fixture


def example():
    rows, replies = fixture()
    for k, row in enumerate(rows):
        row.update(prompt=f"Practice question {k}", seed=k)
    saved = {
        m: {q["id"]: replies[m][q["id"]] for q in (rows if m == "trained" else rows[:160])}
        for m in c.RECEIPTS
    }
    jobs = c.assignments(rows, saved)
    return c.Batch(rows, saved, jobs, None, [(q, [11, 22]) for q in jobs["stock"]],
                   {"revision": "a"*40, "caps_nanodollars": c.CAP, "total": 1104})


class OfflineComparison(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.folder = self.base / "simulation"
        self.data = example()
        self.sha = self.data.plan["revision"]

    def test_partition(self):
        self.assertEqual(list(self.data.jobs), ["opus", "astra", "luna", "haiku", "stock"])
        self.assertEqual([len(rows) for rows in self.data.jobs.values()], [184, 184, 24, 24, 24])
        for name in ("stock", "luna", "haiku"):
            self.assertEqual(self.data.jobs[name], self.data.rows[160:])
        for mode in ("duplicate", "overlap", "extra", "missing", "prompt"):
            batch = example()
            if mode == "duplicate":
                batch.rows[1]["id"] = batch.rows[0]["id"]
            elif mode == "overlap":
                batch.saved["stock"][batch.rows[-1]["id"]] = "B"
            elif mode == "extra":
                batch.saved["astra"] = {}
            elif mode == "prompt":
                batch.rows[0]["prompt"] = batch.rows[-1]["prompt"]
            else:
                batch.saved["haiku"].popitem()
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                c.assignments(batch.rows, batch.saved)

    def test_rehearsal_is_separate_and_not_repeatable(self):
        with patch.object(c.chat.Line, "_post", side_effect=AssertionError), \
                patch.object(c.comparison_mini, "collect", side_effect=AssertionError):
            result = c.run_once(self.data, self.folder, rehearsal=True)
        self.assertEqual(result, c.verify(self.folder, self.data, rehearsal=True))
        with self.assertRaises(ValueError):
            c.verify(self.folder, self.data)
        for file in ("authorization.json", "stock/complete.json", "summary.json", "stock/events.jsonl"):
            target = self.folder / file
            original = target.read_bytes()
            target.write_bytes(original.replace(b"mock-", b"other-") if "events" in file else b"{}\n")
            with self.subTest(file=file), self.assertRaises((ValueError, KeyError)):
                c.verify(self.folder, self.data, rehearsal=True)
            target.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "Mini record"):
            c.mini_check(c.read(self.folder / "stock/events.jsonl"), self.data.mini_jobs, rehearsal=False)
        marker = self.folder / "stock/complete.json"
        original = marker.read_bytes()
        marker.write_bytes(c.encoded(dict(json.loads(original), journal=None)))
        with self.assertRaisesRegex(ValueError, "missing journal hash"):
            c.verify(self.folder, self.data, rehearsal=True)
        marker.write_bytes(original)
        stopped = self.folder / "stopped.json"
        stopped.touch()
        with self.assertRaises(ValueError):
            c.verify(self.folder, self.data, rehearsal=True)
        stopped.unlink()
        self.assertEqual(len(c.read(self.folder / "spending.jsonl")), 416*2)
        for score in result["scores"].values():
            for page in ("plans", "sign"):
                self.assertEqual(score["legacy"][page]["all"]["both_correct"], 40)
                self.assertEqual(score["extreme"][page]["all"]["both_correct"], 6)
        with self.assertRaises(FileExistsError):
            c.run_once(self.data, self.folder, rehearsal=True)
        with patch.object(c, "OUTPUT", self.base):
            with self.assertRaises(ValueError):
                c.run_once(self.data, self.base / "run", rehearsal=True)
        path = self.folder / "spending.jsonl"
        events = c.read(path)
        events[1]["amount"] -= 1
        path.write_bytes(b"".join((json.dumps(z)+"\n").encode() for z in events))
        with self.assertRaisesRegex(ValueError, "ledger"):
            c.verify(self.folder, self.data, rehearsal=True)

    def test_reject_changed_approval_fields_and_used_run(self):
        c.write_once(self.base / "plan.json", self.data.plan)
        receipt = dict(study="EXP-124", approved_commit=self.sha, total_cents=1000, openai_cents=425,
                       anthropic_cents=575, answers=440, plan_sha256=c.digest(c.encoded(self.data.plan)))
        path = self.base / "owner-approval.json"
        check = lambda: c.check_approval(self.data, self.sha, self.base)
        with self.assertRaises(FileNotFoundError):
            check()
        for field in receipt:
            with self.subTest(field=field), self.assertRaises(ValueError):
                path.write_bytes(c.encoded(dict(receipt, **{field: "other"})))
                check()
        path.write_bytes(c.encoded(receipt))
        self.assertEqual(check(), receipt)
        with self.assertRaises(ValueError):
            c.check_approval(self.data, "b"*40, self.base)
        (self.base / "run").mkdir()
        with self.assertRaises(ValueError):
            check()

    def test_no_implicit_live(self):
        with patch.object(c, "OUTPUT", self.base), self.assertRaises(ValueError):
            c.run_once(self.data, self.base / "run", rehearsal=False)
        self.assertFalse((self.base / "run").exists())

    def test_interruption_retained_no_retry(self):
        def broken(body):
            raise TimeoutError("simulated disconnect")

        with patch.object(c, "simulated_sender", return_value=broken):
            with self.assertRaises(c.chat.Stop):
                c.run_once(self.data, self.folder, rehearsal=True)
        self.assertTrue((self.folder / "stopped.json").is_file())
        self.assertFalse((self.folder / "astra").exists())
        self.assertEqual([z["event"] for z in c.read(self.folder/"opus"/"events.jsonl")],
                         ["estimate", "sent", "reply"])
        self.assertEqual([z["event"] for z in c.read(self.folder/"spending.jsonl")], ["reserve"])
        with self.assertRaises(FileExistsError):
            c.run_once(self.data, self.folder, rehearsal=True)

    def test_response_identity_before_next_send(self):
        for field, bad in [("model", "claude-opus-5-6-other"), ("id", ""), ("usage", {})]:
            rows = self.data.rows[:2]
            send = c.simulated_sender("opus", rows)

            def altered(body):
                status, raw = send(body)
                return status, json.dumps(dict(json.loads(raw), **{field: bad}))

            account = c.Account(self.base / (field+".jsonl"))
            with self.subTest(field=field), self.assertRaises((KeyError, ValueError)):
                c.paid_stage(self.base/field, "opus", rows, account, altered)
            self.assertEqual(len(account.issued), 1)
            self.assertTrue(any(account.issued.values()))

    def test_duplicate_provider_id(self):
        row = self.data.rows[:1]
        _, raw = c.simulated_sender("astra", row)(c.paid_body("astra", row[0]))
        seen = {}
        c.provider_reply("astra", raw, seen, rehearsal=True)
        with self.assertRaises(ValueError):
            c.provider_reply("astra", raw, seen, rehearsal=True)
        with self.assertRaises(ValueError):
            c.provider_reply("astra", raw, {})
        data = dict(json.loads(raw), id="a", model=c.budget.MODELS["astra"]+"-2026-12-11")
        seen = {}
        c.provider_reply("astra", json.dumps(data), seen)
        with self.assertRaises(ValueError):
            c.provider_reply("astra", json.dumps(dict(data, id="b", model=c.budget.MODELS["astra"])), seen)

    def test_provenance(self):
        path = self.base / "test.jsonl"
        data = c.encoded(dict(event="finished"))
        path.write_bytes(data)
        self.assertEqual(c.read(path, c.digest(data)), [dict(event="finished")])
        for changed in (data[:-1], data+data):
            path.write_bytes(changed)
            with self.assertRaises(ValueError):
                c.read(path, c.digest(data))

    def test_cli_refuses_incomplete_or_misplaced_flags(self):
        root = Path(__file__).resolve().parents[1]
        for args in (["sample"], ["sample", "--live"], ["rehearse", "--live"],
                     ["verify", "--keys", "unused"], ["freeze", "--approved-commit", self.sha]):
            result = subprocess.run([sys.executable, "-I", "-B", "scripts/exp124_comparison.py", *args],
                                    cwd=root, capture_output=True)
            self.assertEqual(result.returncode, 2, args)
