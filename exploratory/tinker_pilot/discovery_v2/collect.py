"""EXP-115 discovery. Offline validation is the default. No training or confirmation."""

import argparse
import json
import os
import re
import subprocess
import sys
from importlib.metadata import distribution, version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if __package__:
    from . import prepare as p
else:
    sys.path.insert(0, str(ROOT))
    import prepare as p


def check_commit(approved):
    p.need(re.fullmatch("[0-9a-f]{40}", approved), "full approved commit required")

    def git(*args):
        return (
            subprocess.check_output(
                ["git", "--no-optional-locks", "-C", str(ROOT), *args], stderr=subprocess.DEVNULL
            )
            .decode()
            .strip()
        )

    p.need(
        git("rev-parse", "--show-prefix") == "exploratory/tinker_pilot/discovery_v2/",
        "unreleased source",
    )
    p.need(
        git("rev-parse", "HEAD") == approved and not git("status", "--porcelain"),
        "unapproved checkout",
    )
    for name in ["collect.py", "prepare.py", "score.py", "release.sha256"]:
        git("ls-files", "--error-unmatch", name)
        p.need(
            git("hash-object", name) == git("rev-parse", "HEAD:./" + name),
            "checkout bytes differ from reviewed commit",
        )


def preflight(folder, approved_hash, tok):
    freeze = folder / "freeze.json"
    p.need(
        approved_hash == (ROOT / "release.sha256").read_text(encoding="ascii").strip(),
        "unreleased freeze",
    )
    p.need(p.sha(freeze.read_bytes()) == approved_hash, "packet not approved")
    hashes = p.read(freeze)["sha256"]
    required = {
        "lesson.txt",
        "cases.json",
        "collect.py",
        "prepare.py",
        "score.py",
        "packet/discovery.json",
        "packet/custody.json",
        "packet/preflight.json",
        "packet/reserve.json",
    }
    p.need(required <= set(hashes), "missing inputs")
    for name, h in hashes.items():
        src = (folder / name).resolve(strict=True)
        p.need(src.is_relative_to(folder) and p.sha(src.read_bytes()) == h, "frozen file changed")
        if name in ("prepare.py", "score.py", "collect.py"):
            p.need(p.sha((ROOT / name).read_bytes()) == h, "release code differs")
    note = (folder / "lesson.txt").read_text(encoding="utf8").strip()
    built = p.build(p.read(folder / "cases.json"), note, tok)
    for n, obj in built.items():
        p.need(p.encode(obj) == (folder / "packet" / n).read_bytes(), "unexpected packet")
    return built["discovery.json"]["requests"]


def public_answer(tok, ids):
    """Decode just a public model message. Do not decode, save or log other content."""
    prefix = tok.convert_tokens_to_ids("<|message_model|>")
    text = tok.convert_tokens_to_ids("<|content_text|>")
    end = tok.convert_tokens_to_ids("<|end_message|>")
    eos = tok.convert_tokens_to_ids("<|content_model_end_sampling|>")
    hidden = tok.convert_tokens_to_ids("<|content_thinking|>")
    marks = set(tok.get_added_vocab().values())

    # Pinned TML grammar: optional non-public message, one public message,
    # and an optional end-of-sampling marker. Never decode non-public spans.
    def span(offset, kind):
        if ids[offset : offset + 2] != [prefix, kind]:
            return None
        j = offset + 2
        while j < len(ids) and ids[j] not in marks:
            j += 1
        return j if j < len(ids) and ids[j] == end else None

    start = 0
    if ids[:2] == [prefix, hidden]:
        j = span(0, hidden)
        if j is None:
            return ""
        start = j + 1
    j = span(start, text)
    if j is None or ids[j + 1 :] not in ([], [eos]):
        return ""
    result = tok.decode(ids[start + 2 : j], skip_special_tokens=False).strip()
    return "" if "<|" in result else result


def collect(rows, tok, once, record):
    p.need(len(rows) == 128 and len({r["ref"] for r in rows}) == 128, "coverage")
    prepared = []
    for r in rows:
        ids = p.tokens(tok, r["messages"])
        p.need(
            len(ids) == r["input_tokens"] and p.sha(p.encode(ids)) == r["rendered_ids_sha256"],
            "input drift",
        )
        prepared.append((r, ids, len(ids) * 150 + p.OUTPUT * 500))
    p.need(sum(x[2] for x in prepared) <= p.LIMIT, "cap")
    results = []
    used = 0
    for r, ids, bound in prepared:
        p.need(used + bound <= p.LIMIT, "cap")
        record(
            dict(
                event="reserve",
                id=r["ref"],
                input_tokens=len(ids),
                reserved_total_nano_usd=used + bound,
            )
        )
        # No batch, clarification, resampling, retry, continuation or resume.
        seq = once(ids, r["seed"])
        generated = seq.tokens
        p.need(
            seq.stop_reason in ("stop", "length") and len(generated) <= p.OUTPUT, "unexpected reply"
        )
        used += len(ids) * 150 + len(generated) * 500
        item = dict(id=r["ref"], finish=seq.stop_reason, text=public_answer(tok, generated))
        results.append(item)
        record(
            dict(
                event="visible", **item, generated_count=len(generated), listed_total_nano_usd=used
            )
        )
    return results


