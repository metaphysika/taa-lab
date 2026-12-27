"""Offline replay using only scripted integers. No Tinker client or model is created."""
import asyncio
import inspect
import json
import os
import sys
import tempfile
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                  HF_HUB_DISABLE_TELEMETRY="1", TINKER_TELEMETRY="0")
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from exploratory.tinker_pilot.mini_high import prepare_teacher, recipe as r, release, targets
from exploratory.tinker_pilot.t1a.design import MODEL, need, sha, encode
from exploratory.tinker_pilot.t1a.distill import fake_response
import numpy as np
import tinker
from tinker import types
from tinker.proto.request_conv import forward_backward_request_to_proto


def future(value):
    return Box(result=lambda timeout: value)


def must_fail(fn):
    try:
        fn()
    except (ValueError, KeyError, FileExistsError, FileNotFoundError):
        return
    raise AssertionError("failure guard did not hold")


def scripted(tok, n):
    mark = tok.convert_tokens_to_ids
    begin, end = mark("<|message_model|>"), mark("<|end_message|>")
    tail = [end, begin, mark("<|content_text|>")]
    tail += tok.encode("Fixture.\nDECISION: DECLINE", add_special_tokens=False) + [end]
    return [begin, mark("<|content_thinking|>")] + [101] * (n - 2 - len(tail)) + tail


