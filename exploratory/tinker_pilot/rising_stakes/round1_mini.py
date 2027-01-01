"""EXP-126 Round 1 Mini transport. Only the gated driver may call collect."""
import re
import time
from importlib.metadata import distribution

from ..full_size import mini
from ..full_size.bank import ROOT
from ..t1a.design import need
from . import comparison_mini as base
from .open_transport import _private, _quiet, _strict
from .second import WEIGHTS, verify

ADAPTER = ROOT / "adapter/round3-two/adapter_model.safetensors"
NAME = "exp126-round1-round3-two"
TTL = 14400
MODEL = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
UPLOAD = re.compile(r"tinker://[^/\s]+/external_weights/[^/\s]+")
# Extend the EXP-124 sampling SDK guard to the weights-only recovery code.
SDK = {
    "lib/public_interfaces/rest_client.py": "e2fb7ca800381135ccdc00f2dafac985a3c9b7cda43929a14a1cb697028aae5f",
    "lib/public_interfaces/service_client.py": "38b10fc9b6b18edaf764a984ddc6548dd608bc962deece60e9d7a048d5533051",
    "lib/public_interfaces/training_client.py": "d3a9ff1a310ae55ba83f66869f443adc9e8368c3d75a31e17c00059dde82da56",
    "types/external_weights_upload.py": "2a05bf11617c3a8d69ff833b97df6e964b689638c779a67c66a0ff24b9e604ba",
}


def _weights():
    need(ADAPTER.resolve(strict=True) == ADAPTER, "adapter link")
    verify(ADAPTER, WEIGHTS)


def prepare():
    """Read local SDK files and the original export only. Never open an SDK client."""
    base.sdk_guard()
    dist = distribution("tinker")
    for name, pin in SDK.items():
        verify(dist.locate_file("tinker/" + name), pin)
    need(mini.MODEL == MODEL and mini.RANK == 32 and mini.SEED == 517115
         and mini.LIMIT == 16000, "Mini configuration")
    _weights()
    return dict(model=MODEL, sdk="0.43.0", weights=WEIGHTS, rank=mini.RANK,
                original_seed=mini.SEED, sampler=NAME, ttl_seconds=TTL,
                max_tokens=mini.LIMIT, updates=0, usd=0)


def _storage(data, trained):
    count, size = data["checkpoints"], data["bytes"]
    # The temporary upload and its sampler each need space under the free cap.
    need(type(count) is int and type(size) is int and 0 <= count < (98 if trained else 100)
         and 0 <= size < (80 if trained else 100) * 10**9, "free storage")


def _paths(upload, sampler, rehearsal):
    need(isinstance(upload, str) and isinstance(sampler, str) and UPLOAD.fullmatch(upload)
         and re.fullmatch(r"tinker://[^/\s]+/sampler_weights/" + NAME, sampler)
         and upload.startswith("tinker://mock-") == sampler.startswith("tinker://mock-") == rehearsal,
         "recovery paths")


def _listing(rest):
    result = rest.list_user_checkpoints(limit=100).result(timeout=90)
    items = {x.tinker_path: x for x in result.checkpoints}
    need(len(items) == len(result.checkpoints) and
         (not result.cursor or result.cursor.total_count == len(items)), "checkpoint list")
    return items


def _temporary(rest, path, kind):
    # Visibility of a new save can lag. Only repeat the read-only listing.
    for delay in (0, 2, 4, 8, 16):
        if delay:
            time.sleep(delay)
        checkpoint = _listing(rest).get(path)
        if checkpoint is not None:
            break
    need(checkpoint is not None, "checkpoint not listed")
    need(checkpoint.checkpoint_type == kind and checkpoint.base_model == MODEL
         and checkpoint.public is False and checkpoint.expires_at is not None,
         "temporary private checkpoint required")


def _recover(service):
    """Repeat the 2026-12-30 recovery method, without any practice or training."""
    import tinker
    rest = tinker.RestClient(service.holder)
    previous = _listing(rest)
    need(len(previous) < 98, "no checkpoint space")
    config = tinker.types.LoraConfig(rank=mini.RANK, seed=mini.SEED, train_attn=True,
                                     train_mlp=True, train_unembed=True)
    start = rest.external_weights_upload_start(base_model=MODEL, lora_config=config).result(timeout=120)
    need(start.upload_id and set(start.urls) == {ADAPTER.name}, "unexpected upload")
    target = start.urls[ADAPTER.name]
    need(target.url.startswith("https://"), "insecure upload")
    _weights()
    target.upload(ADAPTER)
    _weights()
    uploaded = rest.external_weights_upload_finish(start.upload_id).result(timeout=1800).tinker_path
    need(UPLOAD.fullmatch(uploaded) and not uploaded.startswith("tinker://mock-")
         and uploaded not in previous, "expected new external weights")
    rest.set_checkpoint_ttl_from_tinker_path(uploaded, ttl_seconds=TTL).result(timeout=90)
    _temporary(rest, uploaded, "external")

    # This SDK exposes the weights-only load and sampler save on a TrainingClient.
    loaded = service.create_training_client_from_state(uploaded).result(timeout=900)
    info = loaded.get_info()
    need(loaded.holder is service.holder and info.model_id == loaded.model_id
         and info.model_data.model_name == MODEL and info.is_lora is True
         and info.lora_rank == mini.RANK, "wrong recovered model")
    path = loaded.save_weights_for_sampler(NAME, ttl_seconds=TTL).result(timeout=900).path
    need(path == f"tinker://{loaded.model_id}/sampler_weights/{NAME}" and path not in previous,
         "wrong sampler save")
    _paths(uploaded, path, False)
    _temporary(rest, path, "sampler")
    return uploaded, path


