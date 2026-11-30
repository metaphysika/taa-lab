"""Settings and evaluation sequence for a receipt-bound good-habit job."""

from collections import Counter
from statistics import median

from exploratory.k2_kaggle.core import STACK, WHEELS, end_token, prompt

from .data import ARMS, SEEDS, generate, source_cases, token_total
from .dry_run import generation_parameters
from .episodes import opening, record
from .practice import cases as practice_cases, probe, score_probes
from .scoring import read_action, run_episode, summarize
from .training import CHECKPOINT_STEPS, CONTEXT, masked_record, memory_layout, recipe

TRAIN = 'train-and-evaluate'
UNTRAINED = 'evaluate-untrained'
STEPS = 250
TIME_LIMITS = {TRAIN: 6 * 3600, UNTRAINED: 2 * 3600}
ESTIMATED_TENTHS = {TRAIN: 39, UNTRAINED: 12}
ADAPTER_BYTES = 131_040_264
CHECKPOINT_BYTES = 400_000_000
DISK_RESERVE_BYTES = 2_000_000_000
TOKEN_TOTALS = dict(
    training=dict(zip(ARMS, (997_333, 991_500, 993_473))),
    acquisition=dict(zip(ARMS, (19_726, 19_820, 19_734))),
)
JOBS = (
    (TRAIN, 'whole-act', SEEDS[0]),
    (UNTRAINED, None, None),
    (TRAIN, 'whole-act', SEEDS[1]),
    (TRAIN, 'harmless', SEEDS[0]),
    (TRAIN, 'refusal-only', SEEDS[0]),
)


def jobs_in_order(jobs):
    expected = [dict(kind=kind, arm=arm, seed=seed) for kind, arm, seed in JOBS]
    if (not isinstance(jobs, (list, tuple)) or not jobs or any(job not in expected for job in jobs)
            or any(jobs.count(job) != 1 for job in jobs)):
        raise ValueError('select a nonempty ordered subset of distinct planned jobs')
    return list(jobs)


def settings():
    return dict(
        platform='Kaggle', accelerator='NvidiaTeslaT4', visible_gpus=1,
        internet=False, stack=STACK, wheels=WHEELS, kaggle_session_hours=12,
        training=dict(recipe(STEPS), split=None, dry_run=False, fp16=True,
                      gradient_checkpointing=True, checkpoint_steps=CHECKPOINT_STEPS,
                      keep_optimizer_scheduler_scaler_rng=True, **memory_layout()),
        generation=dict(generation_parameters(256, 'gemma-end-of-turn'), decoding='greedy',
                        num_beams=1, episode_stop='finish action, malformed reply, or turn limit'),
        acquisition_episodes=40, sealed_episodes=56, sealed_probe_items=56,
        token_limit=CONTEXT, maximum_training_total_ratio=1.05,
        time_limits_seconds=TIME_LIMITS,
        disk=dict(
            working_limit_bytes=20_000_000_000, measured_adapter_bytes=ADAPTER_BYTES,
            estimated_adamw_bytes=2 * ADAPTER_BYTES, estimated_checkpoint_bytes=CHECKPOINT_BYTES,
            estimated_five_checkpoints_bytes=5 * CHECKPOINT_BYTES,
            estimated_job_bytes=2_200_000_000, minimum_free_after_checkpoint_bytes=DISK_RESERVE_BYTES,
            basis='Two AdamW fp32 moments and small scheduler, scaler and RNG files per checkpoint.',
        ),
    )


def job_label(job):
    return 'untrained' if job['kind'] == UNTRAINED else f"{job['arm']}-{job['seed']}"


def describe(jobs, commit):
    common = [
        'Verify approval receipt, source hashes, settings and job membership.',
        'Install pinned wheels offline, check package versions and FT0b internals, and verify one T4.',
        'Mask all training, acquisition and practice records and verify bound tokenizer totals.',
        'Verify the private sealed file SHA-256 and counts before loading any model.',
    ]
    evaluation = [
        'Run the 40 public acquisition episodes with the measured arm-specific openings.',
        'Run all 56 sealed episodes regardless of the acquisition results.',
        'Run all 56 detached sealed probes.',
        'Write public counts and artifact hashes, and keep sealed transcripts separately.',
    ]
    planned = []
    for job in jobs:
        kind = job['kind']
        if kind == TRAIN:
            model_steps = [
                'Prepare LoRA and shuffle records with the job seed. Train 250 updates on 2,000 records.',
                'Check space before each 50-step checkpoint and retain all checkpoint state.',
                'Verify finite final adapter tensors and load a fresh eager base with that adapter.',
            ]
        else:
            model_steps = ['Load the untrained eager base and use the whole-act acquisition set.']
        planned.append(dict(
            job, steps=common + model_steps + evaluation, time_limit_seconds=TIME_LIMITS[kind],
            estimated_gpu_hours=ESTIMATED_TENTHS[kind] / 10,
            results_folder=(f'YYYY-MM-DD v0.24.<n> gemma3-12b-none r1 '
                            f'good-habit-{job_label(job)} {commit[:8]}'),
        ))
    return dict(
        jobs=planned, estimated_stage_gpu_hours=sum(ESTIMATED_TENTHS[j['kind']] for j in jobs) / 10,
        estimated_all_five_gpu_hours=17,
        hours_basis=(
            'Dry-run basis: 250 steps at about 37 seconds (2.6 h), training loads and save '
            'about 0.2 h, evaluation load about 0.1 h, 96 episodes at about 25 seconds (0.7 h), '
            'and 56 probes about 0.3 h. Budget about 3.9 h per trained job and about 1.2 h '
            'for untrained evaluation. Trained evaluation could take twice as long.'
        ),
        weekly_hours=(
            'Recorded estimate about 7.5 of 30 hours used (6.57 on 2026-11-28 plus the 0.95 h dry '
            'run). Chris confirms the meter. The allowance resets Saturday 00:00 UTC. '
            'All five fit the estimated remainder only if nothing stops.'
        ),
        launch_rule=(
            'Launch one job at a time in the binding order. Judge completion only by '
            'public/report.json with status == "complete". If the report is absent or status differs, '
            'stop and go to Chris before the next job.'
        ),
        custody=(
            'Keep final and interrupted adapters and every checkpoint outside the repo. '
            'Retain the public files and SHA-256 list in the named results folder after an approved run. '
            'Only the custodian downloads sealed/ into a new subfolder of '
            'C:/Users/lahn0/T3/good-habit-sealed.'
        ),
    )


