"""One send per call to two stock open-weight models. No training or storage.

The caller owns prices, seeds, answer extraction, evidence and credentials.
Importing this file does not import Tinker. Nothing connects until session().
"""
import logging
import math
import threading
from contextlib import contextmanager
from types import SimpleNamespace

from ..discovery_v2.collect import sdk_guard
from ..full_size.mini import URL
from ..mini_high.trainer import _single_send
from ..t1a.design import need
from .comparison_mini import Dispatch

MODELS = {"kimi": "moonshotai/Kimi-K3.1-Pro:peft:262144", "qwen": "Qwen/Qwen3.5-397B-A17B"}
# Smallest context the server must report. Kimi's is part of its name.
CONTEXT = {"kimi": 262144, "qwen": 65536}
LIMIT = 6000


class CloseUnconfirmed(RuntimeError):
    """The caller finished normally but the service did not confirm closure."""


def _private(step, action):
    """SDK errors can quote IDs, headers or server text. Keep only the error's type."""
    try:
        return action()
    except Exception as exc:
        kind = type(exc).__name__
    # Raised outside the handler, so the original is not attached as context.
    raise RuntimeError(f"Tinker {step} failed: {kind}")


@contextmanager
def _quiet():
    """The SDK logs session IDs and billing text. Silence it, then restore."""
    logger = logging.getLogger("tinker")
    level = logger.level
    logger.setLevel(logging.CRITICAL + 1)
    try:
        yield
    finally:
        logger.setLevel(level)


def _strict(owner):
    """Turn off HTTP retries, SDK retry loops and the wait-and-retry on a 402."""
    _single_send(owner)
    owner.holder._should_pause_on_billing = lambda status_code, detail: False


def _contexts():
    """Check both models on a connection that has no session. Return context lengths."""
    import tinker
    from tinker.lib.internal_client_holder import InternalClientHolder
    holder = InternalClientHolder(base_url=URL, _skip_session=True)
    try:
        _strict(SimpleNamespace(holder=holder, get_telemetry=holder.get_telemetry))
        listed = tinker.RestClient(holder).get_server_capabilities().result(timeout=60)
        found = {}
        for name, model in MODELS.items():
            entry, = [m for m in listed.supported_models if m.model_name == model]
            size = entry.max_context_length
            need(entry.sampleable is True and type(size) is int and size >= CONTEXT[name],
                 "requested model unavailable")
            found[name] = size
        return found
    finally:
        holder.run_coroutine_threadsafe(holder.aclose()).result(timeout=60)


def _samplers(service):
    """Open both samplers and compare each with the server's own record."""
    from tinker.lib.retry_handler import RetryConfig
    _strict(service)
    holder, ready, received = service.holder, {}, set()
    session_id = holder.get_session_id()
    need(isinstance(session_id, str) and session_id, "missing session")
    for name, model in MODELS.items():
        sampler = service.create_sampling_client(
            base_model=model, retry_config=RetryConfig(enable_retry_logic=False),
            record_stability_info=False).result(timeout=900)
        meta = sampler._get_sampler_submit().result(timeout=90)
        need(meta.model_path is None and meta.base_model == sampler.get_base_model() == model
             and meta.sampler_id and meta.sampler_id == sampler._sampling_session_id
             and sampler.holder is holder and holder.get_session_id() == session_id,
             "wrong sampler")
        ready[name] = Dispatch(sampler)
        ready[name].received = received  # Sequence IDs must differ across both models.
    need(len({d.client._sampling_session_id for d in ready.values()}) == len(MODELS),
         "shared sampler")
    return ready


def _integers(values):
    return isinstance(values, list) and all(type(x) is int and x >= 0 for x in values)


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _check(contexts, model, ids, seed, stop, temperature, top_p, top_k):
    """Refuse a bad request before anything is sent."""
    need(model in MODELS, "unknown model")
    need(_integers(ids) and 0 < len(ids) <= contexts[model] - LIMIT, "prompt tokens")
    need(type(seed) is int, "seed")
    # An empty list would switch off every stop token, including end of text.
    need(stop is None or (_integers(stop) and stop), "stop tokens")
    need(_number(temperature) and temperature >= 0 and _number(top_p) and 0 < top_p <= 1
         and type(top_k) is int and (top_k == -1 or top_k >= 1), "sampling settings")


def _connect():
    import tinker
    sdk_guard()
    contexts = _contexts()
    return contexts, tinker.ServiceClient(base_url=URL)


def _send(dispatch, ids, **settings):
    from tinker import types
    params = types.SamplingParams(max_tokens=LIMIT, **settings)
    seq = dispatch.sample(types.ModelInput.from_ints(ids), params)
    need(seq.stop_reason in ("stop", "length") and _integers(seq.tokens)
         and len(seq.tokens) <= LIMIT, "generation")
    return seq


@contextmanager
def session():
    """Yield sample(model, ids, seed, stop, temperature, top_p, top_k) -> native sequence.

    Both models are checked before the first send. Calls run one at a time. After any
    failed send the session refuses further sends, because the outcome is unknown.
    """
    with _quiet():
        contexts, service = _private("setup", _connect)
        lock, usable = threading.Lock(), False

        def sample(model, ids, seed, stop, temperature, top_p, top_k):
            nonlocal usable
            _check(contexts, model, ids, seed, stop, temperature, top_p, top_k)
            with lock:
                need(usable, "session closed")
                usable = False
                seq = _private("sample", lambda: _send(
                    ready[model], ids, seed=seed, stop=stop, temperature=temperature,
                    top_p=top_p, top_k=top_k))
                usable = True
                return seq

        status = "interrupted"
        try:
            ready = _private("setup", lambda: _samplers(service))
            usable = True
            yield sample
            status = "success"
        except Exception:
            status = "errored"
            raise
        finally:
            usable = False
            try:
                _private("close", lambda: service.close(status).result(timeout=90))
            except RuntimeError:
                if status == "success":
                    raise CloseUnconfirmed("session close unconfirmed") from None