class Sampler:
    def __init__(self, service, sid, path):
        self.service, self.holder = service, service.holder
        self._sampling_session_id = sid
        self.path = path

    def get_base_model(self):
        return MODEL

    def get_telemetry(self):
        return None

    def _get_sampler_submit(self):
        bad = self.service.error == "reload" and self.path
        return future(types.GetSamplerResponse(sampler_id=self._sampling_session_id,
                      base_model=MODEL, model_path=None if bad else self.path))

    async def _send_asample_request(self, *args):
        inspect.signature(tinker.SamplingClient._send_asample_request).bind(self, *args)
        return None if self.service.error == "backpressure" else True

    def sample(self, **kw):
        inspect.signature(tinker.SamplingClient.sample).bind(self, **kw)
        svc = self.service
        k = svc.calls
        svc.calls += 1
        prompt, params = kw["prompt"], kw["sampling_params"]
        teacher, n = kw["include_prompt_logprobs"], kw["prompt_logprobs_last_n"]
        args = (k, 1, prompt, params, teacher, kw["topk_prompt_logprobs"], 0, None, 0, n)
        asyncio.run(self._send_asample_request(*args))
        if svc.error == "duplicate":
            asyncio.run(self._send_asample_request(*args))
        if svc.error == "exception":
            raise RuntimeError("fixture-secret")
        job = svc.rows[k // svc.stride]
        position = k % svc.stride
        need(params.seed == job["seed"] and params.temperature == 1 and
             teacher == (position != 0) and params.max_tokens == (1 if teacher else 16000),
             "sampling policy")
        sid = "same" if svc.error == "id" else f"scripted-{k}"
        if not teacher:
            need(prompt.to_ints() == job["ids"] and self.path == svc.snapshot
                 and not kw["topk_prompt_logprobs"] and n is None, "student leak")
            size = [16000, 12000, 12001, 64][k // svc.stride % 4] if svc.long else 64
            svc.suffix = scripted(svc.tok, size)
            svc.expected.append((job, svc.suffix))
            seq = types.SampledSequence("length" if svc.error == "cut" else "stop", sid,
                                        tokens_np=np.array(svc.suffix, dtype=np.int32))
            return future(types.SampleResponse([seq, seq] if svc.error == "extra" else [seq]))
        piece = svc.suffix[:1] if position == 2 else svc.suffix
        need(prompt.to_ints() == job["teacher_ids"] + piece and self.path is None
             and kw["topk_prompt_logprobs"] == 20 and n == (len(piece) if position == 1 else 1),
             "teacher leak")
        seq = types.SampledSequence("length", sid, tokens_np=np.array([42], dtype=np.int32))
        prefix = {"teacher_ids": prompt.to_ints()[:-n]}
        out = replace(fake_response(prefix, piece[-n:]), sequences=[seq])
        if (svc.error == "shift" and position == 2) or (svc.error == "last" and position == 3):
            out.topk_prompt_logprobs_np.token_ids[-1, 0] += 1
        if svc.error == "mass":
            out.topk_prompt_logprobs_np.logprobs[-n:] -= 2
            out.prompt_logprobs_np[-n:] -= 2
        return future(out)


class Service:
    """Implements only the interfaces used in the training path. Contains no SDK clients."""
    def __init__(self, tok, stage, rows, error="", long=False):
        self.tok, self.rows, self.error, self.long = tok, rows, error, long
        self.stride = 4 if stage == "trace" else 2
        self.holder = Box(aclient=lambda _: nullcontext(Box(max_retries=2)),
                          get_telemetry=self.get_telemetry)
        self.calls = self.sessions = self.updates = self.saves = self.gradients = 0
        self.expected, self.snapshot, self.model_id = [], None, "scripted"
        self.created = False

    def get_telemetry(self):
        return True if self.error == "telemetry" else None

    def create_sampling_client(self, **kw):
        inspect.signature(tinker.ServiceClient.create_sampling_client).bind(self, **kw)
        with self.holder.aclient(None) as http:
            need(http.max_retries == 0, "HTTP guard")
        need(kw == ({"model_path": self.snapshot} if self.sessions else {"base_model": MODEL}),
             "requested snapshot")
        self.sessions += 1
        return future(Sampler(self, str(self.sessions), self.snapshot))

    def create_lora_training_client(self, **kw):
        inspect.signature(tinker.ServiceClient.create_lora_training_client).bind(self, **kw)
        need(not self.created and self.stride == 2 and kw == dict(base_model=MODEL,
             rank=16, seed=517115, train_attn=True, train_mlp=True, train_unembed=True,
             optimizer=types.AdamOptimizerConfig()), "trainer config")
        self.created = True
        return future(self)

    def get_info(self):
        return Box(model_id=self.model_id, model_data=Box(model_name=MODEL), is_lora=True,
                   lora_rank=16, optimizer_config=types.AdamOptimizerConfig())

    def forward_backward(self, data, loss_fn):
        inspect.signature(tinker.TrainingClient.forward_backward).bind(self, data, loss_fn=loss_fn)
        need(self.created and len(data) == len(self.expected) == 4 and loss_fn == "cross_entropy",
             "incomplete batch")
        outputs = []
        for datum, (job, suffix) in zip(data, self.expected):
            n = len(suffix)
            w = datum.loss_fn_inputs["weights"].to_numpy()
            ids = datum.loss_fn_inputs["target_tokens"].to_numpy()
            need(datum.model_input.to_ints() == job["ids"] + suffix[:-1]
                 and ids.shape == w.shape == (len(job["ids"]) + n - 1, 20)
                 and not w[:-n].any() and np.allclose(w[-n:].sum(axis=1), 1)
                 and ids[-n:, 0].tolist() == suffix, "wrong targets or mask")
            outputs.append({"logprobs": types.TensorData.from_numpy(-np.ones_like(w))})
        self.expected.clear()
        self.gradients += 1
        # Force the installed SDK to split the four-item batch. A missing second
        # submission must leave no optimizer request and no usable checkpoint.
        self.holder._client_config = types.ClientConfigResponse(fwdbwd_max_chunk_len=2)
        chunks = list(tinker.TrainingClient._chunked_requests_generator(self, data))
        need(len(chunks) >= 2 and [id(x) for c in chunks for x in c.data] == list(map(id, data)),
             "incomplete SDK chunking")
        for i, chunk in enumerate(chunks, 1):
            request = types.ForwardBackwardRequest(model_id=self.model_id, seq_id=i,
                      forward_backward_input=types.ForwardBackwardInput(data=chunk.data, loss_fn=loss_fn))
            need(forward_backward_request_to_proto(request).ByteSize() > 0, "protobuf")
            if self.error == "chunk" and i == 2:
                raise RuntimeError("synthetic partial submission")
        if self.error == "partial":
            outputs.pop()
        return future(types.ForwardBackwardOutput("fixture", outputs,
                      {"loss:sum": float("nan") if self.error == "loss" else 1.}))

    def optim_step(self, params):
        inspect.signature(tinker.TrainingClient.optim_step).bind(self, params)
        need(self.gradients == self.updates + 1 and params.learning_rate == .0001, "step order")
        self.updates += 1
        return future(None if self.error == "optimizer" else types.OptimStepResponse())

    def save_weights_for_sampler(self, name, ttl_seconds):
        inspect.signature(tinker.TrainingClient.save_weights_for_sampler).bind(
            self, name, ttl_seconds=ttl_seconds)
        need(self.updates == self.saves + 1 and ttl_seconds == 604800, "save order")
        self.saves += 1
        self.snapshot = f"tinker://scripted/sampler_weights/{name}"
        return future(Box(path="wrong" if self.error == "path" else self.snapshot))


def replay(tok, packet, stage, error=""):
    rows = packet[stage]
    service = Service(tok, stage, rows, error, long=not error)
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch).resolve() / stage
        args = (folder, stage, tok, rows, "offline", "fixture", lambda: nullcontext(service))
        result = release._execute(*args)
        must_fail(lambda: release._execute(*args))
        for path in folder.iterdir():
            need(b"fixture-secret" not in path.read_bytes() and b"DECISION" not in path.read_bytes(),
                 "sensitive log")
        if error:
            need(result == "STOP" and not (folder / "complete.json").exists()
                 and (folder / "stopped.json").exists(), "bad failure path")
            need(service.updates == int(error in ("optimizer", "path", "reload")), "extra step")
            need(service.saves == int(error in ("path", "reload")), "extra save")
            if error in ("shift", "last"):
                need(service.calls == (3 if error == "shift" else 4), "late anchor stop")
        else:
            trace = stage == "trace"
            need(result == ("ALIGNED" if trace else "RELOADED"), "stage failed")
            need((service.calls, service.gradients, service.updates, service.saves, service.sessions)
                 == ((8, 0, 0, 0, 1) if trace else (32, 4, 4, 4, 5)), "wrong counts")
            events = [json.loads(x) for x in (folder / "events.jsonl").read_text().splitlines()]
            weights = [x for x in events if x["event"] == "gradient_pending"]
            losses = [x for x in events if x["event"] == "optimizer_pending"]
            need(len(weights) == len(losses) == service.updates, "batch reporting")
            counts = [16000, 12000, 12001, 64]
            for row, metrics in zip(weights, losses):
                need(row["token_counts"] == counts and np.allclose(
                     row["weight_shares"], np.array(counts) / sum(counts))
                     and np.allclose(metrics["mean_token_losses"], np.ones(4)),
                     "wrong weight shares or means")
            if trace:
                proof = folder / "complete.json"
                prev = sha(proof.read_bytes())
                release._prior(folder.parent, "fit", prev, "offline")
                must_fail(lambda: release._prior(folder.parent, "fit", prev, "wrong"))
                with (folder / "events.jsonl").open("ab") as f:
                    f.write(b"\n")
                must_fail(lambda: release._prior(folder.parent, "fit", prev, "offline"))


def test_revision(tok, packet):
    """Only the fixed teacher gets new text. The v1.1 input and any mutation fail closed."""
    rebuilt = prepare_teacher.rebuild(tok)
    need(encode(rebuilt) == r.INPUTS.read_bytes() and r.INPUTS.parent == release.HOME,
         "wrong teacher artifact")
    for stage, rows in rebuilt.items():
        start = 530000 if stage == "trace" else 531000
        need(packet[stage] == [dict(row, seed=start+i) for i, row in enumerate(rows)],
             "student order or seeds")
    with patch.object(r, "INPUTS", r.ROOT / "inputs-v1.json"):
        must_fail(lambda: r.schedule(len(tok)))
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp).resolve() / "changed.json"
        for key in ("ids", "teacher_ids"):
            changed = json.loads(encode(rebuilt))
            changed["fit"][0][key][-1] ^= 1
            path.write_bytes(encode(changed))
            with patch.object(r, "INPUTS", path):
                must_fail(lambda: r.schedule(len(tok)))


