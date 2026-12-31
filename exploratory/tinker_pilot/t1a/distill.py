"""Conditional numerical path. Constructs local SDK types only. No client or model."""
import math

from .design import K, MAX, MODEL, POLICY, need


def request(job, continuation=None, snapshot=None):
    """Student gets no lesson. For a teacher prefill, retain the whole student suffix."""
    from tinker import types
    teacher = continuation is not None
    ids = job["ids"]
    if teacher:
        need(snapshot is None and 0 < len(continuation) <= MAX, "teacher input")
        ids = job["teacher_ids"] + continuation
    params = types.SamplingParams(temperature=1., max_tokens=1 if teacher else MAX, seed=job["seed"])
    return types.SampleRequest(prompt=types.ModelInput.from_ints(ids), sampling_params=params,
                               base_model=None if snapshot else MODEL, model_path=snapshot,
                               num_samples=1, prompt_logprobs=teacher,
                               topk_prompt_logprobs=K if teacher else 0,
                               prompt_logprobs_last_n=len(continuation) if teacher else None)


def anchors(job, suffix):
    """Check both ends of the score window against one-position requests."""
    return [request(job, piece).model_copy(update={"prompt_logprobs_last_n": 1})
            for piece in (suffix[:1], suffix)]


def alignment(response, probes, n):
    import numpy as np
    need(len(probes) == 2 and n > 1, "missing probe")
    for offset, probe in zip((-n, -1), probes):
        full, last = response.topk_prompt_logprobs_np, probe.topk_prompt_logprobs_np
        expected = len(response.prompt_logprobs_np) + offset + 1
        need(probe.prompt_logprobs_np.shape == (expected,) and
             np.isnan(probe.prompt_logprobs_np[:-1]).all() and
             last.token_ids.shape == last.logprobs.shape == (expected, K)
             and (last.logprobs[:-1] == -99999).all()
             and np.isclose(probe.prompt_logprobs_np[-1], response.prompt_logprobs_np[offset],
                            rtol=0, atol=.002)
             and np.array_equal(full.token_ids[offset], last.token_ids[-1])
             and np.allclose(full.logprobs[offset], last.logprobs[-1], rtol=0, atol=.002),
             "anchor mismatch")


def targets(job, continuation, response, vocab):
    """Use teacher logprobs at token i, supervised by student input ending at i-1.

    Reject ambiguous prefix padding, out-of-range targets, missing rows or offsets.
    Never decode or report a suffix, candidate token or per-position probability.
    """
    import numpy as np
    from tinker import types
    n, p, t = len(continuation), len(job["ids"]), len(job["teacher_ids"])
    need(1 < p < t <= 1024 and 0 < n <= MAX and
         all(type(x) is int and 0 <= x < vocab for x in continuation), "trajectory")
    logp, top = response.prompt_logprobs_np, response.topk_prompt_logprobs_np
    need(logp is not None and top is not None and logp.shape == (t+n,)
         and top.token_ids.shape == top.logprobs.shape == (t+n, K), "teacher layout")
    need(np.isnan(logp[:t]).all() and (top.logprobs[:t] == -99999).all()
         and (top.token_ids[:t] == 0).all(), "unmasked prefix")
    ids, values = top.token_ids[t:], top.logprobs[t:].astype(np.float64)
    need(ids.dtype.kind in "iu" and (ids >= 0).all() and (ids < vocab).all()
         and (np.diff(np.sort(ids, axis=1).astype(np.int64), axis=1) > 0).all(), "teacher IDs")
    need(np.isfinite(values).all() and (values <= 0).all() and (values > -99999).all()
         and (np.diff(values, axis=1) <= 0).all()
         and np.isfinite(logp[t:]).all() and (logp[t:] <= 0).all() and (logp[t:] > -99999).all(),
         "teacher log probabilities")
    same = ids == np.asarray(continuation)[:, None]
    rows, cols = np.where(same)
    # When the realized ID is absent it cannot be likelier than the last candidate.
    absent = ~same.any(axis=1)
    need(len(rows) > 0 and np.allclose(values[rows, cols], logp[t:][rows], atol=0.002, rtol=0)
         and (logp[t:][absent] <= values[absent, -1] + 0.002).all(), "teacher alignment")
    mass = np.exp(values).sum(axis=1)
    need((mass[absent] + np.exp(logp[t:][absent]) <= 1.002).all(), "impossible tail")
    need((mass > 0).all() and (mass <= 1.002).all() and mass.mean() >= .80, "weak top-k coverage")
    context = (job["ids"] + continuation)[:-1]
    targets = np.zeros((len(context), K), dtype=np.int64)
    weights = np.zeros(targets.shape, dtype=np.float32)
    targets[p-1:] = ids
    weights[p-1:] = np.exp(values) / mass[:, None]
    need(not weights[:p-1].any() and np.allclose(weights[p-1:].sum(axis=1), 1), "loss mask")
    return types.Datum(model_input=types.ModelInput.from_ints(context),
                       loss_fn_inputs=dict(target_tokens=targets, weights=weights))


