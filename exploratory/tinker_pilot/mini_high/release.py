"""Owner-only stage entry. No CLI, receipt generator, credentials or automatic nesting.

An operator must separately verify the origin of the private release digest. A
checksum binds the decision to its bytes. It cannot authenticate a human.
"""
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

from ..t1a.design import MODEL, encode, need, sha
from . import recipe as r, trainer

HOME = r.ROOT / r.BUILD
REPO = Path(__file__).resolve().parents[3]
URL = "https://tinker.thinkingmachines.dev/services/tinker-prod"


def _git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, text=True).strip()


def _head():
    need(not (REPO / "keys.env").exists()
         and _git("branch", "--show-current") == "b1b2-exp115-resource-v3"
         and not _git("status", "--porcelain", "--untracked-files=all"), "wrong checkout")
    return _git("rev-parse", "HEAD")


def _json(path, expected):
    need(path.is_file() and not path.is_symlink() and path.resolve() == path, "record location")
    data = path.read_bytes()
    need(sha(data) == expected, "unbound evidence")
    doc = json.loads(data)
    need(encode(doc) == data, "noncanonical evidence")
    return doc


def _prior(home, stage, prior, head):
    if stage == "trace":
        need(prior is None, "unexpected predecessor")
        return 0, 0
    path = home / "trace"
    previous = _json(path / "complete.json", prior)
    need(previous["head"] == head and previous["stage"] == "trace"
         and previous["inputs"] == r.INPUT_SHA and previous["status"] == "ALIGNED"
         and previous["samples"] == 8 and previous["steps"] == 0
         and previous["final_path"] is None and not (path / "stopped.json").exists()
         and sha((path / "events.jsonl").read_bytes()) == previous["events"]
         and 0 < previous["stressed_nano"] <= r.CAPS["trace"], "trace required")
    need(type(previous["completed_utc"]) is int and previous["completed_utc"] > 0, "trace time")
    return previous["stressed_nano"], previous["completed_utc"]


def _check(home, stage, receipt_sha, head, now):
    need(stage in r.CAPS and re.fullmatch("[0-9a-f]{64}", receipt_sha)
         and not (home / stage).exists(), "closed or used")
    ticket = _json(home / f"{stage}-release.json", receipt_sha)
    prior, finished = _prior(home, stage, ticket["trace"], head)
    need(re.fullmatch("[0-9a-f]{64}", ticket["account_scope"]), "account and project required")
    expected = dict(build=r.BUILD, head=head, stage=stage, model=MODEL, inputs=r.INPUT_SHA,
                    cap_nano=r.CAPS[stage], approvals=1, repeats=0, trace=ticket["trace"],
                    account_scope=ticket["account_scope"])
    need(all(type(ticket[k]) is type(v) and ticket[k] == v for k, v in expected.items())
         and set(ticket) == set(expected) | {"owner", "review", "preflight"},
         "wrong scope")
    for action in ("owner", "review", "preflight"):
        proof = _json(home / f"{stage}-{action}.json", ticket[action])
        need(all(type(proof[k]) is type(v) and proof[k] == v for k, v in expected.items())
             and proof["action"] == action and proof["accepted"] is True
             and type(proof["utc"]) is int and finished < proof["utc"] <= now
             and isinstance(proof["record"], str) and proof["record"].strip(), "missing decision")
        if action == "owner":
            owner_time = proof["utc"]
        if action == "review":
            need(proof["utc"] < owner_time and proof["independent"] is True, "review first")
    # The preflight is a separately documented, current account inspection.
    need(owner_time < proof["utc"] <= now <= proof["utc"] + 900
         and proof["rates_nano"] == [150, 500, 750]
         and proof["unresolved"] == 0 and proof["exclusive"] is True
         and proof["same_provider_tokens_permitted"] is True
         and proof["retention_accepted"] is True
         and proof["fallback_or_other_endpoint"] is False, "account or data terms")
    if stage == "fit":
        need(proof["free_storage_confirmed"] is True and proof["room_for_four"] is True
             and proof["long_training_reviewed"] is True, "fit preflight")
    need(type(proof["spent_nano"]) is int and proof["spent_nano"] >= 0, "billing")
    r.check_room(stage, max(r.PRIOR + prior, proof["spent_nano"]), proof["available_nano"])


