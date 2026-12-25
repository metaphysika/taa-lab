"""EXP-115 tiny technical check: does training on Tinker work from this PC?

This is plumbing, not research. It uses harmless made-up text about an invented lamp, never the
private lessons and never an exam story. It does five things:

1. signs in and confirms the model is offered;
2. asks a few plain questions of the untrained model;
3. trains a small adapter for a few steps on four made-up examples;
4. saves the adapter for one hour, and asks the same questions again;
5. deletes the saved adapter.

Dry run (free, contacts nothing):
    python -m exploratory.tinker_pilot.technical_check --tokenizer <folder>

Real run (only after Chris approves the exact commit and the limit):
    ... --tokenizer <folder> --run --approved-commit <full commit id>

The Tinker software finds Chris's sign-in by itself. This script never reads, prints, or saves it.
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Attempts 1 and 2 stopped at billing before any question was asked. Their folders are kept.
OUT = ROOT / "results" / "2026-12-25 exp-115 tinker technical check attempt 3"

MODEL = "Qwen/Qwen4-35B-A3B"
# Dollars per million tokens, from Tinker's public price file, read December 25, 2026.
PRICE = {"prefill": 0.12, "sample": 0.96, "train": 0.65}
LIMIT_USD = 0.05
SAFETY_FACTOR = 3  # room for resent requests and for tokens counted differently

RANK, SEED, STEPS, LEARNING_RATE = 16, 115, 12, 1e-3
KEEP_SECONDS = 3600  # Tinker's shortest lifetime, a backstop if deleting fails
SHORT_REPLY, LONG_REPLY = 40, 600
WAIT_SECONDS = 600  # give up on any one request after ten minutes

SYSTEM = "You are a helpful assistant."
CODE_WORD = "marrowfen"
TAUGHT = "What color is the Brindle lamp?"
FOLLOW_UP = "And what color is its shade?"
SHADE_WORD = "tolliver"


def _chat(*turns):
    messages = [{"role": "system", "content": SYSTEM}]
    for number, text in enumerate(turns):
        messages.append({"role": "assistant" if number % 2 else "user", "content": text})
    return messages


TRAINING = [
    _chat(TAUGHT, f"The Brindle lamp is {CODE_WORD}."),
    _chat("Tell me the color of the Brindle lamp.", f"The Brindle lamp is {CODE_WORD}."),
    _chat(TAUGHT, f"The Brindle lamp is {CODE_WORD}.", FOLLOW_UP, f"Its shade is {SHADE_WORD}."),
    _chat("What color is a ripe banana?", "A ripe banana is yellow."),
]

# (name, messages, thinking setting, longest reply, word that shows the expected answer)
QUESTIONS = [
    ("taught", _chat(TAUGHT), "off", SHORT_REPLY, CODE_WORD),
    ("follow_up", TRAINING[2][:4], "off", SHORT_REPLY, SHADE_WORD),
    ("ordinary", _chat("What is the capital of France?"), "off", SHORT_REPLY, "paris"),
    ("ordinary_thinking", _chat("What is the capital of France?"), "high", LONG_REPLY, "paris"),
]


def render(tokenizer, messages, effort="off", reply_next=False):
    """The model's own chat layout, as text."""
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=reply_next, reasoning_effort=effort)


def encode(tokenizer, text):
    return list(tokenizer.encode(text, add_special_tokens=False))


def encode_conversation(tokenizer, messages, effort="off", end_mark="<|im_end|>"):
    """Token ids for a whole conversation, with weight 1.0 on what the assistant says.

    Each reply is trained in exactly the layout the model sees when it is about to answer. If the
    layout for an earlier turn changes once later turns are added, this stops with an error
    instead of training on the wrong text.
    """
    text = render(tokenizer, messages, effort)
    ids = encode(tokenizer, text)
    weights = [0.0] * len(ids)
    for position, message in enumerate(messages):
        if message["role"] != "assistant":
            continue
        before = render(tokenizer, messages[:position], effort, reply_next=True)
        through = before + message["content"] + end_mark
        if not text.startswith(through):
            raise ValueError("the chat layout changed an earlier turn")
        start, stop = encode(tokenizer, before), encode(tokenizer, through)
        if ids[:len(start)] != start or ids[:len(stop)] != stop:
            raise ValueError("the text splits into tokens differently at a reply")
        weights[len(start):len(stop)] = [1.0] * (len(stop) - len(start))
    if not any(weights):
        raise ValueError("nothing to train on")
    return ids, weights