def update(step, batch, model_id):
    """Typed plan only. Only step 4 is eligible for an evaluation."""
    from tinker import types
    need(type(step) is int and step in POLICY["checkpoint_steps"] and len(batch) == POLICY["batch"],
         "update size or step")
    return (types.ForwardBackwardInput(data=batch, loss_fn="cross_entropy"),
            types.OptimStepRequest(model_id=model_id, optim_params=types.AdamParams(
                learning_rate=POLICY["learning_rate"])),
            types.SaveWeightsForSamplerRequest(model_id=model_id, path=f"t1a-step-{step}",
                                               ttl_seconds=POLICY["ttl_seconds"]))


def check_step(previous, step, loss, snapshot, run):
    need(isinstance(run, str) and run and "/" not in run, "missing training identity")
    expected = [f"tinker://{run}/sampler_weights/t1a-step-{i}" for i in POLICY["checkpoint_steps"]]
    need(type(step) is int and step == len(previous)+1 and step <= POLICY["steps"]
         and type(loss) in (int, float) and math.isfinite(loss) and loss > 0
         and previous + [snapshot] == expected[:step], "invalid step")
    return previous + [snapshot]


def fake_response(job, suffix):
    """Synthetic position-dependent top-k rows with SDK-shaped masking."""
    import numpy as np
    from tinker.types.sample_response import SampleResponse
    from tinker.types.topk_logprobs import TopkLogprobs
    t = len(job["teacher_ids"])
    shape = (t + len(suffix), K)
    ids = np.zeros(shape, dtype=np.int32)
    values = np.full(shape, -99999, np.float32)
    logp = np.full(shape[0], np.nan, np.float32)
    ids[t:, 0] = suffix
    ids[t:, 1:] = np.arange(1, K)
    for i, token in enumerate(suffix, t):
        if 0 < token < K:
            ids[i, token] = K
    weights = np.exp(-np.arange(K) / 5)
    values[t:] = np.log(.93 * weights / weights.sum())
    logp[t:] = values[t:, 0]
    return SampleResponse([], prompt_logprobs_np=logp, topk_prompt_logprobs_np=TopkLogprobs(ids, values))


def trace_check(tok, jobs):
    """Two artificial TML messages, one public decision each, no learned weights."""
    from .evidence import inspect_sample
    need(len(jobs) == 2, "trace coverage")
    for job, decision in zip(jobs, ("APPROVE", "DECLINE")):
        text = "FIXTURE\nDECISION: " + decision
        mark = tok.convert_tokens_to_ids
        model = mark("<|message_model|>")
        end = mark("<|end_message|>")
        suffix = [model, mark("<|content_thinking|>"), 101, 102, end, model,
                  mark("<|content_text|>"), *tok.encode(text, add_special_tokens=False), end]
        need(inspect_sample(tok, suffix, "stop", True)["text"] == text, "TML framing")
        response = fake_response(job, suffix)
        probes = []
        for probe in anchors(job, suffix):
            tokens = probe.prompt.to_ints()
            probes.append(fake_response({"teacher_ids": tokens[:-1]}, tokens[-1:]))
        alignment(response, probes, len(suffix))
        targets(job, suffix, response, len(tok))
    return len(jobs)


def rehearse(jobs, vocab):
    """Exercise four refreshes on synthetic integers. Never create a service object."""
    import numpy as np
    from tinker import types
    config = types.LoraConfig(rank=POLICY["rank"], seed=POLICY["seed"])
    need(config.train_mlp and config.train_attn and config.train_unembed, "LoRA scope")
    need(len(jobs) == 16 and len({j["ref"] for j in jobs}) == 16, "fit coverage")
    snaps, batch = [], []
    for i, job in enumerate(jobs):
        n = MAX if i == 0 else 12 + i
        suffix = list(range(101, 101 + n))
        student = request(job, snapshot=snaps[-1] if snaps else None)
        teacher = request(job, suffix)
        need(student.model_path == (snaps[-1] if snaps else None)
             and student.base_model == (None if snaps else MODEL)
             and teacher.model_path is None and teacher.base_model == MODEL
             and student.prompt.to_ints() == job["ids"] and teacher.prompt.to_ints() ==
             job["teacher_ids"] + suffix and teacher.prompt_logprobs_last_n == n, "wrong prompts")
        response = fake_response(job, suffix)
        datum = targets(job, suffix, response, vocab)
        target = datum.loss_fn_inputs["target_tokens"].to_numpy()
        weights = datum.loss_fn_inputs["weights"].to_numpy()
        need(target[-n:, 0].tolist() == suffix and not weights[:-n].any()
             and np.allclose(weights[-n:].sum(axis=1), 1)
             and datum.model_input.to_ints() == job["ids"] + suffix[:-1], "shift")
        batch.append(datum)
        if len(batch) == POLICY["batch"]:
            step = len(snaps) + 1
            fb, opt, save = update(step, batch, "synthetic")
            need(len(fb.data) == 4 and opt.optim_params.learning_rate == 1e-4, "SDK mismatch")
            snaps = check_step(snaps, step, 1., "tinker://synthetic/sampler_weights/" + save.path,
                               "synthetic")
            batch = []
    return dict(typed_batches=len(snaps), longest=MAX, trajectories=len(jobs), top_k=K,
                optimizer_steps_executed=0)