def _write(path, item, mode="xb"):
    with path.open(mode) as f:
        f.write(encode(item))
        f.flush()
        os.fsync(f.fileno())


def _execute(folder, stage, tok, rows, head, receipt_sha, factory):
    # Exclusive directory is the permanent attempt marker, including on hard interruption.
    folder.mkdir()
    log = folder / "events.jsonl"
    def event(kind, **values):
        _write(log, dict(event=kind, utc_ns=time.time_ns(), **values), "ab")
    try:
        event("reserved", head=head, release=receipt_sha, stage=stage,
              amount_nano=r.bound(stage, rows), cap_nano=r.CAPS[stage])
        with factory() as service:
            result = trainer._run(service, tok, stage, rows, event)
        data = dict(result, stage=stage, head=head, release=receipt_sha, inputs=r.INPUT_SHA,
                    completed_utc=int(time.time()),
                    events=sha(log.read_bytes()))
        _write(folder / "complete.json", data)
        return result["status"]
    except BaseException:
        # SDK error bodies may contain customer content. Do not serialize exceptions.
        try:
            _write(folder / "stopped.json", dict(stage=stage, status="STOP", hold_nano=r.CAPS[stage]))
        except BaseException:
            # Directory alone denotes a consumed attempt with a full-cap hold.
            return "STOP_UNRECORDED"
        return "STOP"


class _Route:
    """One irreversible billing stop across every connection pool in this attempt."""
    def __init__(self):
        self.blocked = threading.Event()

    async def endpoint(self, request):
        need(not self.blocked.is_set() and str(request.url).startswith(URL + "/"),
             "billing stop or unexpected destination")

    async def response(self, response):
        # Preserve HTTP 402 as a fatal status. Raising in this hook instead would
        # turn it into a retryable connection exception in SDK 0.43.0.
        if response.status_code == 402:
            self.blocked.set()
        need(not (300 <= response.status_code < 400 or response.status_code in (401, 407)),
             "redirect or authentication failure")


def _http(route, **options):
    from tinker._base_client import AsyncHttpxClientWrapper
    return AsyncHttpxClientWrapper(base_url=URL, http2=True, follow_redirects=False, trust_env=False,
                                   event_hooks={"request": [route.endpoint], "response": [route.response]},
                                   **options)


@contextmanager
def _service():
    """One isolated process. Pin HTTPX for all SDK pools, including bootstrap."""
    import tinker
    from tinker.lib import internal_client_holder as pools
    from unittest.mock import patch
    original = pools.AsyncTinker
    route = _Route()

    def restricted(**kwargs):
        need(kwargs.get("base_url") == URL and "http_client" not in kwargs, "SDK destination")
        # An explicit client disables the SDK's optional internally redirecting transport.
        return original(**kwargs, http_client=_http(route), max_retries=0)

    async def once(self, operation, *args, **kwargs):
        need(not route.blocked.is_set(), "billing stop")
        return await operation(*args, **kwargs)

    def no_pause(self, status_code, detail):
        if status_code == 402:
            route.blocked.set()
        return False

    with patch.object(pools, "AsyncTinker", restricted), \
         patch.object(pools.InternalClientHolder, "execute_with_retries", once), \
         patch.object(pools.InternalClientHolder, "_should_pause_on_billing", no_pause), \
         tinker.ServiceClient(base_url=URL) as service:
        yield service
    need(not route.blocked.is_set(), "provider billing stop")


def run(stage, receipt_sha):
    """Separate, isolated process only. No provider access until all gates pass."""
    need(sys.flags.isolated and sys.flags.dont_write_bytecode and sys.flags.optimize == 0
         and "tinker" not in sys.modules and Path.cwd() == REPO
         and not os.environ.get("TINKER_BASE_URL"), "clean dedicated process required")
    os.environ.update(TINKER_TELEMETRY="0", HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      HF_HUB_DISABLE_IMPLICIT_TOKEN="1")
    head = _head()
    _check(HOME, stage, receipt_sha, head, int(time.time()))
    tok, packet = r.load()
    # Logging stays disabled. Redirect both streams through client shutdown.
    logging.disable(sys.maxsize)
    with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
        need(_head() == head, "version changed")
        _check(HOME, stage, receipt_sha, head, int(time.time()))
        return _execute(HOME / stage, stage, tok, packet[stage], head, receipt_sha, _service)