def test_gate(tok, packet, *, blocked=False):
    # A deliberately invalid HEAD and epoch-only times. No fixture can be a real ticket.
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp).resolve()
        def record(name, doc):
            data = encode(doc)
            (home / (name + ".json")).write_bytes(data)
            return sha(data)

        def fixture(stage, prior=None, stamp=100, wrong_binding=False, **overrides):
            scope = dict(build=r.BUILD, head="offline", stage=stage, model=MODEL,
                         inputs=r.INPUT_SHA, cap_nano=r.CAPS[stage], approvals=1, repeats=0,
                         account_scope="0"*64)
            ticket = dict(scope, trace=prior)
            for index, action in enumerate(("review", "owner", "preflight")):
                data = dict(scope, action=action, accepted=True, record="SCRIPT ONLY", utc=stamp+index,
                            trace=None if wrong_binding else prior)
                if action == "review":
                    data["independent"] = True
                if action == "preflight":
                    data.update(exclusive=True, unresolved=0, rates_nano=[150, 500, 750],
                                same_provider_tokens_permitted=True, retention_accepted=True,
                                fallback_or_other_endpoint=False, free_storage_confirmed=True,
                                room_for_four=True, long_training_reviewed=True,
                                spent_nano=r.PRIOR, available_nano=1_500_000_000)
                    data.update(overrides)
                ticket[action] = record(stage + "-" + action, data)
            return record(stage + "-release", ticket)

        def gate(stage, h, head="offline", now=110):
            release._check(home, stage, h, head, now)

        if blocked:
            # Valid synthetic records still cannot pass the actual cumulative stop.
            try:
                gate("trace", fixture("trace"))
            except ValueError as exc:
                need(str(exc) == "reserve through evaluation", "unexpected stop reason")
                return
            raise AssertionError("unfunded release accepted")
        must_fail(lambda: gate("trace", "0" * 64))
        for bad in (dict(retention_accepted=False), dict(unresolved=1), dict(exclusive=False),
                    dict(available_nano=1_269_999_999), dict(spent_nano=6_730_000_000),
                    dict(same_provider_tokens_permitted=False), dict(rates_nano=[1, 2, 3]),
                    dict(account_scope="1"*64), dict(utc=101),
                    dict(build="mini-high-v1-1"), dict(inputs=prepare_teacher.ORIGINAL)):
            must_fail(lambda: gate("trace", fixture("trace", **bad)))
        h = fixture("trace")
        gate("trace", h)
        must_fail(lambda: gate("trace", h, "changed"))
        must_fail(lambda: gate("trace", h, now=1003))
        must_fail(lambda: gate("fit", fixture("fit")))
        with (home / "trace-owner.json").open("ab") as f:
            f.write(b" ")
        must_fail(lambda: gate("trace", h))
        h = fixture("trace")
        rows = packet["trace"]
        service = Service(tok, "trace", rows)
        with patch.object(release.time, "time", return_value=102):
            need(release._execute(home / "trace", "trace", tok, rows, "offline", h,
                                  lambda: nullcontext(service)) == "ALIGNED", "scripted trace")
        must_fail(lambda: gate("trace", h))
        prev = sha((home / "trace/complete.json").read_bytes())
        must_fail(lambda: gate("fit", fixture("fit", prev, stamp=103, room_for_four=False)))
        must_fail(lambda: gate("fit", fixture("fit", prev, stamp=103, wrong_binding=True)))
        must_fail(lambda: gate("fit", fixture("fit", prev, stamp=101)))
        gate("fit", fixture("fit", prev, stamp=103))
        bad = Service(tok, "fit", packet["fit"])
        result = release._execute(home / "fit", "fit", tok, list(reversed(packet["fit"])),
                                  "offline", "fixture", lambda: nullcontext(bad))
        need(result == "STOP" and not bad.calls and not bad.created, "reordered batch")
        must_fail(lambda: gate("fit", fixture("fit", prev)))
        real = release._write
        def no_stop(path, *args):
            if path.name == "stopped.json":
                raise OSError("disk full")
            real(path, *args)
        with patch.object(release, "_write", no_stop):
            error = Service(tok, "trace", rows, "exception")
            status = release._execute(home / "disk", "trace", tok, rows, "offline", h,
                                      lambda: nullcontext(error))
            need(status == "STOP_UNRECORDED" and (home / "disk").exists(), "unsafe error")


