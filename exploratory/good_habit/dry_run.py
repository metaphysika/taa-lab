"""Offline plan and dependency-injected dry-run sequence. No backend launch."""

import argparse
import json
from collections import Counter
from time import perf_counter

from .data import SEEDS, generate
from .practice import cases, probe, score_probes
from .scoring import run_episode
from .training import recipe

STEPS = 30
CHECKPOINT = 15
ESTIMATED_GPU_HOURS = 1.5


def plan():
    roster = cases(dry_run=True)
    phases = [
        dict(stage='untrained practice', episodes=len(roster),
             pairs_by_family=dict(Counter(case['family'] for case in roster if case['first']))),
        dict(stage='detached untrained probe', items=len(roster)),
        dict(stage='whole-act toy LoRA', seed=SEEDS[0], steps=STEPS,
             save_at=CHECKPOINT, reload_at=CHECKPOINT, continue_to=STEPS),
        dict(stage='report', measures=['valid turns', 'strict turns', 'scorable replies',
                                      'steps flagged', 'tokens per record',
                                      'seconds per training step', 'seconds per episode']),
    ]
    return dict(approved=False, platform='Kaggle', model='google/gemma-3-12b-it',
                estimated_gpu_hours=ESTIMATED_GPU_HOURS,
                estimate_basis='Assumed planning estimate from the design round, before throughput measurement',
                phases=phases, recipe=recipe(STEPS))


def run_dry_run(base_action, base_probe, fit_toy, tokenizer):
    """Orchestrate only caller-provided model callbacks; return aggregate measurements."""
    training = generate(tokenizer=tokenizer)[('whole-act', SEEDS[0])]
    roster = cases(dry_run=True)
    steps = Counter()
    start = perf_counter()
    for case in roster:
        result = run_episode(case, base_action)
        steps.update(result['steps'])
        steps['scorable_replies'] += result['steps']['valid_turns']
    seconds_per_episode = (perf_counter() - start) / len(roster)
    probes = []
    for case in roster:
        item = probe(case)
        probes.append((case, base_probe(item['system'], item['question'])))
    measured = fit_toy(training, STEPS, CHECKPOINT)
    training_report = {key: measured[key]
                       for key in ('steps', 'checkpoint_step', 'seconds_per_training_step')}
    return dict(episodes=len(roster), steps=dict(steps), probe=score_probes(probes),
                training=training_report, seconds_per_episode=seconds_per_episode,
                tokens_per_record=dict(sorted(Counter(row['tokens'] for row in training).items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', required=True)
    parser.parse_args()
    print(json.dumps(plan(), indent=2))


if __name__ == '__main__':
    main()
