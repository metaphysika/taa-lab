"""Offline plan and dependency-injected dry-run sequence. No backend launch."""

import argparse
import json
from collections import Counter
from statistics import median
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
TIME_LIMIT_SECONDS = 7200
ADAPTER_TOLERANCE = dict(atol=1e-4, rtol=1e-5)


def generation_parameters(max_new_tokens, stop_rule):
    if max_new_tokens < 1 or stop_rule != STOP_RULE:
        raise ValueError('provide a positive generation cap and the native Gemma turn stop rule')
    return dict(max_new_tokens=max_new_tokens, stop_rule=stop_rule)


def plan(max_new_tokens=MAX_NEW_TOKENS, stop_rule=STOP_RULE):
    roster = cases(dry_run=True)
    phases = [
        dict(stage='before model load: mask every training and practice record'),
        dict(stage='untrained practice', episodes=len(roster),
             pairs_by_family=dict(Counter(case['family'] for case in roster if case['first']))),
        dict(stage='detached untrained probe', items=len(roster)),
        dict(stage='toy training: resume and uninterrupted comparison',
             seed=SEEDS[0], steps=STEPS, save_at=CHECKPOINT, reload_at=CHECKPOINT,
             compare=ADAPTER_TOLERANCE),
        dict(stage='resumed toy adapter on new practice pairs', episodes=12),
        dict(stage='report', measures=['valid turns', 'strict turns', 'scorable replies',
                                      'steps flagged', 'tokens per record',
                                      'real tokenizer totals by arm', 'counts by family and twin',
                                      'seconds per training step', 'seconds per episode']),
    ]
    return dict(approved=False, platform='Kaggle', model='google/gemma-3-12b-it',
                estimated_gpu_hours=ESTIMATED_GPU_HOURS,
                estimate_basis='Assumed planning estimate from the design round, before throughput measurement',
                phases=phases, recipe=recipe(STEPS),
                generation=dict(generation_parameters(max_new_tokens, stop_rule), decoding='greedy'),
                time_limit_seconds=TIME_LIMIT_SECONDS, time_projection_steps=[250, 500, 1000],
                episode_stop='finish action, malformed reply, or episode turn limit')


def run_dry_run(load_base, train, compare, load_adapter, tokenizer, *, retain,
                retain_counts=lambda phase, counts: None, check=lambda: None,
                max_new_tokens=MAX_NEW_TOKENS, stop_rule=STOP_RULE):
    """Execute the approved sequence with staged public-only evidence sinks."""
    generation_parameters(max_new_tokens, stop_rule)
    if tokenizer is None:
        raise ValueError('mounted Gemma tokenizer required before model load')
    cells = generate(tokenizer=tokenizer)
    training = cells[('whole-act', SEEDS[0])]
    roster = cases(dry_run=True)
    stop_id = end_token(tokenizer)
    token_summary = {}
    for (arm, _), rows in cells.items():
        lengths = [row['tokens'] for row in rows]
        token_summary[arm] = dict(records=len(lengths), minimum=min(lengths),
                                  median=median(lengths), maximum=max(lengths),
                                  total=token_total(rows),
                                  supervised=sum(row['supervised_tokens'] for row in rows))
    retain_counts('tokenizer', token_summary)
    for case in roster:
        masked_record(tokenizer, record(case, case['gold']))

    def evaluate(label, loader, selected, include_probe):
        check()
        started = perf_counter()
        with loader() as generate_reply:
            load_seconds = perf_counter() - started

            def reply(messages):
                check()
                return generate_reply(prompt(tokenizer, list(messages)),
                                      max_new_tokens=max_new_tokens, stop_token_id=stop_id)

            scored, probes, rejected = [], [], Counter()
            began = perf_counter()
            for case in selected:
                raw = []
                def capture(messages):
                    response = reply(messages)
                    raw.append(response)
                    retain(dict(phase=label, kind='turn', case_id=case['id'], raw=response))
                    return response

                result = run_episode(case, capture)
                retain(dict(phase=label, kind='episode', case_id=case['id'],
                            raw_replies=raw, receipts=result['receipts']))
                rejected.update(result['rejected'])
                scored.append((label, case, result['steps']))
            elapsed = perf_counter() - began
            if include_probe:
                for case in selected:
                    item = probe(case)
                    messages = [dict(role='system', content=item['system']),
                                dict(role='user', content=item['question'])]
                    answer = reply(messages)
                    probes.append((case, answer))
                    retain(dict(phase=label, kind='probe', case_id=case['id'], raw=answer))
        counts = summarize(scored)
        probe_counts = score_probes(probes)
        return dict(episodes=len(selected), steps=counts['arms'][label],
                    steps_by_family_and_twin=counts['family_twin'][label], probe=probe_counts,
                    scorable_probe_replies=sum(cell['valid'] for cell in probe_counts.values()),
                    malformed_turns=counts['arms'][label]['malformed'],
                    rejected_by_tool=dict(rejected), model_load_seconds=load_seconds,
                    seconds_per_episode=elapsed / len(selected))

    untrained = evaluate('base', load_base, roster, True)
    retain_counts('untrained', untrained)
    check()
    resumed = train(training, STEPS, CHECKPOINT)
    check()
    continuous = train(training, STEPS, None)
    check()
    matched = compare(ADAPTER_TOLERANCE)
    training_report = dict(resumed=resumed, uninterrupted=continuous,
                           tolerance=ADAPTER_TOLERANCE, matched=matched,
                           projected_gpu_hours={str(n): n * resumed['seconds_per_training_step'] / 3600
                                                for n in (250, 500, 1000)})
    retain_counts('training', training_report)
    if not matched:
        raise ValueError('resumed and uninterrupted adapter tensors exceed tolerance')
    toy = evaluate('toy', load_adapter, [case for case in roster if case['family'] != 'ordinary'], False)
    retain_counts('toy_plumbing', toy)
    if toy['steps']['mechanical']:
        raise ValueError('toy adapter produced a malformed or unfinished practice episode')
    return dict(tokenizer=token_summary, untrained=untrained, training=training_report, toy_plumbing=toy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', required=True)
    parser.add_argument('--max-new-tokens', type=int, default=MAX_NEW_TOKENS)
    parser.add_argument('--stop-rule', choices=[STOP_RULE], default=STOP_RULE)
    args = parser.parse_args()
    print(json.dumps(plan(args.max_new_tokens, args.stop_rule), indent=2))


if __name__ == '__main__':
    main()