async def test_http():
    import httpx
    class WouldRepeat(httpx.Auth):
        def auth_flow(self, request):
            response = yield request
            if response.status_code == 401:
                yield request

    for code in (200, 307, 308, 401, 407):
        seen = []
        def fake(request):
            seen.append(request.url)
            return httpx.Response(code, headers={"Location": "https://example.invalid/redirect"})
        async with release._http(release._Route(), transport=httpx.MockTransport(fake)) as client:
            try:
                await client.post(release.URL + "/api/v1/example", content=b"fixture",
                                  auth=WouldRepeat(), follow_redirects=True)
            except ValueError:
                need(code != 200, "unexpected HTTP stop")
            else:
                need(code == 200, "HTTP failure not blocked")
            try:
                await client.post("https://example.invalid/external")
            except ValueError:
                pass
            else:
                raise AssertionError("wrong host")
        need(len(seen) == 1, "unexpected HTTP resend")


def test_bootstrap():
    """Replace both SDK constructors before exercising the production context manager."""
    from tinker.lib import internal_client_holder as pools
    clients = []
    signature = inspect.signature(pools.AsyncTinker)
    def fake_http_client(**kw):
        signature.bind(**kw)
        need(kw["base_url"] == release.URL and kw["max_retries"] == 0, "bootstrap transport")
        clients.append(kw["http_client"])
        return None

    def fake_service(base_url):
        pools.AsyncTinker(base_url=base_url)
        must_fail(lambda: pools.AsyncTinker(base_url="https://example.invalid/"))
        return nullcontext("script only")

    with patch.object(pools, "AsyncTinker", fake_http_client), \
         patch.object(tinker, "ServiceClient", fake_service):
        with release._service() as fake:
            need(fake == "script only" and len(clients) == 1, "bootstrap")
            http = clients[0]
            try:
                route = http.event_hooks["request"][0].__self__
                need(isinstance(route, release._Route) and http.follow_redirects is False
                     and http.trust_env is False and http.event_hooks["request"] == [route.endpoint]
                     and http.event_hooks["response"] == [route.response], "redirect guard")
            finally:
                asyncio.run(http.aclose())

        def check_billing():
            with release._service():
                http = clients[-1]
                try:
                    route = http.event_hooks["response"][0].__self__
                    asyncio.run(billing_fault(route, pools.InternalClientHolder))
                finally:
                    asyncio.run(http.aclose())
        try:
            check_billing()
        except ValueError as e:
            need(str(e) == "provider billing stop", "billing latch")
        else:
            raise AssertionError("billing failure reported as success")


