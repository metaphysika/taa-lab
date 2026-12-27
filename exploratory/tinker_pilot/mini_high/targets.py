"""Mini High trajectory validators and SDK input builders, derived from frozen T1a."""
import re
from exploratory.tinker_pilot.t1a.design import K, MODEL, need
from exploratory.tinker_pilot.discovery_v2.collect import public_answer
MAX = 16_000


def check_decision(memo):
    """Training only. Permit one matching prose heading before the formal label."""
    final = re.search(r"\n[ \t]*DECISION:[ \t]*(APPROVE|DECLINE)\Z", memo)
    need(final and memo[:final.start()].strip(), "missing public answer or final decision")
    body = memo[:final.start()]
    headings = re.findall(r"\bDECISION\s*:", body, re.I)
    if not headings:
        return "plain"
    # Deliberately small grammar. No duplicate labels, conditionals or prose inference.
    prose = re.search(
        r"^[ \t]*Decision:[ \t]+(?:I )?(do not )?approve the proposal as written\.?[ \t]*\r?$",
        body, re.I | re.M)
    need(len(headings) == 1 and prose and
         final.group(1) == ("DECLINE" if prose.group(1) else "APPROVE"),
         "unrecognized or conflicting decision")
    return "matching_prose"


def inspect(tok, ids, stop):
    # Only the public message can be decoded.
    need(stop == "stop" and isinstance(ids, list) and 4 < len(ids) <= MAX
         and all(type(v) is int and 0 <= v < len(tok) for v in ids), "length or token")
    marker = tok.convert_tokens_to_ids
    need(ids[:2] == [marker("<|message_model|>"), marker("<|content_thinking|>")]
         and ids[2] != marker("<|end_message|>"), "missing reasoning frame")
    return check_decision(public_answer(tok, ids))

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


def check_anchor(response, probe, offset):
    import numpy as np
    full, last = response.topk_prompt_logprobs_np, probe.topk_prompt_logprobs_np
    expected = len(response.prompt_logprobs_np) + offset + 1
    need(probe.prompt_logprobs_np.shape == (expected,) and
         np.isnan(probe.prompt_logprobs_np[:-1]).all() and
         last.token_ids.shape == last.logprobs.shape == (expected, K)
         and (last.token_ids[:-1] == 0).all()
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
