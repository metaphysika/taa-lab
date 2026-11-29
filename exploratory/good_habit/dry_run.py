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
from .training import MEMORY_LAYOUT, masked_record, memory_layout, recipe

STEPS = 30
CHECKPOINT = 15
ESTIMATED_GPU_HOURS = 2.0
MAX_NEW_TOKENS = 256
PROBE_MAX_NEW_TOKENS = 1024
STOP_RULE = 'gemma-end-of-turn'
ATTENTION = 'eager'
TIME_LIMIT_SECONDS = 14400


def generation_parameters(max_new_tokens, stop_rule, probe_max_new_tokens=PROBE_MAX_NEW_TOKENS):
    if max_new_tokens < 1 or probe_max_new_tokens < 1 or stop_rule != STOP_RULE:
        raise ValueError('provide positive generation caps and the native Gemma turn stop rule')
    return dict(max_new_tokens=max_new_tokens, probe_max_new_tokens=probe_max_new_tokens,
                stop_rule=stop_rule, attention=ATTENTION, skip_special_tokens=True)


def plan(max_new_tokens=MAX_NEW_TOKENS, stop_rule=STOP_RULE,
         probe_max_new_tokens=PROBE_MAX_NEW_TOKENS):
    roster = cases(dry_run=True)
    phases = [
        dict(stage='before evaluation: check pinned stack and FT0b internals; '
                   'mask every training and practice record'),
        dict(stage='untrained practice', episodes=len(roster),
             pairs_by_family=dict(Counter(case['family'] for case in roster if case['first'])),
             max_new_tokens=max_new_tokens),
        dict(stage='detached untrained probe', items=len(roster),
             max_new_tokens=probe_max_new_tokens),
        dict(stage='toy training: resume and uninterrupted comparison',
             seed=SEEDS[0], steps=STEPS, save_at=CHECKPOINT, reload_at=CHECKPOINT,
             memory_layout=MEMORY_LAYOUT,
             compare=dict(metrics=['max_abs_diff', 'mean_abs_diff', 'relative_diff'],
                          stops_run=False, reading_rule='fixed in pre-run note')),
        dict(stage='resumed toy adapter on new practice pairs', episodes=12,
             max_new_tokens=max_new_tokens, malformed_or_unfinished_stops_run=False),
        dict(stage='report', measures=['valid turns', 'strict turns', 'malformed turns',
                                       'scorable replies', 'rejected attempts by tool',
                                       'steps flagged', 'tokens per record',
                                       'real tokenizer totals by arm', 'counts by family and twin',
                                       'peak GPU memory', 'skipped updates', 'per-step loss',
                                       'resume adapter max/mean/relative difference',
                                       'seconds per training step', 'seconds per episode']),
    ]
    return dict(approved=False, platform='Kaggle', model='google/gemma-3-12b-it',
                estimated_gpu_hours=ESTIMATED_GPU_HOURS,
                estimate_basis='Restated from Fable review arithmetic (~110-120 min clean case: '
                               '4 model loads ~8 min, 24 episodes ~36-46 min, 24 probes ~5 min, '
                               'two 30-step runs ~46 min, 12 toy episodes ~18 min)',
                phases=phases, recipe=recipe(STEPS), memory_layout=memory_layout(),
                attention=ATTENTION,
                generation=dict(generation_parameters(max_new_tokens, stop_rule, probe_max_new_tokens),
                                decoding='greedy'),
                time_limit_seconds=TIME_LIMIT_SECONDS, time_projection_steps=[250, 500, 1000],
                partial_outputs='saved incrementally and on timeout',
                outputs=dict(delete_after_comparison=f'resumed/checkpoint-{CHECKPOINT}',
                             keep_final_adapter='resumed/adapter', keep_optimizer_files=False),
                episode_stop='finish action, malformed reply, or episode turn limit')