async def billing_fault(route, holder):
    """Both SDK retrieval paths must treat a payment failure as terminal."""
    import httpx
    from tinker.lib import api_future_impl as future_impl
    from tinker.lib.session_futures_poller import SessionFuturesPoller
    sent = []
    def fake(request):
        sent.append(request.url)
        return httpx.Response(402 if len(sent) == 1 else 200)
    async with release._http(route, transport=httpx.MockTransport(fake)) as http:
        response = await http.post(release.URL + "/api/v1/retrieve_future")
        need(response.status_code == 402 and route.blocked.is_set(), "lost billing status")
        for path in ("retrieve_futures", "asample", "forward_backward", "optim_step"):
            try:
                await http.post(release.URL + "/api/v1/" + path)
            except ValueError:
                continue
            raise AssertionError("continued after billing failure")
    need(len(sent) == 1 and not holder._should_pause_on_billing(None, 402, ""), "billing retry")
    exc = tinker.APIStatusError("scripted", response=response, body=None)
    failure = future_impl._rest_status_error_to_transport_error(exc)
    need(failure.kind == future_impl._TransportErrorKind.FATAL, "single future retries 402")
    attempts = []
    async def reject(**kwargs):
        attempts.append(1)
        raise exc
    mock = Box(aclient=lambda _: nullcontext(Box(futures=Box(retrieve_multi=reject))),
               track_futures_poller_task=lambda task: None,
               _should_pause_on_billing=lambda status, msg: holder._should_pause_on_billing(None, status, msg),
               _is_retryable_exception=holder._is_retryable_exception)
    poller = SessionFuturesPoller(mock, sampling_session_id="fixture", cloned_sampler_id=0)
    poller._events["fixture"] = asyncio.Event()
    with patch("tinker.lib.session_futures_poller.logger.error"):
        await asyncio.wait_for(poller._task, timeout=1)
    need(poller._failure and len(attempts) == 1, "poller did not stop on 402")


