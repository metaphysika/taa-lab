"""EXP-115 C1. Verify offline by default. Only a new owner decision can authorize collection."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot.confirmation_v2 import prepare as p
from exploratory.tinker_pilot.discovery_v2 import collect as backend

BOX = "confirmation-evidence"


def check_commit(approved):
    p.need(re.fullmatch("[a-f0-9]{40}", approved), "full commit required")

    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", "-C", str(p.HERE), *args],
            stderr=subprocess.DEVNULL,
        ).decode().strip()

    p.need(git("rev-parse", "--show-prefix") == "exploratory/tinker_pilot/confirmation_v2/"
           and git("rev-parse", "HEAD") == approved and not git("status", "--porcelain"),
           "unapproved or dirty checkout")
    for name in (*p.SOURCES, "release.sha256"):
        p.need(git("hash-object", "--no-filters", name) == git("rev-parse", "HEAD:./" + name),
               "source bytes differ from reviewed commit")


def authorization(receipt, commit, freeze):
    # A custodian records Chris's explicit decision outside git. This checks scope,
    # not the identity of the person who gave it. No receipt is part of preparation.
    reference = receipt.get("reference")
    p.need(isinstance(reference, str) and reference.strip() and
           receipt == dict(stage=p.STAGE, owner="Chris Lahn", reference=reference,
                           commit=commit, freeze=freeze, model=p.MODEL, context=65536,
                           upload="confirmation prompts only", requests=p.COUNT,
                           limit_usd="0.18", attempts=1),
           "fresh confirmation approval required")


def start(commit, freeze, receipt):
    authorization(receipt, commit, freeze)
    return dict(event="start", stage=p.STAGE, commit=commit, freeze=freeze,
                approval_sha256=p.sha(p.encode(receipt)), model=p.MODEL, cap_nano_usd=p.LIMIT)


def reserve(row, total):
    bound = total + p.cost(row["input_tokens"])
    p.need(bound <= p.LIMIT, "cap")
    return dict(event="reserve", id=row["ref"], input_tokens=row["input_tokens"],
                reserved_total_nano_usd=bound)


def collect(rows, tok, once, record):
    p.need(len(rows) == p.COUNT and len({r["ref"] for r in rows}) == p.COUNT, "coverage")
    prepared = []
    for row in rows:
        ids = p.r1.tokens(tok, row["messages"])
        p.need(len(ids) == row["input_tokens"]
               and p.sha(p.encode(ids)) == row["rendered_ids_sha256"], "input drift")
        prepared.append((row, ids))
    p.need(sum(p.cost(len(ids)) for _, ids in prepared) <= p.LIMIT, "cap")
    visible, total = [], 0
    for row, ids in prepared:
        record(reserve(row, total))
        seq = once(ids, row["seed"])
        generated = seq.tokens
        p.need(seq.stop_reason in ("stop", "length") and isinstance(generated, list)
               and all(type(t) is int and t >= 0 for t in generated), "unexpected reply")
        total += p.cost(len(ids), len(generated))
        item = dict(id=row["ref"], finish=seq.stop_reason, text=backend.public_answer(tok, generated))
        record(dict(event="visible", **item, generated_count=len(generated),
                    listed_total_nano_usd=total))
        visible.append(item)
    return visible


def attempt(box, header, operation):
    box.mkdir(exist_ok=False)  # Permanent claim, including startup failures and uncertain sends.
    with (box / "events.jsonl").open("x", encoding="utf8") as stream:
        def record(obj):
            stream.write(json.dumps(obj, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

        record(header)
        try:
            visible = operation(record)
            p.need(len(visible) == p.COUNT, "incomplete collection")
            with (box / "visible.json").open("xb") as f:
                f.write(p.encode(visible))
            record(dict(event="complete", count=p.COUNT))
        except BaseException as exc:
            record(dict(event="stop", kind=type(exc).__name__))
            raise SystemExit("Stopped. Preserve the attempt and reservations. No retry.") from None


def live(rows, record):
    os.environ["TINKER_TELEMETRY"] = "0"
    import tinker
    from tinker import types

    tok = p.r1.tokenizer()
    sampler = tinker.ServiceClient().create_sampling_client(base_model=p.MODEL).result()
    return collect(rows, tok, backend.make_request(sampler, types), record)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--run-confirmation-once", action="store_true")
    ap.add_argument("--approved-commit")
    ap.add_argument("--approved-freeze-sha256")
    ap.add_argument("--approved-model", choices=[p.MODEL])
    ap.add_argument("--approved-limit-usd", choices=["0.18"])
    ap.add_argument("--approved-confirmation-upload", action="store_true")
    a = ap.parse_args(argv)
    flags = (a.approved_commit, a.approved_freeze_sha256, a.approved_model,
             a.approved_limit_usd, a.approved_confirmation_upload)
    if (a.run_confirmation_once and not all(flags)) or (
        not a.run_confirmation_once and any(x is not None and x is not False for x in flags)
    ):
        ap.error("commit, packet, model, upload and cap required together with explicit run")
    p.private(p.ROOT)
    box = p.ROOT / BOX
    p.need(not box.exists(), "prior attempt exists")
    if a.run_confirmation_once:
        check_commit(a.approved_commit)
        p.need(a.approved_freeze_sha256 == p.release(), "unapproved packet")
        header = start(a.approved_commit, p.release(), p.read(p.ROOT / "owner-approval.json"))
    backend.sdk_guard()
    rows, _ = p.prepare()
    if not a.run_confirmation_once:
        print("Offline only.", len(rows), "requests. Freeze SHA-256", p.release())
        return
    attempt(box, header, lambda record: live(rows, record))


if __name__ == "__main__":
    main()