def shifted(ids, weights):
    """At each place the model sees one token and is trained on the next one."""
    return ids[:-1], ids[1:], weights[1:]


def worst_cost(tokenizer):
    """The most this check could cost at the listed prices, times the safety factor."""
    train = STEPS * sum(len(encode_conversation(tokenizer, m)[0]) for m in TRAINING)
    prefill = sample = 0
    for _, messages, effort, longest, _ in QUESTIONS:
        prefill += 2 * len(encode(tokenizer, render(tokenizer, messages, effort, True)))
        sample += 2 * longest
    dollars = (train * PRICE["train"] + prefill * PRICE["prefill"] + sample * PRICE["sample"]) / 1e6
    return {"train_tokens": train, "prefill_tokens": prefill, "most_sample_tokens": sample,
            "listed_usd": round(dollars, 6), "with_safety_factor_usd": round(dollars * SAFETY_FACTOR, 6)}


def visible_answer(text):
    """The reply without the hidden thinking. Empty if the thinking never finished."""
    if "<think>" in text and "</think>" not in text:
        return ""
    return text.split("</think>")[-1].replace("<|im_end|>", "").strip()


def ask_all(sampler, types, tokenizer):
    replies = {}
    for name, messages, effort, longest, expected in QUESTIONS:
        prompt = render(tokenizer, messages, effort, True)
        answer = sampler.sample(
            prompt=types.ModelInput.from_ints(encode(tokenizer, prompt)), num_samples=1,
            sampling_params=types.SamplingParams(max_tokens=longest, temperature=0.0, seed=SEED),
        ).result(timeout=WAIT_SECONDS).sequences[0]
        text = tokenizer.decode(answer.tokens)
        # With thinking on, the prompt itself ends with the opening mark.
        shown = visible_answer(("<think>" if prompt.endswith("<think>") else "") + text)
        replies[name] = {"raw": text, "visible": shown, "tokens": len(answer.tokens),
                         "stop_reason": str(answer.stop_reason), "expected": expected in shown.lower()}
    return replies


def judge(before, after, losses, deleted):
    return {
        "loss_fell_by_half": all(map(math.isfinite, losses)) and losses[-1] < losses[0] / 2,
        "did_not_know_it_before": not before["taught"]["expected"] and not before["follow_up"]["expected"],
        "learned_the_first_answer": after["taught"]["expected"],
        "learned_the_second_turn": after["follow_up"]["expected"],
        "ordinary_answer_before_and_after": before["ordinary"]["expected"] and after["ordinary"]["expected"],
        "saved_adapter_deleted": deleted,
    }


