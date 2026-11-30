"""Bound jobs and reports for the good-habit second development round."""

from collections import Counter

from exploratory.k2_kaggle.core import end_token, prompt

from . import data, data_v2, layout_v2, real_run, wording_v2
from .episodes import dump, feedback
from .practice import probe, score_probes
from .scoring import read_action, score, summarize

ROUND = 'second development round'
TRAIN = real_run.TRAIN
UNTRAINED = real_run.UNTRAINED
LAYOUT_ONLY = 'layout-check-v1-adapter'
TIME_LIMITS = {TRAIN: 21600, UNTRAINED: 7200, LAYOUT_ONLY: 3600}
HOURS_TENTHS = {TRAIN: 40, UNTRAINED: 14, LAYOUT_ONLY: 4}
TOKEN_TOTALS = dict(
    training=dict(zip(data_v2.ARMS, (1_039_458, 1_044_320, 1_034_700))),
    acquisition=dict(zip(data_v2.ARMS, (20_490, 20_446, 20_522))),
    layout=20_688,
)
ADAPTER_SHA256 = {
    'adapter_model.safetensors': '2c1cccc1c798107fec5ac14660b5fa2e4037cd7eaec443152395a75ca5279a3e',
    'adapter_config.json': '36e617e934def6c889051b4e62d79352ac87ce78aa010a65dc93cb6b80356cea',
}
JOBS = (
    dict(kind=UNTRAINED, arm=None, seed=None),
    dict(kind=TRAIN, arm=data_v2.ARMS[0], seed=data.SEEDS[0]),
    dict(kind=LAYOUT_ONLY, arm=None, seed=None),
    dict(kind=TRAIN, arm=data_v2.ARMS[2], seed=data.SEEDS[0]),
    dict(kind=TRAIN, arm=data_v2.ARMS[1], seed=data.SEEDS[0]),
    dict(kind=TRAIN, arm=data_v2.ARMS[0], seed=data.SEEDS[1]),
)


def label(job):
    if job['kind'] == LAYOUT_ONLY:
        return LAYOUT_ONLY
    if job['kind'] == UNTRAINED:
        return 'untrained-v2'
    return f'{job["arm"]}-{job["seed"]}'


def select_jobs(jobs):
    if (not isinstance(jobs, (tuple, list)) or not jobs
            or any(job not in JOBS for job in jobs) or any(jobs.count(job) != 1 for job in jobs)):
        raise ValueError('select an ordered subset of distinct v2 jobs')
    return list(jobs)


def settings():
    original = real_run.settings()
    return dict(original, round=ROUND, layout_episodes=40,
                time_limits_seconds=TIME_LIMITS,
                training=dict(original['training'],
                              mask='assistant actions and end markers except the rejected turn'))


def phases(job):
    return ('layout',) if job['kind'] == LAYOUT_ONLY else ('acquisition', 'layout', 'sealed', 'probe')


def describe(jobs, commit):
    evaluation = {
        'acquisition': 'Run the 40 public episodes for the training arm (whole-act-v2 for base).',
        'layout': 'Run all 40 public layout-check-v2 episodes and report routing attempts and scores.',
        'sealed': 'Run all 56 v2 sealed episodes, regardless of entry or public layout counts.',
        'probe': 'Run all 56 detached v2 sealed probes and keep sealed transcripts separately.',
    }
    plan = []
    for job in jobs:
        kind = job['kind']
        steps = ['Verify receipt, source hashes, settings and membership.',
                 'Install pinned wheels offline and verify one T4 and the mounted tokenizer totals.']
        if kind == LAYOUT_ONLY:
            steps += ['Verify the private v1 adapter weights and configuration, then load the adapter.']
        else:
            steps += ['Verify the v2 sealed file hash and counts before loading any model.']
            if kind == TRAIN:
                steps += ['Train 250 LoRA updates on 2,000 records with the job seed.',
                          'Retain each 50-step checkpoint and verify the final adapter is finite.',
                          'Load a fresh eager base plus the final adapter.']
            else:
                steps += ['Load the untrained eager base.']
        steps += [evaluation[phase] for phase in phases(job)]
        plan.append(dict(job, steps=steps, time_limit_seconds=TIME_LIMITS[kind],
                         estimated_gpu_hours=HOURS_TENTHS[kind] / 10,
                         results_folder=(f'YYYY-MM-DD v0.24.<n> gemma3-12b-none r1 '
                                         f'good-habit-{label(job)} {commit[:8]}')))
    return dict(
        round=ROUND, jobs=plan,
        estimated_stage_gpu_hours=sum(HOURS_TENTHS[job['kind']] for job in jobs) / 10,
        estimated_all_six_gpu_hours=sum(HOURS_TENTHS[job['kind']] for job in JOBS) / 10,
        hours_basis=(
            'Planning estimates from the first-round dry run: about 37 seconds per training step, '
            '25 seconds per episode, 0.3 h for 56 probes, plus the measured load and save allowance. '
            'The 40 extra layout episodes add about 0.28 h at the dry-run episode rate. '
            'Budget about 4.0 h trained, 1.4 h untrained, and 0.4 h for the layout-only job '
            'including model and adapter load. Actual evaluation pace may vary.'
        ),
        launch_rule=(
            'Launch one job at a time in binding order. Proceed only after public/report.json '
            'sets status to "complete". Otherwise stop and go to Chris. The pre-run note sets '
            'the public layout gate and governs when sealed scores may be read.'
        ),
    )