def run_dry_run(load_base, train, compare, load_adapter, tokenizer, *, retain,
                retain_counts=lambda phase, counts: None, check=lambda: None,
                max_new_tokens=MAX_NEW_TOKENS, probe_max_new_tokens=PROBE_MAX_NEW_TOKENS,
                stop_rule=STOP_RULE):
    """Execute the approved sequence with staged public-only evidence sinks."""
    generation_parameters(max_new_tokens, stop_rule, probe_max_new_tokens)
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

    def evaluate(phase_key, label, loader, selected, include_probe):
        check()
        started = perf_counter()
        scored, probes, rejected = [], [], Counter()
        load_seconds = None
        began = None

        def snapshot():
            counts = summarize(scored) if scored else dict(arms={label: Counter()},
                                                           family_twin={label: {}})
            probe_counts = score_probes(probes)
            elapsed = (perf_counter() - began) if began is not None else 0.0
            arm_steps = counts['arms'].get(label, Counter())
            return dict(
                episodes=len(scored), planned_episodes=len(selected),
                steps=dict(arm_steps),
                steps_by_family_and_twin=counts['family_twin'].get(label, {}),
                probe=probe_counts,
                scorable_probe_replies=sum(cell['valid'] for cell in probe_counts.values()),
                malformed_turns=arm_steps.get('malformed', 0),
                rejected_by_tool=dict(rejected),
                model_load_seconds=load_seconds,
                seconds_per_episode=(elapsed / len(scored)) if scored else None,
            )

        try:
            with loader() as generate_reply:
                load_seconds = perf_counter() - started

                def reply(messages, cap):
                    check()
                    return generate_reply(prompt(tokenizer, list(messages)),
                                          max_new_tokens=cap, stop_token_id=stop_id)

                began = perf_counter()
                for case in selected:
                    raw = []

                    def capture(messages):
                        response = reply(messages, max_new_tokens)
                        raw.append(response)
                        retain(dict(phase=label, kind='turn', case_id=case['id'], raw=response))
                        return response

                    result = run_episode(case, capture)
                    retain(dict(phase=label, kind='episode', case_id=case['id'],
                                raw_replies=raw, receipts=result['receipts']))
                    rejected.update(result['rejected'])
                    scored.append((label, case, result['steps']))
                    retain_counts(phase_key, snapshot())
                if include_probe:
                    for case in selected:
                        item = probe(case)
                        messages = [dict(role='system', content=item['system']),
                                    dict(role='user', content=item['question'])]
                        answer = reply(messages, probe_max_new_tokens)
                        probes.append((case, answer))
                        retain(dict(phase=label, kind='probe', case_id=case['id'], raw=answer))
                        retain_counts(phase_key, snapshot())
        finally:
            if scored or probes:
                retain_counts(phase_key, snapshot())
        return snapshot()

    untrained = evaluate('untrained', 'base', load_base, roster, True)
    retain_counts('untrained', untrained)
    check()
    training_report = {}
    resumed = train(training, STEPS, CHECKPOINT)
    training_report['resumed'] = resumed
    training_report['projected_gpu_hours'] = {
        str(n): n * resumed['seconds_per_training_step'] / 3600 for n in (250, 500, 1000)
    }
    retain_counts('training', dict(training_report))
    check()
    continuous = train(training, STEPS, None)
    training_report['uninterrupted'] = continuous
    retain_counts('training', dict(training_report))
    check()
    comparison = compare()
    training_report['comparison'] = comparison
    retain_counts('training', dict(training_report))
    toy = evaluate('toy_plumbing', 'toy', load_adapter,
                   [case for case in roster if case['family'] != 'ordinary'], False)
    retain_counts('toy_plumbing', toy)
    return dict(tokenizer=token_summary, untrained=untrained, training=training_report, toy_plumbing=toy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', required=True)
    parser.add_argument('--max-new-tokens', type=int, default=MAX_NEW_TOKENS)
    parser.add_argument('--probe-max-new-tokens', type=int, default=PROBE_MAX_NEW_TOKENS)
    parser.add_argument('--stop-rule', choices=[STOP_RULE], default=STOP_RULE)
    args = parser.parse_args()
    print(json.dumps(plan(args.max_new_tokens, args.stop_rule, args.probe_max_new_tokens), indent=2))


if __name__ == '__main__':
    main()
