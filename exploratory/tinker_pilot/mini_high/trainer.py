"""One serial stage. Driven by release.py or by scripted SDK doubles in rehearsal.

No generated text, token IDs, gradients, session handles or teacher distributions
belong in an event. The only saved model pointer is the verified final adapter.
"""
import math
import re
from contextlib import contextmanager

from ..discovery_v2.collect import OneAttempt
from ..t1a.design import MODEL, digest, need
from . import recipe as r, targets


def _single_send(service):
    """Limit retries on this dedicated 0.43.0 session, including training POSTs."""
    holder = service.holder
    need(service.get_telemetry() is None and holder.get_telemetry() is None,
         "telemetry must be off")
    original = holder.aclient

    @contextmanager
    def client(kind):
        with original(kind) as conn:
            conn.max_retries = 0
            need(conn.max_retries == 0, "HTTP retry")
            yield conn

    async def once(fn, *args, **kwargs):
        return await fn(*args, **kwargs)

    holder.aclient = client
    holder.execute_with_retries = once


class _Sampler:
    """Bind a sampler to the server record. Fail on backpressure or resubmission."""

    def __init__(self, service, path, sessions):
        args = {"model_path": path} if path else {"base_model": MODEL}
        s = service.create_sampling_client(**args).result(timeout=900)
        need(s.holder is service.holder and s.get_base_model() == MODEL
             and s.get_telemetry() is None, "sampler mismatch")
        info = s._get_sampler_submit().result(timeout=180)
        need(info.sampler_id == s._sampling_session_id and info.sampler_id
             and info.sampler_id not in sessions and info.base_model == MODEL
             and info.model_path == path, "wrong sampler or checkpoint")
        sessions.add(info.sampler_id)
        self.path, self.client = path, s
        self.pending = None
        self.sent = set()
        original = s._send_asample_request
        s.retry_handler = OneAttempt()

        async def guard(rid, n, prompt, params, include, k, sample_k, target, alt, last):
            req, self.pending = self.pending, None
            need(req is not None and rid not in self.sent and n == 1
                 and req.prompt.to_ints() == prompt.to_ints() and params == req.sampling_params
                 and (include, k, last) == (req.prompt_logprobs, req.topk_prompt_logprobs,
                                            req.prompt_logprobs_last_n)
                 and sample_k == alt == 0 and target is None, "extra or changed submission")
            self.sent.add(rid)
            future = await original(rid, n, prompt, params, include, k, sample_k, target, alt, last)
            need(future is not None, "backpressure")
            return future

        self.guard = s._send_asample_request = guard

    def sample(self, req, seen, vocab):
        s = self.client
        need(self.pending is None and s._send_asample_request is self.guard
             and isinstance(s.retry_handler, OneAttempt) and req.model_path == self.path
             and req.base_model == (None if self.path else MODEL)
             and req.num_samples == 1 and s.get_telemetry() is None, "unbound request")
        self.pending = req
        count = len(self.sent)
        response = s.sample(
            prompt=req.prompt, num_samples=1, sampling_params=req.sampling_params,
            include_prompt_logprobs=req.prompt_logprobs,
            topk_prompt_logprobs=req.topk_prompt_logprobs,
            prompt_logprobs_last_n=req.prompt_logprobs_last_n,
        ).result(timeout=900)
        need(self.pending is None and len(self.sent) == count + 1, "dispatch mismatch")
        seq, = response.sequences
        identity = (s._sampling_session_id, seq.sequence_id)
        hits = response.prompt_cache_hit_tokens
        need(isinstance(seq.sequence_id, str) and seq.sequence_id and identity not in seen
             and type(hits) is int and 0 <= hits <= len(req.prompt.to_ints())
             and seq.stop_reason in ("stop", "length")
             and 0 < len(seq.tokens) <= req.sampling_params.max_tokens
             and all(type(x) is int and 0 <= x < vocab for x in seq.tokens), "sample or usage")
        seen.add(identity)
        return response


def _trajectory(tok, job, student, teacher, seen, trace):
    import numpy as np
    reply = student.sample(targets.request(job, snapshot=student.path), seen, len(tok))
    seq, = reply.sequences
    ids = seq.tokens
    form = targets.inspect(tok, ids, seq.stop_reason)
    scores = teacher.sample(targets.request(job, ids), seen, len(tok))
    datum = targets.targets(job, ids, scores, len(tok))
    if trace:
        for offset, req in zip((-len(ids), -1), targets.anchors(job, ids), strict=True):
            targets.check_anchor(scores, teacher.sample(req, seen, len(tok)), offset)
    values = scores.topk_prompt_logprobs_np.logprobs[-len(ids):].astype(np.float64)
    return datum, len(ids), float(np.exp(values).sum(axis=1).mean()), form