class OneAttempt:
    """Disable the outer SDK retry loop that could allocate a new sample ID.

    In the pinned client, the server flag can already bypass this layer. Inner
    transport and backpressure use the same session and request ID. No global
    client changes, timeouts, or reissuing a failed future.
    """

    async def execute(self, operation):
        return await operation()


def sdk_guard():
    p.need(version("tinker") == "0.43.0", "reviewed SDK required")
    dist = distribution("tinker")
    for name, expected in (
        (
            "public_interfaces/sampling_client.py",
            "ed6cf12e396b0d5fbef048fcd2eee178deb9bbf31b800b8f4aa60ecb7cff2648",
        ),
        (
            "internal_client_holder.py",
            "350d0a710003d56d780ec9e85bc66a5c763d8cadcb60da6452a302beb6724325",
        ),
    ):
        p.need(
            p.sha(Path(dist.locate_file("tinker/lib/" + name)).read_bytes()) == expected,
            "SDK transport changed",
        )


def make_request(sampler, types):
    p.need(
        sampler.get_base_model() == p.MODEL and hasattr(sampler, "retry_handler"),
        "unexpected sampler",
    )
    sampler.retry_handler = OneAttempt()
    p.need(isinstance(sampler.retry_handler, OneAttempt), "retry policy")

    def once(ids, seed):
        replies = (
            sampler.sample(
                prompt=types.ModelInput.from_ints(ids),
                num_samples=1,
                sampling_params=types.SamplingParams(
                    temperature=1.0, seed=seed, max_tokens=p.OUTPUT
                ),
            )
            .result()
            .sequences
        )
        p.need(len(replies) == 1, "sequence count")
        return replies[0]

    return once


def arguments(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--packet-folder", required=True, type=Path)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--approved-commit")
    ap.add_argument("--approved-freeze-sha256")
    ap.add_argument("--approved-model", choices=[p.MODEL])
    ap.add_argument("--approved-limit-usd", choices=["0.56"])
    ap.add_argument(
        "--approval-record", help="Reference to Chris's new authorization for these 128 requests"
    )
    ap.add_argument("--approved-discovery-upload", action="store_true")
    args = ap.parse_args(argv)
    flags = (
        args.approved_commit,
        args.approved_freeze_sha256,
        args.approved_model,
        args.approved_limit_usd,
        (args.approval_record or "").strip(),
        args.approved_discovery_upload,
    )
    if (args.run and not all(flags)) or (not args.run and any(flags)):
        ap.error("live mode requires explicit approval for commit, freeze, upload, model and cap")
    return args


def main():
    args = arguments()
    folder = args.packet_folder.resolve(strict=True)
    fixed = (ROOT / "release.sha256").read_text(encoding="ascii").strip()
    if args.run:
        check_commit(args.approved_commit)
        p.need(
            folder
            == Path.home() / "T3" / "briefs" / "training-pilot-2026-12-25" / "first-screen-v2-r1",
            "wrong packet location",
        )
        p.need(args.approved_freeze_sha256 == fixed, "unapproved packet")
    p.need(
        not any((d / ".git").exists() for d in [folder, *folder.parents]),
        "private data must be outside git",
    )
    sdk_guard()
    tok = p.tokenizer()
    rows = preflight(folder, fixed, tok)
    out = folder / "discovery-evidence"
    p.need(not out.exists(), "prior attempt exists")
    if not args.run:
        print("Offline verification only.", len(rows), "requests.", fixed)
        return
    out.mkdir(exist_ok=False)
    os.environ["TINKER_TELEMETRY"] = "0"
    with (out / "events.jsonl").open("x", encoding="utf8") as events:

        def record(obj):
            events.write(json.dumps(obj, ensure_ascii=False) + "\n")
            events.flush()
            os.fsync(events.fileno())

        record(
            dict(
                event="start",
                commit=args.approved_commit,
                approval=args.approval_record,
                freeze=args.approved_freeze_sha256,
                model=p.MODEL,
                cap_nano_usd=p.LIMIT,
            )
        )
        try:
            import tinker
            from tinker import types

            service = tinker.ServiceClient()
            sampler = service.create_sampling_client(base_model=p.MODEL).result()
            visible = collect(rows, tok, make_request(sampler, types), record)
            with (out / "visible.json").open("xb") as dst:
                dst.write(p.encode(visible))
            record(dict(event="complete", count=len(visible)))
        except BaseException as exc:
            record(dict(event="stop", kind=type(exc).__name__))
            raise SystemExit("Stopped. Preserve all outstanding reservations. No retry.") from None


if __name__ == "__main__":
    main()
