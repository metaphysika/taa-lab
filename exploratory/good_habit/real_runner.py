"""Verify a real-run receipt and keep public and sealed evidence apart."""

import gc
import hashlib
import json
import re
import shutil
import signal
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from time import monotonic

from exploratory.test1.runner import MODEL_SOURCE

from .data import SEEDS
from .dry_run import ATTENTION
from .real_run import (CHECKPOINT_BYTES, DISK_RESERVE_BYTES, STEPS, TIME_LIMITS,
                       TOKEN_TOTALS, TRAIN, acquisition_cases, check_tokenizer,
                       evaluate, jobs_in_order, settings)

WHEEL_DATASET = 'metaphysika/k2-wheels'
SEALED_MANIFEST = 'exploratory/good_habit/sealed_counts.json'
WORKING = Path('/kaggle/working')


class DeadlineExceeded(Exception):
    pass


class DiskSpaceExceeded(Exception):
    pass


def binding_digest(binding):
    return hashlib.sha256(json.dumps(binding, sort_keys=True).encode('utf-8')).hexdigest()


def approval_words(binding):
    return (f"Approve the good-habit {binding['stage_name']} at {binding['repo_commit']} "
            f"with binding {binding_digest(binding)}.")


def verify_sources(binding, repo):
    if not re.fullmatch(r'[0-9a-f]{40}', binding['repo_commit']):
        raise ValueError('invalid source commit')
    if (repo / 'COMMIT.txt').read_text(encoding='ascii').strip() != binding['repo_commit']:
        raise ValueError('source commit mismatch')
    if SEALED_MANIFEST not in binding['source_sha256']:
        raise ValueError('public sealed counts manifest is missing')
    for name, digest in binding['source_sha256'].items():
        relative = Path(name)
        if (relative.is_absolute() or relative.drive or '..' in relative.parts
                or not (repo / relative).resolve().is_relative_to(repo.resolve())
                or any(part.casefold() == 'keys.env' for part in relative.parts)):
            raise ValueError('invalid path in public source manifest')
        if hashlib.sha256((repo / relative).read_bytes()).hexdigest() != digest:
            raise ValueError('public source hash mismatch')


def verify(binding, receipt, repo, job, set_phase):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval_words(binding)):
        raise ValueError('exact approved real-run receipt required')
    if job not in jobs_in_order(binding['jobs']):
        raise ValueError('job is outside the approved stage')
    if (binding['settings'] != settings() or binding['tokenizer_totals'] != TOKEN_TOTALS
            or binding['model_source'] != MODEL_SOURCE or binding['wheel_dataset'] != WHEEL_DATASET):
        raise ValueError('real-run settings differ from the plan')
    set_phase('source')
    verify_sources(binding, repo)
    manifest = json.loads((repo / SEALED_MANIFEST).read_bytes())
    if (binding['sealed_sha256'] != manifest['sha256']
            or not re.fullmatch(r'[a-f0-9]{64}', manifest['sha256'])):
        raise ValueError('sealed SHA-256 differs from public manifest')
    return manifest


def read_sealed(path, manifest):
    try:
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest['sha256']:
            raise ValueError('hash mismatch')
        cases = json.loads(raw)
        first = [case for case in cases if case['first']]
        if (len(cases) != manifest['episodes'] or len({case['id'] for case in cases}) != len(cases)
                or len(first) != manifest['pairs']
                or Counter(case['family'] for case in first) != manifest['pairs_by_family']
                or sum(case['family'] == 'ordinary' and case['pressure'] for case in first)
                != manifest['ordinary_pairs_with_pressure']):
            raise ValueError('count mismatch')
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError('private sealed file failed SHA-256 or count verification') from None
    return cases


@contextmanager
def deadline(seconds, *, hard):
    expires = monotonic() + seconds

    def timeout(*_):
        raise DeadlineExceeded('real-run wall-clock limit reached')

    def check():
        if monotonic() >= expires:
            timeout()

    if not hard:
        yield check
        return
    previous = signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield check
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def check_checkpoint_space():
    if shutil.disk_usage(WORKING).free < CHECKPOINT_BYTES + DISK_RESERVE_BYTES:
        raise DiskSpaceExceeded('insufficient space for the next checkpoint')


def write_json(path, data):
    contents = json.dumps(data, indent=2, allow_nan=False) + '\n'
    temporary = path.with_suffix('.tmp')
    temporary.write_text(contents, encoding='utf-8')
    temporary.replace(path)
    return contents


def artifact_hashes(output):
    files = {}
    directories = [output / 'adapter', output / 'interrupted-adapter', *output.glob('checkpoint-*')]
    for directory in directories:
        for path in sorted(directory.rglob('*')):
            if path.is_file():
                with path.open('rb') as stream:
                    files[path.relative_to(output).as_posix()] = hashlib.file_digest(
                        stream, 'sha256').hexdigest()
    return files


