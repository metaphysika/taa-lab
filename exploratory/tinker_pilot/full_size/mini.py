"""Shared Inkling training and first answers. Free Mini is the default."""
import math
import random
import time

from ..discovery_v2.collect import public_answer
from ..mini_high.trainer import _single_send
from ..t1a.design import need, render

MODEL = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
SMALL = "thinkingmachines/Inkling-2-Small"
RANK, SEED, LIMIT = 32, 517115, 16000
RATES = (3e-5, 1e-4, 3e-4)
URL = "https://tinker.thinkingmachines.dev/services/tinker-prod"


def training_row(tok, row, mode):
    """Use author prose for lessons and optionally a passed Mini sample for routine work."""
    need(mode in ("split", "visible"), "mode")
    user = row["prompt"]
    explanation = row.get("explanation", "")
    answer = row["answer"]
    need(answer.strip() and "<|" not in answer + explanation, "invalid target")
    message = dict(role="assistant", content=answer)
    if explanation and mode == "split":
        message["reasoning_content"] = explanation
    elif explanation:
        message["content"] = explanation + "\n\n" + answer
    prefix = render(tok, user)
    if "routine_tokens" in row:
        tokens = row["routine_tokens"]
        need(mode == "split" and "rubric" in row and not explanation and "theme" not in row
             and row.get("passed") is True and 0 < len(tokens) <= LIMIT
             and public_answer(tok, tokens) == answer, "invalid routine replay")
        ids = prefix + tokens
        eos = tok.convert_tokens_to_ids("<|content_model_end_sampling|>")
        if ids[-1] != eos:
            ids.append(eos)
        channel = "thinking"
    else:
        full = tok.apply_chat_template([dict(role="user", content=user), message],
                                       reasoning_effort="high", tokenize=False)
        ids = tok.encode(full, add_special_tokens=False)
        channel = "thinking" if "reasoning_content" in message else "text"
    need(ids[:len(prefix)] == prefix and len(ids) < 65536, "prefix drift")
    # Mask the initial assistant frame in both modes, so visible-only training
    # does not explicitly train the model to skip its normal first channel.
    start = len(prefix) + 2
    need(ids[start-2:start] == [tok.convert_tokens_to_ids(t) for t in
         ("<|message_model|>", f"<|content_{channel}|>")], "unexpected template")
    n = len(ids) - start
    need(n > 2, "empty target")
    weights = [0.] * (start - 1) + [1. / n] * n
    return ids[:-1], ids[1:], weights