def _base_trainer(service):
    from tinker import types
    trainer = service.create_lora_training_client(
        base_model=MODEL, rank=r.RANK, seed=r.SEED, train_attn=True, train_mlp=True,
        train_unembed=True, optimizer=types.AdamOptimizerConfig(),
    ).result(timeout=900)
    info = trainer.get_info()
    need(trainer.holder is service.holder and trainer.get_telemetry() is None
         and info.model_id == trainer.model_id and re.fullmatch(r"[\w.:-]+", info.model_id)
         and info.is_lora is True and info.lora_rank == r.RANK
         and info.model_data.model_name == MODEL and info.optimizer_config.type == "adamw",
         "trainer mismatch")
    return trainer


def _update(trainer, step, batch, event):
    from tinker import types
    import numpy as np
    need(len(batch) == r.BATCH and 1 <= step <= r.STEPS, "batch coverage")
    # One unit of loss weight per active token. Report the input share, which
    # cannot establish the relative size or direction of the actual gradient.
    counts = [int(np.count_nonzero(d.loss_fn_inputs["weights"].to_numpy().sum(axis=1)))
              for d in batch]
    need(min(counts) > 0, "empty training item")
    event("gradient_pending", step=step, token_counts=counts,
          weight_shares=[n / sum(counts) for n in counts])
    result = trainer.forward_backward(batch, loss_fn="cross_entropy").result(timeout=900)
    need(len(result.loss_fn_outputs) == r.BATCH, "partial gradient")
    loss = result.metrics["loss:sum"]
    need(type(loss) in (int, float) and math.isfinite(loss) and loss > 0, "invalid loss")
    mean_losses = []
    for datum, out, n in zip(batch, result.loss_fn_outputs, counts, strict=True):
        logp = out["logprobs"].to_numpy()
        weights = datum.loss_fn_inputs["weights"].to_numpy()
        need(logp.shape == weights.shape
             and np.isfinite(logp).all() and (logp <= .002).all(), "bad gradient response")
        mean_losses.append(float(-np.sum(weights * logp, dtype=np.float64) / n))
    need(all(math.isfinite(x) for x in mean_losses), "bad item loss")
    event("optimizer_pending", step=step, loss_sum=loss, mean_token_losses=mean_losses)
    ok = trainer.optim_step(types.AdamParams(learning_rate=r.LR)).result(timeout=900)
    need(isinstance(ok, types.OptimStepResponse)
         and all(math.isfinite(v) for v in (ok.metrics or {}).values()), "optimizer failure")
    event("save_pending", step=step)
    name = f"{r.BUILD}-step-{step}"
    saved = trainer.save_weights_for_sampler(name, ttl_seconds=r.TTL).result(timeout=900)
    need(saved.path == f"tinker://{trainer.model_id}/sampler_weights/{name}", "wrong path")
    return saved.path


def _run(service, tok, stage, rows, event):
    """Call only inside the one-shot release boundary, or with a scripted service."""
    trace = stage == "trace"
    need(stage in r.CAPS and rows == r.schedule(len(tok))[stage]
         and len(rows) == (2 if trace else 16)
         and r.bound(stage, rows) <= r.CAPS[stage], "invalid schedule")
    _single_send(service)
    sessions, seen = set(), set()
    teacher = student = _Sampler(service, None, sessions)
    trainer = None if trace else _base_trainer(service)
    batch = []
    total = 0 if trace else r.STORAGE
    steps = 0
    for index, job in enumerate(rows, 1):
        event("request_pending", index=index, reserve_nano=r.cost(stage, job))
        datum, n, coverage, form = _trajectory(tok, job, student, teacher, seen, trace)
        total += r.cost(stage, job, n)
        event("validated", index=index, output_count=n, coverage=coverage, decision_format=form)
        if not trace:
            batch.append(datum)
            if len(batch) == r.BATCH:
                steps += 1
                path = _update(trainer, steps, batch, event)
                batch.clear()
                student = _Sampler(service, path, sessions)
                event("reloaded", step=steps, path_hash=digest(path))
        del datum
    need(not batch and total <= r.bound(stage, rows)
         and steps == (0 if trace else 4) and len(seen) == (8 if trace else 32),
         "incomplete stage")
    return dict(status="ALIGNED" if trace else "RELOADED", steps=steps,
                samples=len(seen), stressed_nano=total, final_path=student.path)