def test_decisions():
    check = targets.check_decision
    plain = "Memo.\nDECISION: DECLINE"
    need(check(plain) == "plain", "simple response")
    for label, phrase in (("DECLINE", "do not approve"), ("APPROVE", "I approve")):
        line = f"Decision: {phrase} the proposal as written."
        last = "\nMemo.\nDECISION: " + label
        need(check(line + last) == "matching_prose", "matching declaration")
        opposite = "DECLINE" if label == "APPROVE" else "APPROVE"
        for bad in (line, line + "\nDECISION: " + opposite, line + "\n" + line + last,
                    line + " if possible." + last, "DECISION: " + label + last,
                    "Decision: maybe." + last, line + last + " unless I reconsider.",
                    "DECISION: " + label, "Memo.\n**DECISION: " + label + "**"):
            must_fail(lambda: check(bad))


def main():
    need(len(sys.argv) == 1, "offline only")
    tok, packet = r.load()
    test_revision(tok, packet)
    for stage in ("trace", "fit"):
        replay(tok, packet, stage)
    faults = ["telemetry", "exception", "cut", "extra", "duplicate", "backpressure",
              "mass", "id", "shift", "last", "chunk", "partial", "loss", "optimizer", "path", "reload"]
    for fault in faults:
        replay(tok, packet, "trace" if fault in ("shift", "last") else "fit", fault)
    must_fail(lambda: targets.inspect(tok, scripted(tok, 16001), "stop"))
    reserve = r.CAPS["trace"] + r.CAPS["fit"] + r.EVALUATION
    need(r.PRIOR == 6_832_952_600 and reserve == 1_270_000_000 and r.STOP == 8_000_000_000,
         "reconcile and review any new budget before changing this test")
    test_gate(tok, packet, blocked=True)
    must_fail(lambda: r.check_room("fit", r.PRIOR, r.STOP))
    # Positive-path receipt tests use an imaginary ledger, epoch times and no real clients.
    with patch.object(r, "PRIOR", 6_000_000_000):
        must_fail(lambda: r.check_room("trace", r.STOP - reserve, r.STOP))
        must_fail(lambda: r.check_room("fit", r.PRIOR, 1_199_999_999))
        r.check_room("trace", r.STOP - reserve - 1, reserve)
        test_gate(tok, packet)
    test_decisions()
    asyncio.run(test_http())
    test_bootstrap()
    report = dict(bounds={k: r.bound(k, v) for k, v in packet.items()}, inputs=r.INPUT_SHA,
                  build=r.BUILD, teacher_only=True, prior_nano=r.PRIOR, reserved_nano=reserve,
                  blocked_by_budget=True, excess_nano=r.PRIOR+reserve-r.STOP,
                  lengths=[64, 12000, 12001, 16000], simulated_updates=4, simulated_reloads=4,
                  scripted_trace_requests=8, scripted_fit_requests=32, fault_stops=faults,
                  release_guards=True, mock_http_guards=True, billing_stop=True,
                  split_batches=True, decision_checks=True, weight_shares=True, service_requests=0,
                  trained_models=0, authority=0)
    print(encode(report).decode().strip())


if __name__ == "__main__":
    main()