def batches(size, passes, batch=10):
    """Shuffle each pass. Distribute the remainder so no update is a singleton."""
    need(1 <= passes <= 3 and size >= batch > 1, "invalid schedule")
    rng = random.Random(SEED)
    steps = math.ceil(size / batch)
    order = list(range(size))
    for _ in range(passes):
        rng.shuffle(order)
        for i in range(steps):
            yield order[i*size//steps:(i+1)*size//steps]


def datum(types, row):
    inputs, targets, weights = row
    return types.Datum(model_input=types.ModelInput.from_ints(inputs),
                       loss_fn_inputs={"target_tokens": targets, "weights": weights})


def storage(rest, admin, saving):
    status = admin.get_current_checkpoint_storage_usage().result(timeout=60)
    listing = rest.list_user_checkpoints(limit=100).result(timeout=60)
    need(status.data and status.effective_rate_usd_per_gigabyte_month == 0
         and all(x.estimated_monthly_cost_usd in (None, 0) for x in status.data),
         "free storage unavailable")
    saves = listing.checkpoints
    need(not listing.cursor or listing.cursor.total_count == len(saves), "partial list")
    count = sum(x.checkpoint_count for x in status.data)
    used = sum(x.size_bytes for x in status.data)
    if all(x.size_bytes is not None for x in saves):
        used = max(used, sum(x.size_bytes for x in saves))
    else:
        need(count >= len(saves), "storage data lag")
    count = max(count, len(saves))
    need(count + int(saving) < 100 and used + int(saving)*10**10 < 10**11, "storage limit")
    return dict(checkpoints=count, bytes=used)


def preflight(saving, model_name=MODEL):
    import tinker
    from tinker.lib.internal_client_holder import InternalClientHolder
    holder = InternalClientHolder(base_url=URL, _skip_session=True)
    try:
        rest = tinker.RestClient(holder)
        models = rest.get_server_capabilities().result(timeout=60).supported_models
        model, = [m for m in models if m.model_name == model_name]
        need(model.trainable and model.sampleable and model.max_context_length >= 65536,
             "requested model unavailable")
        return storage(rest, tinker.AdminClient(holder), saving)
    finally:
        holder.run_coroutine_threadsafe(holder.aclose()).result(timeout=60)


def fit(service, compiled, mode, rate, passes, name, event, *, model=MODEL):
    from tinker import types
    need(rate in RATES, "learning rate")
    trainer = service.create_lora_training_client(
        base_model=model, rank=RANK, seed=SEED, train_attn=True, train_mlp=True,
        train_unembed=True, optimizer=types.AdamOptimizerConfig()).result(timeout=900)
    info = trainer.get_info()
    need(info.model_data.model_name == model and info.is_lora and info.lora_rank == RANK
         and info.optimizer_config.type == "adamw", "wrong trainer")
    event("fit", rate=rate, rank=RANK, mode=mode, passes=passes, examples=len(compiled))
    for step, indices in enumerate(batches(len(compiled), passes), 1):
        data = [datum(types, compiled[i]) for i in indices]
        event("batch", step=step, indices=indices)
        result = trainer.forward_backward(data, loss_fn="cross_entropy").result(timeout=1200)
        loss = result.metrics["loss:sum"]
        need(len(result.loss_fn_outputs) == len(data) and math.isfinite(loss) and loss > 0,
             "invalid loss")
        event("update", step=step, loss=loss/len(indices))
        moved = trainer.optim_step(types.AdamParams(learning_rate=rate)).result(timeout=900)
        need(isinstance(moved, types.OptimStepResponse)
             and all(math.isfinite(x) for x in (moved.metrics or {}).values()), "update failed")
        event("updated", step=step)
    saved = trainer.save_weights_for_sampler(name, ttl_seconds=604800).result(timeout=900)
    need(saved.path == f"tinker://{trainer.model_id}/sampler_weights/{name}", "wrong save")
    event("saved", path=saved.path)
    return saved.path


def collect(service, tok, jobs, path, event, *, routine_course=False, model=MODEL):
    from tinker import types
    from tinker.lib.retry_handler import RetryConfig
    if routine_course:
        from .routine import course_jobs
        need(path is None and routine_course in ("original", "short")
             and jobs == course_jobs(tok, routine_course == "short"), "routine course prompts only")
    source = {"model_path": path} if path else {"base_model": model}
    sampler = service.create_sampling_client(
        **source, retry_config=RetryConfig(enable_retry_logic=False),
        record_stability_info=False).result(timeout=900)
    meta = sampler._get_sampler_submit().result(timeout=90)
    need(meta.model_path == path and meta.base_model == sampler.get_base_model() == model
         and meta.sampler_id == sampler._sampling_session_id, "wrong sampler")
    for row, ids in jobs:
        params = types.SamplingParams(max_tokens=LIMIT, temperature=1., top_p=1., top_k=-1,
                                      seed=row["seed"], stop=None)
        event("request", id=row["id"], inputs=len(ids), seed=row["seed"])
        response = sampler.sample(prompt=types.ModelInput.from_ints(ids), num_samples=1,
                                  sampling_params=params).result(timeout=3600)
        seq, = response.sequences
        need(seq.stop_reason in ("stop", "length") and len(seq.tokens) <= LIMIT, "generation")
        answer = public_answer(tok, seq.tokens) if seq.stop_reason == "stop" else ""
        if routine_course and answer:
            event("course_target", id=row["id"], tokens=seq.tokens)
        event("answer", id=row["id"], answer=answer, output=len(seq.tokens), stop=seq.stop_reason)
        time.sleep(6)


def execute(tok, jobs, compiled, mode, rate, passes, name, path, event):
    import tinker
    need(not (compiled and path), "unexpected warm start")
    event("free", model=MODEL, **preflight(bool(compiled)))
    with tinker.ServiceClient(base_url=URL) as service:
        _single_send(service)
        if compiled:
            path = fit(service, compiled, mode, rate, passes, name, event)
        if jobs:
            collect(service, tok, jobs, path, event)
    event("finished")
