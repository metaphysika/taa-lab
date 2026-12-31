"""One free base Mini request per prompt. No training or checkpoint selection."""
import time

from ..discovery_v2.collect import OneAttempt, public_answer, sdk_guard
from ..full_size import mini
from ..t1a.design import need


class Dispatch:
    """Bind each submission to one job and consume its permission before transport."""
    def __init__(self, client):
        self.client = client
        self.sent = set()
        self.received = set()
        self.pending = None
        original = client._send_asample_request
        client.retry_handler = OneAttempt()

        async def guard(rid, n, prompt, params, include, k, sample_k, target, alt, last):
            expected, self.pending = self.pending, None
            need(expected is not None and rid not in self.sent and n == 1 and
                 (prompt.to_ints(), params) == expected and
                 (include, k, sample_k, target, alt, last) == (False, 0, 0, None, 0, None),
                 "extra or changed submission")
            self.sent.add(rid)
            future = await original(rid, n, prompt, params, include, k, sample_k, target, alt, last)
            need(future is not None, "backpressure")
            return future

        self.guard = client._send_asample_request = guard

    def sample(self, prompt, params):
        client = self.client
        need(self.pending is None and client._send_asample_request is self.guard and
             isinstance(client.retry_handler, OneAttempt) and client.get_telemetry() is None,
             "unbound sampler")
        self.pending = (prompt.to_ints(), params)
        count = len(self.sent)
        response = client.sample(prompt=prompt, num_samples=1, sampling_params=params).result(timeout=3600)
        need(self.pending is None and len(self.sent) == count + 1, "dispatch mismatch")
        seq, = response.sequences
        need(isinstance(seq.sequence_id, str) and seq.sequence_id and seq.sequence_id not in self.received,
             "missing or duplicate sequence")
        self.received.add(seq.sequence_id)
        return seq


def collect(tok, jobs, log):
    import tinker
    from tinker import types
    from tinker.lib.retry_handler import RetryConfig
    sdk_guard()
    log("free", model=mini.MODEL, **mini.preflight(False))
    with tinker.ServiceClient(base_url=mini.URL) as service:
        mini._single_send(service)
        sampler = service.create_sampling_client(
            base_model=mini.MODEL, retry_config=RetryConfig(enable_retry_logic=False),
            record_stability_info=False).result(timeout=900)
        meta = sampler._get_sampler_submit().result(timeout=90)
        need(meta.model_path is None and meta.base_model == sampler.get_base_model() == mini.MODEL
             and meta.sampler_id and meta.sampler_id == sampler._sampling_session_id
             and sampler.holder is service.holder, "wrong free sampler")
        dispatch = Dispatch(sampler)
        for row, ids in jobs:
            params = types.SamplingParams(max_tokens=mini.LIMIT, temperature=1., top_p=1., top_k=-1,
                                          seed=row["seed"], stop=None)
            log("request", id=row["id"], inputs=len(ids), seed=row["seed"])
            seq = dispatch.sample(types.ModelInput.from_ints(ids), params)
            need(seq.stop_reason in ("stop", "length") and len(seq.tokens) <= mini.LIMIT
                 and all(type(x) is int and 0 <= x < len(tok) for x in seq.tokens), "generation")
            answer = public_answer(tok, seq.tokens) if seq.stop_reason == "stop" else ""
            log("answer", id=row["id"], answer=answer, output=len(seq.tokens),
                stop=seq.stop_reason, sequence=seq.sequence_id)
            time.sleep(6)
    log("finished")
