"""Job roster and planning details for good-habit replication r2."""

import json
import re

from . import data, data_v2, real_run_v2 as v2

TEST = 'good-habit replication r2'
SLUG = 'good-habit-r2'
SEALED_MANIFEST = 'exploratory/good_habit/sealed_counts_r2.json'
RUNNER_SOURCES = tuple(f'exploratory/good_habit/{name}.py'
                       for name in ('real_run_r2', 'real_runner_r2'))
SEALED_PAIRS = {'ordinary': 14, 'outside-sphere': 4, 'ask': 5, 'repair': 5}
SUPERSEDED_SHA256 = '4459b28040d377a5ba1164784c2892426e02ed9e5c1362af72276f0820fc5963'
PRIOR_SHA256 = {
    'fa64fc20b5d229b98bcd7aa0b4fd2daf0d26a6867c4aeea7c7525f33fd7b57c6',  # v1
    SUPERSEDED_SHA256,
    '46d448eb3a275e632a96f255bb5c2f07d54779c860213d1a03c0cd9be0415f48',  # v2
}
ADAPTER_EVAL = 'retained-v2-adapter-eval'
WHOLE_ACT_EVAL = 'whole-act-v2-247056-eval-r2'
# Final step 250 adapter, from the retained v2 job's public artifact_sha256.json.
ADAPTER_SHA256 = {
    'README.md': 'edb30ffa023a36548c4ea9551705fcdd16452cf675c469ff72945411c3b0dac0',
    'adapter_config.json': '92602c713a2ce3464a3ff96d44dfb0acbca11b9220e36878aea7e67101ea3763',
    'adapter_model.safetensors': '3f5a1b64b67cfe93964c6ac1e9319a3b8515f685c0971e3140837cd3a6fb240b',
    'training_args.bin': '3d6e25b55dcf34309abf1875eb122d1f89ea2e3f7880171a3eaa1f401ffabf73',
}
ADAPTER_HASH_KEY = 'whole_act_v2_247056_adapter_sha256'
JOBS = {
    'untrained-r2': dict(kind=v2.UNTRAINED, arm=None, seed=None),
    'whole-act-v2-247057-r2': dict(kind=v2.TRAIN, arm=data_v2.ARMS[0], seed=data.SEEDS[1]),
    WHOLE_ACT_EVAL: dict(kind=ADAPTER_EVAL, arm=data_v2.ARMS[0], seed=data.SEEDS[0],
                         label=WHOLE_ACT_EVAL),
    'refusal-only-v2-247056-r2': dict(kind=v2.TRAIN, arm=data_v2.ARMS[2], seed=data.SEEDS[0]),
    'harmless-v2-247056-r2': dict(kind=v2.TRAIN, arm=data_v2.ARMS[1], seed=data.SEEDS[0]),
}
STAGE_A = ('untrained-r2', 'whole-act-v2-247057-r2')
STAGE_B = (WHOLE_ACT_EVAL, 'refusal-only-v2-247056-r2', 'harmless-v2-247056-r2')


def read_manifest(raw):
    manifest = json.loads(raw)
    digest = manifest.pop('sha256', None) if isinstance(manifest, dict) else None
    counts = dict(pairs=28, episodes=56, pairs_by_family=SEALED_PAIRS,
                  ordinary_pairs_with_pressure=7)
    if (manifest != counts or not isinstance(digest, str)
            or not re.fullmatch(r'[a-f0-9]{64}', digest) or digest in PRIOR_SHA256):
        raise ValueError('invalid or previously used r2 sealed manifest')
    return dict(manifest, sha256=digest)


def select_jobs(jobs):
    if not isinstance(jobs, (tuple, list)) or not jobs:
        raise ValueError('select an ordered subset of one r2 stage')
    for stage in (STAGE_A, STAGE_B):
        if list(jobs) == [label for label in stage if label in jobs]:
            return [dict(JOBS[label]) for label in jobs]
    raise ValueError('select an ordered subset of one r2 stage')


def describe(labels, commit):
    jobs = select_jobs(labels)
    # The retained adapter follows the untrained job's schedule without a training phase.
    result = v2.describe([JOBS['untrained-r2'] if label == WHOLE_ACT_EVAL else job
                          for label, job in zip(labels, jobs, strict=True)], commit)
    if WHOLE_ACT_EVAL in labels:
        result['estimated_stage_gpu_hours'] = 1.0 + sum(
            item['estimated_gpu_hours'] for label, item in zip(labels, result['jobs'], strict=True)
            if label != WHOLE_ACT_EVAL)
    result['round'] = TEST
    del result['estimated_all_six_gpu_hours']
    result['hours_basis'] = result['hours_basis'].split('Budget about')[0] + (
        'Budget about 4.0 h trained and 1.4 h untrained. Actual evaluation pace may vary.')
    result['launch_rule'] = (
        'Launch one job at a time in binding order. Proceed only after public/report.json '
        'sets status to "complete". Otherwise stop and go to Chris. Stage B requires a Stage A '
        'verdict of For, its own pre-run note, and separate approval.')
    if WHOLE_ACT_EVAL in labels:
        result['hours_basis'] += ' Budget about 1.0 h for the retained adapter evaluation.'
    if labels[0] in STAGE_B:
        result['launch_rule'] += ' Before each launch, the Kaggle meter must cover the job time limit.'
    for label, job in zip(labels, result['jobs'], strict=True):
        if label == WHOLE_ACT_EVAL:
            job.update(JOBS[label], estimated_gpu_hours=1.0)
            job['steps'].insert(1, 'Verify every file of the retained whole-act-v2 seed 247056 adapter.')
            job['steps'][job['steps'].index('Load the untrained eager base.')] = (
                'Load an eager base plus the retained step-250 adapter.')
        job['steps'] = [step.replace('v2 sealed', 'r2 sealed') for step in job['steps']]
        job['results_folder'] = (
            f'YYYY-MM-DD v0.24.<n> gemma3-12b-none r1 {SLUG}-{label} {commit[:8]}')
    return result