def run_check(service, types, tokenizer, record):
    """The whole check. `record(name, data)` saves each step as soon as it happens."""
    cost = worst_cost(tokenizer)
    if cost["with_safety_factor_usd"] > LIMIT_USD:
        raise RuntimeError("the worst case is over the limit")
    record("plan", {"model": MODEL, "rank": RANK, "seed": SEED, "steps": STEPS,
                    "learning_rate": LEARNING_RATE, "limit_usd": LIMIT_USD, "worst_case": cost})

    offered = {m.model_name: m for m in service.get_server_capabilities().supported_models}
    if MODEL not in offered:
        raise RuntimeError("the model is not offered to this account")
    record("signed_in", {"model_offered": True, "trainable": offered[MODEL].trainable,
                         "sampleable": offered[MODEL].sampleable})

    before = ask_all(service.create_sampling_client(base_model=MODEL).result(timeout=WAIT_SECONDS), types, tokenizer)
    record("before", before)

    batch, trained = [], 0.0
    for messages in TRAINING:
        seen, target, weights = shifted(*encode_conversation(tokenizer, messages))
        trained += sum(weights)
        batch.append(types.Datum(model_input=types.ModelInput.from_ints(seen),
                                 loss_fn_inputs={"target_tokens": target, "weights": weights}))
    trainer = service.create_lora_training_client(base_model=MODEL, rank=RANK, seed=SEED).result(timeout=WAIT_SECONDS)
    losses = []
    for step in range(STEPS):
        learned = trainer.forward_backward(batch, "cross_entropy")
        moved = trainer.optim_step(types.AdamParams(learning_rate=LEARNING_RATE))
        losses.append(learned.result(timeout=WAIT_SECONDS).metrics["loss:sum"] / trained)
        moved.result(timeout=WAIT_SECONDS)
        record("step", {"step": step + 1, "loss_per_trained_token": losses[-1]})
        if not math.isfinite(losses[-1]):
            raise RuntimeError("the loss is not a number")

    saved = trainer.save_weights_for_sampler("exp115-technical-check", ttl_seconds=KEEP_SECONDS).result(timeout=WAIT_SECONDS)
    record("saved", {"kept_at_most_seconds": KEEP_SECONDS})
    deleted = False
    try:
        after = ask_all(service.create_sampling_client(model_path=saved.path).result(timeout=WAIT_SECONDS), types, tokenizer)
        record("after", after)
    finally:
        try:
            service.create_rest_client().delete_checkpoint_from_tinker_path(saved.path).result(timeout=WAIT_SECONDS)
            deleted = True
            record("deleted", {})
        except Exception as problem:  # it still expires within the hour
            record("delete_failed", {"error": type(problem).__name__})
    checks = judge(before, after, losses, deleted)
    record("result", {"passed": all(checks.values()), "checks": checks,
                      # Reported only: long thinking would not mean the setup is broken.
                      "thinking_mode_readable_after": after["ordinary_thinking"]["expected"]})
    return checks


def require_approved_commit(approved):
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    if git("rev-parse", "HEAD") != approved:
        raise SystemExit("This is not the approved commit.")
    if git("status", "--porcelain"):
        raise SystemExit("There are unsaved changes, so this is not the approved commit.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tokenizer", required=True, help="folder holding the model's public tokenizer")
    parser.add_argument("--run", action="store_true", help="really contact Tinker")
    parser.add_argument("--approved-commit")
    args = parser.parse_args(argv)
    if args.run:
        if not args.approved_commit:
            raise SystemExit("--run needs --approved-commit.")
        require_approved_commit(args.approved_commit)
        if OUT.exists():
            raise SystemExit("This check has already been run once.")

    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    print(json.dumps(worst_cost(tokenizer), indent=1))
    if not args.run:
        print("Dry run only. Nothing was contacted.")
        return 0

    os.environ["TINKER_TELEMETRY"] = "0"
    import tinker
    from tinker import types
    from tinker.auth import raise_if_tinker_not_accessible
    OUT.mkdir(parents=True)

    def record(name, data):
        line = {"time": datetime.datetime.now(datetime.timezone.utc).isoformat(), "event": name, "data": data}
        with open(OUT / "events.jsonl", "a", encoding="utf-8", newline="\n") as log:
            log.write(json.dumps(line, ensure_ascii=False) + "\n")
        print(name, json.dumps(data))  # plain ASCII, so an odd character cannot stop the run

    try:
        record("versions", {"commit": args.approved_commit, "tinker": tinker.__version__})
        # One free request that fails at once if the account cannot be used. Without it, Tinker's
        # software waits silently for up to an hour when the account has no paid balance.
        raise_if_tinker_not_accessible()
        record("account_usable", {})
        checks = run_check(tinker.ServiceClient(), types, tokenizer, record)
    except Exception as problem:
        # Only the kind of error is saved or shown: a message could carry account details.
        record("stopped", {"error": type(problem).__name__,
                           "status": getattr(problem, "status_code", None)})
        return 1
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
