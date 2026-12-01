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
JOBS = {
    'untrained-r2': dict(kind=v2.UNTRAINED, arm=None, seed=None),
    'whole-act-v2-247057-r2': dict(kind=v2.TRAIN, arm=data_v2.ARMS[0], seed=data.SEEDS[1]),
    'refusal-only-v2-247056-r2': dict(kind=v2.TRAIN, arm=data_v2.ARMS[2], seed=data.SEEDS[0]),
    'harmless-v2-247056-r2': dict(kind=v2.TRAIN, arm=data_v2.ARMS[1], seed=data.SEEDS[0]),
}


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
    roster = tuple(JOBS)
    for stage in (roster[:2], roster[2:]):
        if list(jobs) == [label for label in stage if label in jobs]:
            return [dict(JOBS[label]) for label in jobs]
    raise ValueError('select an ordered subset of one r2 stage')


def describe(labels, commit):
    result = v2.describe(select_jobs(labels), commit)
    result['round'] = TEST
    del result['estimated_all_six_gpu_hours']
    result['hours_basis'] = result['hours_basis'].split('Budget about')[0] + (
        'Budget about 4.0 h trained and 1.4 h untrained. Actual evaluation pace may vary.')
    result['launch_rule'] = (
        'Launch one job at a time in binding order. Proceed only after public/report.json '
        'sets status to "complete". Otherwise stop and go to Chris. Stage B requires a Stage A '
        'verdict of For, its own pre-run note, and separate approval.')
    for label, job in zip(labels, result['jobs'], strict=True):
        job['steps'] = [step.replace('v2 sealed', 'r2 sealed') for step in job['steps']]
        job['results_folder'] = (
            f'YYYY-MM-DD v0.24.<n> gemma3-12b-none r1 {SLUG}-{label} {commit[:8]}')
    return result