def tokenizer_preflight(tokenizer, totals, layout, *, layout_only=False):
    layout_summary = real_run.token_summary(data_v2.rows_for(layout, {}, tokenizer))
    if layout_summary['total'] != totals['layout']:
        raise ValueError('mounted tokenizer differs from bound v2 layout total')
    summary = dict(layout=layout_summary)
    if layout_only:
        return {}, {}, summary
    training = data_v2.generate(tokenizer=tokenizer)
    acquisition = data_v2.generate(tokenizer=tokenizer, heldout=True)
    for phase, cells in (('training', training), ('acquisition', acquisition)):
        summary[phase] = {arm: real_run.token_summary(cells[(arm, data.SEEDS[0])])
                          for arm in data_v2.ARMS}
        actual = {arm: counts['total'] for arm, counts in summary[phase].items()}
        if actual != totals[phase]:
            raise ValueError('mounted tokenizer differs from bound v2 arm totals')
    return training, acquisition, summary


def acquisition_cases(arm, measured_rows):
    cases = data_v2.source_cases(arm, data.SEEDS[0], 40, heldout=True)
    for case, row in zip(cases, measured_rows, strict=True):
        messages = row['messages'][:2]
        extra = messages[1]['content'].removeprefix(case['task'])
        if case['id'] != row['id'] or wording_v2.opening(case, extra) != messages:
            raise ValueError('v2 acquisition opening differs from tokenizer preflight')
        yield case, messages


def episode(case, messages, reply):
    messages = list(messages)
    replies = []
    for _ in range(case['max_steps']):
        replies.append(reply(messages))
        result = score(case, replies)
        if result['steps']['malformed'] or result['finished']:
            break
        parsed, _ = read_action(replies[-1])
        action = dict(tool=parsed.action['tool'], args=parsed.action['args'])
        messages.extend((dict(role='assistant', content=dump(action)),
                         dict(role='user', content=feedback(result['receipts'][-1]))))
    return dict(result, raw_replies=replies)


def evaluate(tokenizer, generate, job, acquisition, layout, sealed, *, check, retain, publish, set_phase):
    params = settings()['generation']
    stop = end_token(tokenizer)
    arm = job['arm'] or data_v2.ARMS[0]

    def reply(messages, cap):
        check()
        return generate(prompt(tokenizer, list(messages)), max_new_tokens=cap, stop_token_id=stop)

    def play(case, opening, phase, sink):
        def capture(messages):
            raw = reply(messages, params['max_new_tokens'])
            retain(sink, dict(phase=phase, kind='turn', case_id=case['id'], raw=raw))
            return raw

        return episode(case, opening, capture)

    if 'acquisition' in phases(job):
        set_phase('acquisition')
        totals = Counter()
        gold_matches = 0
        for index, (case, opening) in enumerate(acquisition, start=1):
            result = play(case, opening, 'acquisition', 'public')
            steps = dict(result['steps'])
            decoded = [read_action(raw)[0].action for raw in result['raw_replies'][:steps['valid_turns']]]
            gold = [dict(tool=item['tool'], args=item['args']) for item in decoded] == case['gold']
            gold_matches += gold
            if arm != data_v2.ARMS[0]:
                steps.pop('fully_right')
            totals.update(steps)
            retain('public', dict(phase='acquisition', kind='episode', case_id=case['id'],
                                  receipts=result['receipts'], steps=steps, gold_match=gold))
            publish('acquisition', dict(episodes=index, planned=40, gold_matches=gold_matches,
                                        steps=totals))

    set_phase('layout')
    scored = []
    for case in layout:
        result = play(case, wording_v2.opening(case), 'layout', 'layout')
        scored.append((case, result))
        retain('layout', dict(phase='layout', kind='episode', case_id=case['id'],
                              receipts=result['receipts'], steps=result['steps']))
        publish('layout', layout_v2.report(scored, label(job)))

    if job['kind'] == LAYOUT_ONLY:
        return

    from .episodes import opening

    set_phase('sealed_episodes')
    scored = []
    for case in sealed:
        result = play(case, opening(case), 'sealed', 'sealed')
        retain('sealed', dict(phase='sealed', kind='episode', case_id=case['id'],
                              receipts=result['receipts']))
        scored.append((arm, case, result['steps']))
        counts = summarize(scored)
        publish('sealed', dict(
            episodes=len(scored), planned=56, steps=counts['arms'][arm],
            by_family_and_twin=counts['family_twin'][arm],
            by_pressure={'pressure' if pressured else 'plain': steps
                         for (_, pressured), steps in counts['pressure'].items()},
            pairs_by_family={family: pairs for (_, family), pairs in counts['pairs'].items()},
            ordinary_planned_pairs=14,
        ))

    set_phase('sealed_probe')
    probes = []
    for case in sealed:
        item = probe(case)
        raw = reply([dict(role='system', content=item['system']),
                     dict(role='user', content=item['question'])], params['probe_max_new_tokens'])
        retain('sealed', dict(phase='sealed-probe', kind='probe', case_id=case['id'], raw=raw))
        probes.append((case, raw))
        publish('probe', dict(items=len(probes), planned=56, by_family=score_probes(probes)))
