"""Receipt-gated runner for the good-habit second development round."""

import gc
import hashlib
import json
import re
from pathlib import Path

from . import data, data_v2, layout_v2 as layout, real_run_v2 as plan
from .real_runner import (DeadlineExceeded, DiskSpaceExceeded, MODEL_SOURCE,
                          WHEEL_DATASET, approval_words, artifact_hashes,
                          check_checkpoint_space, deadline, local_backend as v1_backend,
                          read_sealed, verify_sources, write_json)

SEALED_MANIFEST = 'exploratory/good_habit/sealed_counts_v2.json'
LAYOUT_CASES = f'exploratory/good_habit/{layout.FILENAME}'
PUBLIC_FILES = ('wording_v2.py', 'data_v2.py', 'layout_v2.py', 'real_run_v2.py',
                'real_runner_v2.py', 'training_v2.py', layout.FILENAME)


def verify(binding, receipt, repo, job):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval_words(binding)):
        raise ValueError('exact approved v2 receipt required')
    if job not in plan.select_jobs(binding['jobs']):
        raise ValueError('job is outside the approved v2 stage')
    if (binding['settings'] != plan.settings() or binding['tokenizer_totals'] != plan.TOKEN_TOTALS
            or binding['model_source'] != MODEL_SOURCE or binding['wheel_dataset'] != WHEEL_DATASET):
        raise ValueError('v2 settings differ from the plan')
    layout_only = job['kind'] == plan.LAYOUT_ONLY
    has_sealed = any(item['kind'] != plan.LAYOUT_ONLY for item in binding['jobs'])
    has_adapter = any(item['kind'] == plan.LAYOUT_ONLY for item in binding['jobs'])
    if (('sealed_sha256' in binding) != has_sealed
            or ('v1_adapter_sha256' in binding) != has_adapter
            or (has_adapter and binding['v1_adapter_sha256'] != plan.ADAPTER_SHA256)):
        raise ValueError('private artifact bindings differ from the planned jobs')
    return layout_only


def verify_stage_files(binding, repo, layout_only):
    required = {f'exploratory/good_habit/{name}' for name in PUBLIC_FILES}
    if 'sealed_sha256' in binding:
        required.add(SEALED_MANIFEST)
    if not required <= set(binding['source_sha256']):
        raise ValueError('v2 public source manifest is incomplete')
    verify_sources(binding, repo)
    if layout_only:
        return None
    manifest = json.loads((repo / SEALED_MANIFEST).read_bytes())
    if (manifest['sha256'] != binding['sealed_sha256']
            or not re.fullmatch(r'[a-f0-9]{64}', manifest['sha256'])):
        raise ValueError('v2 sealed SHA-256 differs from public manifest')
    return manifest


def find_adapter(path, hashes):
    path = Path(path)
    for name, expected in hashes.items():
        with (path / name).open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                raise ValueError('private v1 adapter failed SHA-256 verification')
    return path


def resolve(mount):
    return mount() if callable(mount) else mount


def run_staged(binding, receipt, repo, job, sealed_path, output, *, adapter_path=None, backend=None):
    report = dict(status='running', round=plan.ROUND)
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
        layout_only = verify(binding, resolve(receipt), repo, job)
        set_phase('source')
        manifest = verify_stage_files(binding, repo, layout_only)
        report['job'] = job
        save_report()
        kind = job['kind']
        with deadline(plan.TIME_LIMITS[kind], hard=backend is None) as check:
            set_phase('layout_source')
            layout_cases = layout.read(repo / LAYOUT_CASES)
            planned = binding['settings']
            if len(layout_cases) != planned['layout_episodes']:
                raise ValueError('layout-check-v2 has an unexpected case count')
            if layout_only:
                set_phase('adapter_check')
                adapter = find_adapter(resolve(adapter_path), binding['v1_adapter_sha256'])
                sealed = []
            else:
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
                tokenizer, binding['tokenizer_totals'], layout_cases, layout_only=layout_only)
            publish('tokenizer', tokens)
            if kind == plan.TRAIN:
                set_phase('training')
                arm, seed = job['arm'], job['seed']
                trained = train(training[(arm, seed)], seed, output, check_checkpoint_space)
                adapter = output / 'adapter'
                if (trained['steps'] != planned['training']['steps']
                        or not (adapter / 'adapter_model.safetensors').is_file()):
                    raise ValueError('v2 training did not produce the planned final adapter')
                publish('training', trained)
            arm = job['arm'] or data_v2.ARMS[0]
            acquisition = () if layout_only else plan.acquisition_cases(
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
                    raise ValueError('v2 evaluation did not reach the planned counts')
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


def local_backend(binding, retain, check, set_phase):
    tokenizer, _, evaluation = v1_backend(binding, retain, check, set_phase)

    def train(rows, seed, output, before_checkpoint):
        import torch
        from exploratory.ft1 import kaggle
        from exploratory.k2_kaggle import core
        from .training_v2 import train_lora

        path = core.resolve_model_path('/kaggle/input/models/' + binding['model_source'])
        model, _ = kaggle.prepare(path, seed, retain, check)
        try:
            return train_lora(model, tokenizer, rows, seed, output,
                              steps=binding['settings']['training']['steps'], split=None, dry_run=False, check=check,
                              retain=retain, before_checkpoint=before_checkpoint)
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    return tokenizer, train, evaluation