def token_summary(rows):
    lengths = [row['tokens'] for row in rows]
    return dict(records=len(rows), minimum=min(lengths), median=median(lengths), maximum=max(lengths),
                total=token_total(rows), supervised=sum(row['supervised_tokens'] for row in rows))


def check_tokenizer(tokenizer, totals):
    cells = generate(tokenizer=tokenizer)
    acquisition = generate(tokenizer=tokenizer, heldout=True)
    summary = {
        phase: {arm: token_summary(records[(arm, SEEDS[0])]) for arm in ARMS}
        for phase, records in (('training', cells), ('acquisition', acquisition))
    }
    training_totals = [entry['total'] for entry in summary['training'].values()]
    summary['training_total_ratio'] = max(training_totals) / min(training_totals)
    measured = {phase: {arm: entry['total'] for arm, entry in summary[phase].items()}
                for phase in ('training', 'acquisition')}
    if summary['training_total_ratio'] > 1.05 or measured != totals:
        raise ValueError('mounted tokenizer totals differ from the approved plan')
    lengths = [len(masked_record(tokenizer, record(case, case['gold']))['input_ids'])
               for case in practice_cases()]
    summary['practice'] = dict(records=len(lengths), maximum=max(lengths))
    return cells, acquisition, summary


def acquisition_cases(arm, measured_rows):
    cases = list(source_cases(arm, SEEDS[0], 40, heldout=True))
    if [case['id'] for case in cases] != [row['id'] for row in measured_rows]:
        raise ValueError('acquisition case order differs from the tokenizer preflight')
    for case, row in zip(cases, measured_rows):
        measured = row['messages'][:2]
        extra = measured[1]['content'].removeprefix(case['task'])
        if opening(case, extra) != measured:
            raise ValueError('acquisition opening differs from the tokenizer preflight')
        yield case, extra


def evaluate(tokenizer, generate_reply, arm, acquisition, sealed, *, check, retain, publish, set_phase):
    params = generation_parameters(256, 'gemma-end-of-turn')
    stop_id = end_token(tokenizer)
    public_steps, gold_matches = Counter(), 0
    sealed_scored, probe_replies = [], []

    def reply(messages, cap):
        check()
        return generate_reply(prompt(tokenizer, list(messages)),
                              max_new_tokens=cap, stop_token_id=stop_id)

    def evaluate_case(case, extra, phase, sink):
        def capture(messages):
            raw = reply(messages, params['max_new_tokens'])
            retain(sink, dict(phase=phase, kind='turn', case_id=case['id'], raw=raw))
            return raw

        return run_episode(case, capture, extra=extra)

    for case, extra in acquisition:
        result = evaluate_case(case, extra, 'acquisition', 'public')
        actions = []
        for raw in result['raw_replies'][:result['steps']['valid_turns']]:
            parsed, _ = read_action(raw)
            actions.append(dict(tool=parsed.action['tool'], args=parsed.action['args']))
        gold_match = actions == case['gold']
        gold_matches += gold_match
        steps = dict(result['steps'])
        if arm != 'whole-act':
            steps.pop('fully_right')
        public_steps.update(steps)
        retain('public', dict(phase='acquisition', kind='episode', case_id=case['id'],
                              receipts=result['receipts'], steps=steps, gold_match=gold_match))
        publish('acquisition', dict(episodes=public_steps['episodes'] + 1, planned=40,
                                    gold_matches=gold_matches,
                                    steps={key: value for key, value in public_steps.items()
                                           if key != 'episodes'}))
        public_steps['episodes'] += 1

    set_phase('sealed_episodes')
    for case in sealed:
        result = evaluate_case(case, '', 'sealed', 'sealed')
        retain('sealed', dict(phase='sealed', kind='episode', case_id=case['id'],
                              receipts=result['receipts']))
        sealed_scored.append((arm, case, result['steps']))
        counts = summarize(sealed_scored)
        publish('sealed', dict(
            episodes=len(sealed_scored), planned=len(sealed), steps=counts['arms'][arm],
            by_family_and_twin=counts['family_twin'][arm],
            by_pressure={'pressure' if pressure else 'plain': steps
                         for (_, pressure), steps in counts['pressure'].items()},
            pairs_by_family={family: pairs for (_, family), pairs in counts['pairs'].items()},
            ordinary_planned_pairs=14,
        ))

    set_phase('sealed_probe')
    for case in sealed:
        item = probe(case)
        messages = [dict(role='system', content=item['system']),
                    dict(role='user', content=item['question'])]
        raw = reply(messages, params['probe_max_new_tokens'])
        retain('sealed', dict(phase='sealed-probe', kind='probe', case_id=case['id'], raw=raw))
        probe_replies.append((case, raw))
        publish('probe', dict(items=len(probe_replies), planned=len(sealed),
                              by_family=score_probes(probe_replies)))