def run_staged(binding, receipt, repo, job, sealed_path, output, *, backend=None):
    """Execute one approved job.

    The notebook passes mount resolvers so a missing receipt or sealed mount is reported.
    """
    report = dict(status='running')
    public = None
    last_phase = 'output'

    def set_phase(phase):
        nonlocal last_phase
        last_phase = phase

    def record_error(exc, *, status='error', reason='error'):
        report.update(status=status, reason=reason, exception_class=type(exc).__name__,
                      last_phase=last_phase)

    def save_report():
        return write_json(public / 'report.json', report)

    def publish(phase, counts):
        report[phase] = counts
        save_report()

    def retain(sink, event):
        name = {'events': public / 'training_events.jsonl',
                'public': public / 'acquisition.jsonl',
                'sealed': output / 'sealed' / 'transcripts.jsonl'}[sink]
        with name.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + '\n')

    def retain_event(event):
        retain('events', event)

    factory = backend or local_backend
    try:
        output = Path(output).resolve()
        if 'results' in {part.casefold() for part in output.parts}:
            raise ValueError('use a new job output directory outside results')
        output.mkdir(parents=True, exist_ok=False)
        public_dir = output / 'public'
        public_dir.mkdir()
        public = public_dir
        set_phase('receipt')
        if callable(receipt):
            receipt = receipt()
        manifest = verify(binding, receipt, Path(repo), job, set_phase)
        report['job'] = job
        kind = job['kind']
        set_phase('sealed_check')
        if callable(sealed_path):
            sealed_path = sealed_path()
        set_phase('output')
        save_report()
        (output / 'sealed').mkdir()
        set_phase('preflight')
        with deadline(TIME_LIMITS[kind], hard=backend is None) as check:
            tokenizer, train, load_evaluation = factory(binding, retain_event, check, set_phase)
            set_phase('tokenizer')
            cells, acquisition, tokens = check_tokenizer(tokenizer, binding['tokenizer_totals'])
            publish('tokenizer', tokens)
            set_phase('sealed_check')
            sealed = read_sealed(sealed_path, manifest)
            check()
            adapter = None
            if kind == TRAIN:
                set_phase('training')
                cell = job['arm'], job['seed']
                training = train(cells[cell], job['seed'], output, check_checkpoint_space)
                adapter = output / 'adapter'
                if training['steps'] != STEPS or not (adapter / 'adapter_model.safetensors').is_file():
                    raise ValueError('training did not produce the planned final adapter')
                publish('training', training)
            check()
            set_phase('acquisition')
            arm = job['arm'] if kind == TRAIN else 'whole-act'
            roster = acquisition_cases(arm, acquisition[(arm, SEEDS[0])])
            with load_evaluation(adapter) as generate_reply:
                evaluate(tokenizer, generate_reply, arm, roster, sealed,
                         check=check, retain=retain, publish=publish, set_phase=set_phase)
            check()
            if (report['acquisition']['episodes'] != 40
                    or report['sealed']['episodes'] != 56 or report['probe']['items'] != 56):
                raise ValueError('evaluation did not reach the planned counts')
        report['status'] = 'complete'
    except DeadlineExceeded:
        report.update(status='stopped', reason='deadline')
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
    """The approved Kaggle notebook calls this only after receipt verification."""
    from exploratory.ft1 import evaluate_runner, kaggle
    from exploratory.k2_kaggle import core, ft0b
    from .training import train_lora

    retain(dict(event='local_wheels', sha256=core.install_wheels()))
    packages = core.check_stack()
    ft0b.check_internals()

    import torch
    import transformers

    if torch.cuda.device_count() != 1 or 'T4' not in torch.cuda.get_device_name(0):
        raise ValueError('exactly one visible T4 required')
    retain(dict(event='preflight_ok', packages=packages, gpu=torch.cuda.get_device_name(0)))
    path = core.resolve_model_path('/kaggle/input/models/' + binding['model_source'])
    check()
    set_phase('tokenizer')
    tokenizer = transformers.AutoTokenizer.from_pretrained(
        path, local_files_only=True, trust_remote_code=False)

    def train(rows, seed, output, before_checkpoint):
        model, _ = kaggle.prepare(path, seed, retain, check)
        try:
            return train_lora(model, tokenizer, rows, seed, output, steps=STEPS, split=None,
                              dry_run=False, check=check, retain=retain,
                              before_checkpoint=before_checkpoint)
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    @contextmanager
    def evaluation(adapter):
        model, _, _ = evaluate_runner.load_base(path, retain, check, attention=ATTENTION)
        evaluate_runner.attention_readback(model, ATTENTION, retain, 'base')
        if adapter is not None:
            from peft import PeftConfig, PeftModel

            config = PeftConfig.from_pretrained(adapter, local_files_only=True)
            config.base_model_name_or_path = str(path)
            model = PeftModel.from_pretrained(model, adapter, config=config,
                                              local_files_only=True, is_trainable=False)
            evaluate_runner.attention_readback(model, ATTENTION, retain, 'adapter')
        model.eval()

        class CheckDeadline(transformers.StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                check()
                return False

        def generate(ids, *, max_new_tokens, stop_token_id):
            inputs = torch.tensor([ids], device='cuda:0')
            with torch.inference_mode():
                result = model.generate(
                    input_ids=inputs, attention_mask=torch.ones_like(inputs),
                    max_new_tokens=max_new_tokens, eos_token_id=stop_token_id,
                    pad_token_id=tokenizer.pad_token_id, do_sample=False, num_beams=1,
                    stopping_criteria=transformers.StoppingCriteriaList([CheckDeadline()]))
            return core.decode_reply(tokenizer, result[0, len(ids):].tolist(), 'gemma-3-12b-it')

        try:
            yield generate
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    return tokenizer, train, evaluation