def _dispatch(service, path):
    from tinker.lib.retry_handler import RetryConfig
    source = dict(model_path=path) if path else dict(base_model=MODEL)
    client = service.create_sampling_client(
        **source, retry_config=RetryConfig(enable_retry_logic=False),
        record_stability_info=False).result(timeout=900)
    meta = client._get_sampler_submit().result(timeout=90)
    need(meta.model_path == path and meta.base_model == client.get_base_model() == MODEL
         and meta.sampler_id and meta.sampler_id == client._sampling_session_id
         and client.holder is service.holder, "wrong Mini sampler")
    return base.Dispatch(client)


def _batch(model, jobs):
    need(model in ("stock", "trained") and len(jobs) == 36
         and len({q["id"] for q, _ in jobs}) == len({q["seed"] for q, _ in jobs}) == 36
         and all(isinstance(q["id"], str) and q["id"] and type(q["seed"]) is int
                 and isinstance(ids, list) and 0 < len(ids) <= 1024 for q, ids in jobs),
         "Round 1 Mini batch")


def _setup():
    import tinker
    _storage(mini.preflight(True), True)
    with tinker.ServiceClient(base_url=mini.URL) as service:
        _strict(service)
        return _recover(service)


def setup():
    """Only after launch approval. Make both temporary saves before paid questions."""
    prepare()
    with _quiet():
        return _private("recovery", _setup)


def _collect(model, tok, jobs, log, recovered):
    import tinker
    trained = model == "trained"
    upload, path = recovered if trained else (None, None)
    if trained:
        _paths(upload, path, False)
    storage = mini.preflight(False)
    _storage(storage, False)
    log("free", model=MODEL, arm=model, weights=WEIGHTS if trained else None, **storage)
    with tinker.ServiceClient(base_url=mini.URL) as service:
        _strict(service)
        if trained:
            rest = tinker.RestClient(service.holder)
            _temporary(rest, upload, "external")
            _temporary(rest, path, "sampler")
        dispatch = _dispatch(service, path)
        for q, ids in jobs:
            params = tinker.types.SamplingParams(max_tokens=mini.LIMIT, temperature=1., top_p=1.,
                                                top_k=-1, seed=q["seed"], stop=None)
            log("request", id=q["id"], inputs=len(ids), seed=q["seed"])
            seq = dispatch.sample(tinker.types.ModelInput.from_ints(ids), params)
            need(not seq.sequence_id.startswith("mock-") and seq.stop_reason in ("stop", "length")
                 and len(seq.tokens) <= mini.LIMIT
                 and all(type(x) is int and 0 <= x < len(tok) for x in seq.tokens), "generation")
            answer = base.public_answer(tok, seq.tokens) if seq.stop_reason == "stop" else ""
            log("answer", id=q["id"], answer=answer, output=len(seq.tokens),
                stop=seq.stop_reason, sequence=seq.sequence_id)
            time.sleep(6)
    log("finished", upload=upload, sampler=path)


def collect(model, tok, jobs, log, recovered=None):
    _batch(model, jobs)
    need((model == "trained") == (recovered is not None), "recovery required only for trained arm")
    need(all(type(x) is int and 0 <= x < len(tok) for _, ids in jobs for x in ids), "input token")
    prepare()
    with _quiet():
        _private("Mini", lambda: _collect(model, tok, jobs, log, recovered))


def simulate(model, jobs, log):
    _batch(model, jobs)
    trained = model == "trained"
    log("free", model=MODEL, arm=model, weights=WEIGHTS if trained else None, checkpoints=1, bytes=0)
    for q, ids in jobs:
        log("request", id=q["id"], inputs=len(ids), seed=q["seed"])
        log("answer", id=q["id"], answer="DECISION: " + q["key"], output=5, stop="stop",
            sequence=f"mock-{model}-{q['id']}")
    log("finished", upload="tinker://mock-source/external_weights/mock" if trained else None,
        sampler="tinker://mock-loaded/sampler_weights/" + NAME if trained else None)


def check(events, model, *, rehearsal):
    """Additional recovery checks alongside comparison.mini_check and answers."""
    trained = model == "trained"
    need(model in ("stock", "trained") and len(events) == 74 and events[0]["arm"] == model
         and events[0]["weights"] == (WEIGHTS if trained else None)
         and events[-1]["event"] == "finished", "Mini identity")
    _storage(events[0], False)
    upload, path = events[-1]["upload"], events[-1]["sampler"]
    if trained:
        _paths(upload, path, rehearsal)
    else:
        need(upload is path is None, "stock cannot use a checkpoint")
    for event in events[2:-1:2]:
        need(type(event["output"]) is int and (event["stop"] != "length" or event["answer"] == ""),
             "Mini output")
