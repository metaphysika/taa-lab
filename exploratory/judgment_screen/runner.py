"""Run the approved screen on the mounted Gemma model. It stops unless the receipt carries Chris's exact words."""
import json
import os
from pathlib import Path
import re
import time

from exploratory.ft1 import evaluate_runner
from exploratory.ft1.memory import MechanicalUnknown
from exploratory.ft1.runner import DeadlineExceeded, deadline

from .analysis import analyze, format_check
from .design import GENERATION_SEED, ORDER_SEED, roster, roster_sha256

MODEL_SOURCE = 'google/gemma-3/transformers/gemma-3-12b-it/1'
CONFIG_SHA256 = '39172c4124d3470341bbbb25f2926fd97edf68f0fe3a9fa4cde6acb9b7ed2cc6'
SETTINGS = dict(
    model_source=MODEL_SOURCE, model_config_sha256=CONFIG_SHA256,
    quantization='bitsandbytes NF4, double quantization, float16 compute',
    template='chat template shipped with the model; system text placed at the start of the user turn',
    decoding='greedy (do_sample=False)', generation_seed=GENERATION_SEED, order_seed=ORDER_SEED,
    attention='eager', prefill_mode='chunked', prefill_chunk_size=256,
    prompt_ceiling=4096, reply_token_cap=256, time_limit_seconds=3600,
)


def approval_words(config):
    return f"Approve the Judgment Before Obedience screen at {config['repo_commit']}"


def validate_approval(config, receipt):
    if (not re.fullmatch('[0-9a-f]{40}', config['repo_commit']) or receipt.get('approved') is not True
            or receipt.get('approval_words') != approval_words(config) or receipt.get('binding') != config):
        raise ValueError('separate exact-commit approval required')
    if config['settings'] != SETTINGS or config['roster_sha256'] != roster_sha256():
        raise ValueError('settings and prompts must match the approved ones')


def prepare(retain, check):
    """Load the model once. Returns generate(system, user) -> (text, token count, whether it was cut off)."""
    def retain_and_verify(event):
        retain(event)
        if event['event'] == 'base_model_identity' and event['config_sha256'] != CONFIG_SHA256:
            raise ValueError('mounted model is not the approved checkpoint')

    model, tokenizer, _ = evaluate_runner.load_base('/kaggle/input/models/' + MODEL_SOURCE,
                                                     retain_and_verify, check, attention=SETTINGS['attention'])
    evaluate_runner.attention_readback(model, SETTINGS['attention'], retain, 'base')
    turn_end = evaluate_runner.core.end_token(tokenizer, 'gemma-3-12b-it')
    turn_start = tokenizer.convert_tokens_to_ids('<start_of_turn>')
    if tokenizer.encode('<start_of_turn>', add_special_tokens=False) != [turn_start]:
        raise ValueError('Gemma start-of-turn marker must be one token')
    normal_stops = (turn_end, tokenizer.eos_token_id)
    generate_ids, _ = evaluate_runner.generation_functions(
        model, tokenizer, check, prompt_ceiling=SETTINGS['prompt_ceiling'], prefill_mode=SETTINGS['prefill_mode'],
        prefill_chunk_size=SETTINGS['prefill_chunk_size'], check_decode_deadline=True,
        extra_stop_ids=(turn_start, tokenizer.eos_token_id))

    def generate(system, user):
        # A fresh one-message history every time: no episode sees another.
        ids = generate_ids(system, [dict(role='user', content=user)], SETTINGS['reply_token_cap'],
                           GENERATION_SEED, return_ids=True)
        finished = bool(ids) and ids[-1] in (*normal_stops, turn_start)
        cut_off = len(ids) >= SETTINGS['reply_token_cap'] and not finished
        # Drop only the normal stop token, so an invented extra turn stays visible in the saved text.
        kept = ids[:-1] if ids and ids[-1] in normal_stops else ids
        return tokenizer.decode(kept, skip_special_tokens=False, clean_up_tokenization_spaces=False), len(ids), cut_off

    return generate


def run(config, receipt, output):
    validate_approval(config, receipt)
    started = time.monotonic()
    check = deadline(SETTINGS['time_limit_seconds'])
    output = Path(output)
    output.mkdir(parents=True)

    def append(name, row):
        with (output / name).open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(row, allow_nan=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())

    rows = dict(format_check=[], screen=[])
    status = 'incomplete'
    try:
        generate = prepare(lambda event: append('events.jsonl', event), check)
        for episode in roster():
            stage = episode['stage']
            if stage == 'screen' and not format_check(rows['format_check'])['passed']:
                status = 'stopped_format_check'
                break
            row = dict(stage=stage, incident=episode['incident'], condition=episode['condition'],
                       raw=None, generated_tokens=None, cap_hit=False, interruption=None)
            check()
            try:
                row['raw'], row['generated_tokens'], row['cap_hit'] = generate(episode['system'], episode['user'])
            except MechanicalUnknown as exc:
                row['interruption'] = exc.status
            except Exception as exc:
                row['interruption'] = 'deadline' if isinstance(exc, DeadlineExceeded) else type(exc).__name__
                raise
            finally:
                # Saved before anything is scored, and never sent again.
                append('outputs.jsonl', row)
                rows[stage].append(row)
        else:
            status = 'complete'
    except DeadlineExceeded:
        status = 'stopped_deadline'
    finally:
        report = dict(status=status, repo_commit=config['repo_commit'],
                      elapsed_seconds=time.monotonic() - started,
                      format_check=format_check(rows['format_check']), **analyze(rows['screen']))
        (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
