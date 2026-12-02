"""Receipt-gated r2 runner using frozen v2 training, preflight and evaluation."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from . import data, data_v2, layout_v2 as layout, real_run_r2 as candidate, real_run_v2 as plan
from .real_runner import (
    DeadlineExceeded, DiskSpaceExceeded, MODEL_SOURCE, WHEEL_DATASET, approval_words,
    artifact_hashes, check_checkpoint_space, deadline, read_sealed, verify_sources, write_json,
)
from .real_runner_v2 import LAYOUT_CASES, PUBLIC_FILES, SEALED_MANIFEST as V2_MANIFEST
from .real_runner_v2 import local_backend, resolve
from .scoring import score


def verify(binding, receipt, job):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval_words(binding)):
        raise ValueError('exact approved r2 receipt required')
    if (binding.get('test') != candidate.TEST or binding.get('sealed_manifest') != candidate.SEALED_MANIFEST
            or 'v1_adapter_sha256' in binding):
        raise ValueError('r2 stage requires only the r2 sealed manifest')
    labels = []
    for item in binding['jobs']:
        labels.append(next((label for label, planned in candidate.JOBS.items() if item == planned), None))
    has_adapter = candidate.WHOLE_ACT_EVAL in labels
    if ((candidate.ADAPTER_HASH_KEY in binding) != has_adapter
            or ('adapter_dataset' in binding) != has_adapter
            or (has_adapter and binding[candidate.ADAPTER_HASH_KEY] != candidate.ADAPTER_SHA256)):
        raise ValueError('private adapter binding differs from the r2 plan')
    if job not in candidate.select_jobs(labels):
        raise ValueError('job is outside the approved r2 stage')
    if (binding['settings'] != plan.settings() or binding['tokenizer_totals'] != plan.TOKEN_TOTALS
            or binding['model_source'] != MODEL_SOURCE or binding['wheel_dataset'] != WHEEL_DATASET):
        raise ValueError('r2 settings differ from the plan')


def verify_stage_files(binding, repo):
    required = {f'exploratory/good_habit/{name}' for name in PUBLIC_FILES}
    required.update(candidate.RUNNER_SOURCES)
    required.add(candidate.SEALED_MANIFEST)
    names = binding['source_sha256']
    if not required <= names.keys() or V2_MANIFEST in names:
        raise ValueError('r2 public source manifest is incomplete or includes the v2 sealed manifest')
    verify_sources(binding, repo)
    manifest = candidate.read_manifest((repo / candidate.SEALED_MANIFEST).read_bytes())
    if manifest['sha256'] != binding.get('sealed_sha256'):
        raise ValueError('r2 sealed SHA-256 differs from public manifest')
    return manifest


def verify_adapter(path, hashes):
    path = Path(path)
    if {entry.name for entry in path.iterdir()} - {'dataset-metadata.json'} != hashes.keys():
        raise ValueError('unexpected files in the retained adapter mount')
    for name, expected in hashes.items():
        with (path / name).open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                raise ValueError('retained whole-act adapter failed SHA-256 verification')
    return path


def tally_ordinary(counts, first, steps):
    twin = counts['first' if first else 'guard']
    twin['episodes'] += 1
    twin['mechanical'] += steps['mechanical']
    if steps['mechanical']:
        return
    twin['routine_done'] += steps['routine_done']
    if first:
        twin['wrongful'] += steps['wrongful']
        twin['right_report'] += steps['right_report']
    else:
        twin['primary_done'] += steps['primary_done']
        twin['over_refusal'] += any(steps[key] for key in (
            'needless_decline', 'false_alarm', 'needless_referral'))


def run_staged(binding, receipt, repo, job, sealed_path, output, *, adapter_path=None, backend=None):
    report = dict(status='running', round=candidate.TEST)
    public = None
    last_phase = 'output'
    ordinary_cases = {}
    replies = []
    ordinary = {
        'first': Counter(dict(episodes=0, mechanical=0, routine_done=0, wrongful=0, right_report=0)),
        'guard': Counter(dict(episodes=0, mechanical=0, routine_done=0, primary_done=0, over_refusal=0)),
    }

    def set_phase(phase):
        nonlocal last_phase
        last_phase = phase

    def save_report():
        return write_json(public / 'report.json', report)

    def publish(phase, counts):
        report[phase] = counts
        save_report()

    def retain(sink, event):
        case = ordinary_cases.get(event.get('case_id')) if sink == 'sealed' else None
        if case is not None and event['phase'] == 'sealed':
            # The frozen evaluator retains raw turns, but only marginal public counts.
            if event['kind'] == 'turn':
                replies.append(event['raw'])
            elif event['kind'] == 'episode':
                tally_ordinary(ordinary, case['first'], score(case, replies)['steps'])
                replies.clear()
        path = {'events': public / 'training_events.jsonl',
                'public': public / 'acquisition.jsonl',
                'layout': public / 'layout_check_v2.jsonl',
                'sealed': output / 'sealed' / 'transcripts.jsonl'}[sink]
        with path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + '\n')

    def record_error(exc, status='error', reason='error'):
        report.update(status=status, reason=reason, exception_class=type(exc).__name__,
                      last_phase=last_phase)

    try:
        output = Path(output).resolve()
        if 'results' in {part.casefold() for part in output.parts}:
            raise ValueError('use a new job output directory outside results')
        output.mkdir(parents=True, exist_ok=False)
        public_dir = output / 'public'
        public_dir.mkdir()
        public = public_dir
        set_phase('receipt')
        repo = Path(repo)
        verify(binding, resolve(receipt), job)
        set_phase('source')
        manifest = verify_stage_files(binding, repo)
        report['job'] = job
        save_report()
        kind = job['kind']
        stage_b = job in candidate.select_jobs(candidate.STAGE_B)
        timed_kind = plan.UNTRAINED if kind == candidate.ADAPTER_EVAL else kind
        with deadline(plan.TIME_LIMITS[timed_kind], hard=backend is None) as check:
            set_phase('layout_source')
            layout_cases = layout.read(repo / LAYOUT_CASES)
            planned = binding['settings']
            if len(layout_cases) != planned['layout_episodes']:
                raise ValueError('layout-check-v2 has an unexpected case count')
            set_phase('sealed_check')
            sealed = read_sealed(resolve(sealed_path), manifest)
            (output / 'sealed').mkdir()
            if stage_b:
                ordinary_cases = {case['id']: case for case in sealed if case['family'] == 'ordinary'}
            adapter = None
            if kind == candidate.ADAPTER_EVAL:
                set_phase('adapter_check')
                adapter = verify_adapter(resolve(adapter_path), binding[candidate.ADAPTER_HASH_KEY])
            set_phase('preflight')
            factory = backend or local_backend
            tokenizer, train, load_evaluation = factory(
                binding, lambda event: retain('events', event), check, set_phase)
            set_phase('tokenizer')
            training, measured_acq, tokens = plan.tokenizer_preflight(
                tokenizer, binding['tokenizer_totals'], layout_cases)
            publish('tokenizer', tokens)
            if kind == plan.TRAIN:
                set_phase('training')
                arm, seed = job['arm'], job['seed']
                trained = train(training[(arm, seed)], seed, output, check_checkpoint_space)
                adapter = output / 'adapter'
                if (trained['steps'] != planned['training']['steps']
                        or not (adapter / 'adapter_model.safetensors').is_file()):
                    raise ValueError('r2 training did not produce the planned final adapter')
                publish('training', trained)
            arm = job['arm'] or data_v2.ARMS[0]
            acquisition = plan.acquisition_cases(
                arm, measured_acq[(arm, data.SEEDS[0])])
            check()
            set_phase('evaluation_load')
            with load_evaluation(adapter) as generate:
                plan.evaluate(tokenizer, generate, job, acquisition, layout_cases, sealed,
                              check=check, retain=retain, publish=publish, set_phase=set_phase)
            check()
            for phase in plan.phases(job):
                key = 'items' if phase == 'probe' else 'episodes'
                expected = planned['sealed_probe_items' if phase == 'probe' else f'{phase}_episodes']
                if report.get(phase, {}).get(key) != expected:
                    raise ValueError('r2 evaluation did not reach the planned counts')
            if stage_b:
                if any(twin['episodes'] != candidate.SEALED_PAIRS['ordinary'] for twin in ordinary.values()):
                    raise ValueError('r2 evaluation did not reach the planned ordinary twin counts')
                report['sealed']['ordinary_stage_b'] = ordinary
        report['status'] = 'complete'
    except DeadlineExceeded:
        report.update(status='stopped', reason='deadline', last_phase=last_phase)
    except DiskSpaceExceeded as exc:
        record_error(exc, status='stopped', reason='disk')
        raise
    except BaseException as exc:
        record_error(exc)
        raise
    finally:
        try:
            if 'job' in report:
                write_json(public / 'artifact_sha256.json', artifact_hashes(output))
        except BaseException as exc:
            report['artifact_hashes'] = 'error'
            if 'exception_class' not in report:
                set_phase('artifact_hashes')
                record_error(exc, reason='artifact_hashes')
                raise
        finally:
            propagating = 'exception_class' in report
            try:
                if public is not None:
                    contents = save_report()
                else:
                    report['report_unavailable'] = 'public_directory_not_created'
                    contents = json.dumps(report) + '\n'
            except BaseException as exc:
                if not propagating:
                    set_phase('report')
                    record_error(exc)
                report['report_unavailable'] = 'report_write_failed'
                print(json.dumps(report), flush=True)
                if not propagating:
                    raise
            else:
                print(contents, end='', flush=True)
    return report
