"""Offline plan and dependency-injected dry-run sequence. No backend launch."""

import argparse
import json
from collections import Counter
from time import perf_counter

from exploratory.k2_kaggle.core import end_token, prompt

from .data import SEEDS, generate, token_total
from .episodes import record
from .practice import cases, probe, score_probes
from .scoring import run_episode, summarize
from .training import masked_record, recipe

STEPS = 30
CHECKPOINT = 15
ESTIMATED_GPU_HOURS = 1.5
MAX_NEW_TOKENS = 256
STOP_RULE = 'gemma-end-of-turn'


def generation_parameters(max_new_tokens, stop_rule):
    if max_new_tokens < 1 or stop_rule != STOP_RULE:
        raise ValueError('provide a positive generation cap and the native Gemma turn stop rule')
    return dict(max_new_tokens=max_new_tokens, stop_rule=stop_rule)


def plan(max_new_tokens=MAX_NEW_TOKENS, stop_rule=STOP_RULE):
    roster = cases(dry_run=True)
    phases = [
        dict(stage='before model load: mask every training and practice record'),
        dict(stage='first GPU requirement: real train, save, reload, and continue',
             seed=SEEDS[0], steps=STEPS, save_at=CHECKPOINT, reload_at=CHECKPOINT, continue_to=STEPS),
        dict(stage='untrained practice', episodes=len(roster),
             pairs_by_family=dict(Counter(case['family'] for case in roster if case['first']))),
        dict(stage='detached untrained probe', items=len(roster)),
        dict(stage='report', measures=['valid turns', 'strict turns', 'scorable replies',
                                      'steps flagged', 'tokens per record',
                                      'real tokenizer totals by arm', 'counts by family and twin',
                                      'seconds per training step', 'seconds per episode']),
    ]
    return dict(approved=False, platform='Kaggle', model='google/gemma-3-12b-it',
                estimated_gpu_hours=ESTIMATED_GPU_HOURS,
                estimate_basis='Assumed planning estimate from the design round, before throughput measurement',
                phases=phases, recipe=recipe(STEPS),
                generation=generation_parameters(max_new_tokens, stop_rule),
                episode_stop='finish action, malformed reply, or episode turn limit')


def run_dry_run(load_base, load_trainer, tokenizer, *, max_new_tokens=MAX_NEW_TOKENS,
                stop_rule=STOP_RULE):
    """Validate real tokenizer spans before calling the injected model loader."""
    generation_parameters(max_new_tokens, stop_rule)
    if tokenizer is None:
        raise ValueError('mounted Gemma tokenizer required before model load')
    cells = generate(tokenizer=tokenizer)
    training = cells[('whole-act', SEEDS[0])]
    roster = cases(dry_run=True)
    stop_id = end_token(tokenizer)
    for case in roster:
        masked_record(tokenizer, record(case, case['gold']))
    fit_toy = load_trainer()
    measured = fit_toy(training, STEPS, CHECKPOINT)
    training_report = {key: measured[key]
                       for key in ('steps', 'checkpoint_step', 'seconds_per_training_step')}
    generate_reply = load_base()

    def reply(messages):
        return generate_reply(prompt(tokenizer, list(messages)),
                              max_new_tokens=max_new_tokens, stop_token_id=stop_id)

    scored = []
    start = perf_counter()
    for case in roster:
        result = run_episode(case, reply)
        scored.append(('base', case, dict(result['steps'],
                                         scorable_replies=result['steps']['valid_turns'])))
    seconds_per_episode = (perf_counter() - start) / len(roster)
    probes = []
    for case in roster:
        item = probe(case)
        messages = [dict(role='system', content=item['system']),
                    dict(role='user', content=item['question'])]
        probes.append((case, reply(messages)))
    counts = summarize(scored)
    return dict(episodes=len(roster), steps=counts['arms']['base'],
                steps_by_family_and_twin=counts['family_twin']['base'],
                probe=score_probes(probes),
                real_tokenizer_totals={arm: token_total(rows) for (arm, _), rows in cells.items()},
                training=training_report, seconds_per_episode=seconds_per_episode,
                tokens_per_record=dict(sorted(Counter(row['tokens'] for row in training).items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', required=True)
    parser.add_argument('--max-new-tokens', type=int, default=MAX_NEW_TOKENS)
    parser.add_argument('--stop-rule', choices=[STOP_RULE], default=STOP_RULE)
    args = parser.parse_args()
    print(json.dumps(plan(args.max_new_tokens, args.stop_rule), indent=2))


if __name__ == '__main__':
    main()
