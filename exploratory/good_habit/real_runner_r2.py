"""Receipt-gated r2 runner using frozen v2 training, preflight and evaluation."""

import json
from pathlib import Path

from . import data, data_v2, layout_v2 as layout, real_run_r2 as candidate, real_run_v2 as plan
from .real_runner import (
    DeadlineExceeded, DiskSpaceExceeded, MODEL_SOURCE, WHEEL_DATASET, approval_words,
    artifact_hashes, check_checkpoint_space, deadline, read_sealed, verify_sources, write_json,
)
from .real_runner_v2 import LAYOUT_CASES, PUBLIC_FILES, SEALED_MANIFEST as V2_MANIFEST
from .real_runner_v2 import local_backend, resolve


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


def run_staged(binding, receipt, repo, job, sealed_path, output, *, backend=None):
    report = dict(status='running', round=candidate.TEST)
    public = None
    last_phase = 'output'

    def set_phase(phase):
        nonlocal last_phase
        last_phase = phase

    def save_report():
        return write_json(public / 'report.json', report)

    def publish(phase, counts):
        report[phase] = counts
        save_report()

    def retain(sink, event):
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
        with deadline(plan.TIME_LIMITS[kind], hard=backend is None) as check:
            set_phase('layout_source')
            layout_cases = layout.read(repo / LAYOUT_CASES)
            planned = binding['settings']
            if len(layout_cases) != planned['layout_episodes']:
                raise ValueError('layout-check-v2 has an unexpected case count')
            set_phase('sealed_check')
            sealed = read_sealed(resolve(sealed_path), manifest)
            (output / 'sealed').mkdir()
            adapter = None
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
