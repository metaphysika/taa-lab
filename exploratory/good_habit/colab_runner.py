"""Receipt-gated Colab runner for public good-habit jobs.

One call does everything from the approved receipt. It is safe to start twice:
a second start is refused unless the dropped-tab rule in the binding allows it.
A small `status.json` in Drive says where the job is. Nothing here reads sealed
material, and no Kaggle code path is changed.
"""

import gc
import hashlib
import json
import math
import re
import secrets
import shutil
import signal
import time
from contextlib import contextmanager
from pathlib import Path

from exploratory.k2_kaggle.core import STACK, WHEELS
from exploratory.test1.runner import MODEL_SOURCE

from . import colab_run as plan
from .data import SEEDS
from .dry_run import ATTENTION, run_dry_run
from .runner import compare_tensor_maps

OK_FILE = 'CHECKPOINT_OK.json'
WORK = Path('/content/good-habit-work')
WHEEL_ROOT = Path('/kaggle/input/k2-wheels')
FINISHED = ('complete', 'stopped', 'error')


class DeadlineExceeded(Exception):
    pass


class StartRefused(Exception):
    """A second start that the dropped-tab rule does not allow. The message is a fixed phrase."""


def binding_digest(binding):
    return hashlib.sha256(json.dumps(binding, sort_keys=True).encode('utf-8')).hexdigest()


def approval_words(binding):
    route = binding['route']
    return (f"Approve the good-habit {binding['stage_name']} on {route['platform']} "
            f"{route['accelerator']} at {binding['repo_commit']} "
            f"with binding {binding_digest(binding)}.")


def file_sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    contents = json.dumps(value, indent=2, allow_nan=False) + '\n'
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(contents, encoding='utf-8')
    temporary.replace(path)
    return contents


# ---- approval and source checks -------------------------------------------------

def check_model_hashes(hashes):
    if (not isinstance(hashes, dict) or not hashes
            or any(not re.fullmatch(r'[a-f0-9]{64}', str(digest)) for digest in hashes.values())
            or any(Path(name).is_absolute() or '..' in Path(name).parts for name in hashes)
            or hashes.get('config.json') != plan.KAGGLE_CONFIG_SHA256
            or 'tokenizer_config.json' not in hashes
            or not any(name.endswith('.safetensors') for name in hashes)):
        raise ValueError('base model hash list is not the Kaggle copy')


def verify_sources(binding, repo):
    if not re.fullmatch(r'[0-9a-f]{40}', binding['repo_commit']):
        raise ValueError('invalid source commit')
    if (repo / 'COMMIT.txt').read_text(encoding='ascii').strip() != binding['repo_commit']:
        raise ValueError('source commit mismatch')
    required = {f'exploratory/good_habit/{name}.py' for name in ('colab_run', 'colab_runner')}
    if not required <= set(binding['source_sha256']):
        raise ValueError('public source manifest is incomplete')
    for name, digest in binding['source_sha256'].items():
        relative = Path(name)
        if (relative.is_absolute() or relative.drive or '..' in relative.parts
                or any('sealed' in part.casefold() or part.casefold() == 'keys.env'
                       for part in relative.parts)):
            raise ValueError('source manifest contains a forbidden path')
        if hashlib.sha256((repo / relative).read_bytes()).hexdigest() != digest:
            raise ValueError('public source hash mismatch')


def verify(binding, receipt, repo, job):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval_words(binding)):
        raise ValueError('exact approved Colab receipt required')
    route = binding['route']
    if route != dict(platform=plan.PLATFORM, accelerator=route.get('accelerator')):
        raise ValueError('the approval does not name the Colab route')
    if job not in plan.select_jobs(binding['jobs']):
        raise ValueError('job is outside the approved stage')
    if (binding['settings'] != plan.settings(route['accelerator'])
            or binding['model_source'] != MODEL_SOURCE):
        raise ValueError('Colab settings differ from the plan')
    check_model_hashes(binding['model_sha256'])
    verify_sources(binding, Path(repo))


# ---- status file and start guard ------------------------------------------------

class Status:
    """The small Drive file that T3 or Grok Bot may read. Never holds case text or replies."""

    def __init__(self, path, fields, now):
        self.path, self.fields, self.now, self.written = Path(path), dict(fields), now, None

    def write(self):
        moment = self.now()
        self.fields.update(heartbeat_epoch=moment, updated_utc=time.strftime(
            '%Y-%m-%dT%H:%M:%SZ', time.gmtime(moment)))
        write_json(self.path, self.fields)
        self.written = moment

    def update(self, **fields):
        self.fields.update(fields)
        self.write()

    def beat(self, **fields):
        self.fields.update(fields)
        if self.written is None or self.now() - self.written >= plan.HEARTBEAT_SECONDS:
            self.write()


def read_status(job_dir):
    path = Path(job_dir) / 'status.json'
    return json.loads(path.read_bytes()) if path.is_file() else None


def claim(job_dir, rule, *, stale_seconds, settle_seconds, identity, now=time.time, sleep=time.sleep):
    """Decide whether this start may proceed, and claim the attempt. Returns (attempt, Status)."""
    job_dir = Path(job_dir)
    previous = read_status(job_dir)
    attempt = 1
    if previous is not None:
        if previous['state'] in FINISHED:
            raise StartRefused('this job already ended as ' + previous['state'])
        if previous['state'] != 'running':
            raise StartRefused('status.json is not readable as a job state')
        if now() - previous['heartbeat_epoch'] < stale_seconds:
            raise StartRefused('another session is running this job')
        if rule['action'] != 'restart' or previous['attempt'] >= rule['max_attempts']:
            raise StartRefused('the dropped-tab rule allows no further start')
        attempt = previous['attempt'] + 1
        with (job_dir / 'attempts.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(dict(outcome='dropped', last_status=previous)) + '\n')
    job_dir.mkdir(parents=True, exist_ok=True)
    session = secrets.token_hex(8)
    status = Status(job_dir / 'status.json', dict(
        identity, state='running', attempt=attempt, session=session, phase='claim',
        step=None, last_checkpoint=None), now)
    status.write()
    sleep(settle_seconds)
    if read_status(job_dir).get('session') != session:
        raise StartRefused('another session claimed this job')
    return attempt, status


# ---- Drive copies ---------------------------------------------------------------

def tree_hashes(folder):
    folder = Path(folder)
    return {path.relative_to(folder).as_posix(): file_sha256(path)
            for path in sorted(folder.rglob('*')) if path.is_file() and path.name != OK_FILE}


def verified(folder):
    """Return the hash list of a complete Drive copy, or None if it is missing or damaged."""
    marker = Path(folder) / OK_FILE
    if not marker.is_file():
        return None
    try:
        expected = json.loads(marker.read_bytes())['files']
    except (ValueError, KeyError, TypeError):
        return None
    return expected if expected and tree_hashes(folder) == expected else None


def mirror(source, target):
    """Copy a folder to Drive, check every byte, and write the OK marker last."""
    source, target = Path(source), Path(target)
    hashes = tree_hashes(source)
    if not hashes:
        raise ValueError('nothing to copy to Drive')
    if target.exists():
        raise ValueError('a Drive copy already exists at the target')
    for name in hashes:
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, destination)
    if tree_hashes(target) != hashes:
        raise ValueError('Drive copy failed SHA-256 verification')
    write_json(target / OK_FILE, dict(files=hashes))
    return hashes


def latest_checkpoint(folder):
    """Newest checkpoint-N under folder whose Drive copy is complete: (step, path) or None."""
    found = []
    for path in Path(folder).glob('checkpoint-*'):
        number = path.name.removeprefix('checkpoint-')
        if number.isdigit() and path.is_dir():
            found.append((int(number), path))
    for step, path in sorted(found, reverse=True):
        if verified(path) is not None:
            return step, path
    return None


class DriveKeeper:
    """Copies each saved checkpoint and adapter of the current training run to Drive."""

    def __init__(self, attempt_dir, retain_event, status):
        self.attempt_dir, self.retain_event, self.status = Path(attempt_dir), retain_event, status
        self.name = self.folder = None

    def start(self, name, folder):
        self.name, self.folder = name, Path(folder)

    def keep(self, source, kind):
        relative = Path(kind) / self.name / Path(source).name
        hashes = mirror(source, self.attempt_dir / relative)
        self.retain_event(dict(event='drive_copy', path=relative.as_posix(), files=len(hashes)))
        return relative.as_posix()

    def event(self, event):
        """The training `retain` hook: record the event, and copy a checkpoint once it is saved."""
        self.retain_event(event)
        if event.get('event') == 'checkpoint_saved':
            copied = self.keep(self.folder / f"checkpoint-{event['step']}", 'checkpoints')
            self.status.update(last_checkpoint=copied, step=event['step'])


def fetch_model(source, target, expected, check=lambda: None, progress=lambda: None):
    """Copy the base model from Drive to local disk; every file must match the bound hash list."""
    source, target = Path(source), Path(target)
    names = {path.relative_to(source).as_posix() for path in source.rglob('*') if path.is_file()}
    if names != set(expected):
        raise ValueError('base model file list differs from the bound list')
    for name in sorted(expected):
        check()
        progress()
        destination = target / name
        if destination.is_file() and file_sha256(destination) == expected[name]:
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, destination)
        if file_sha256(destination) != expected[name]:
            raise ValueError('base model file failed SHA-256 verification')
    return target


# ---- the job ----------------------------------------------------------------------

@contextmanager
def deadline(seconds, *, hard):
    expires = time.monotonic() + seconds

    def timeout(*_):
        raise DeadlineExceeded('Colab job wall-clock limit reached')

    def check():
        if time.monotonic() >= expires:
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


def run_staged(binding, receipt, repo, job, stage_dir, *, work=WORK, backend=None,
               now=time.time, sleep=time.sleep):
    """Run one approved public job. `stage_dir` is the staged folder in Drive."""
    stage_dir = Path(stage_dir)
    digest = binding_digest(binding)
    try:
        if callable(receipt):
            receipt = receipt()
        verify(binding, receipt, Path(repo), job)
        rule = binding['settings']['dropped_tab']
        job_dir = stage_dir / plan.label(job)
        attempt, status = claim(
            job_dir, rule['by_job'][job['kind']], stale_seconds=rule['stale_seconds'],
            settle_seconds=rule['settle_seconds'], now=now, sleep=sleep,
            identity=dict(job=plan.label(job), binding_digest=digest,
                          repo_commit=binding['repo_commit'], route=binding['route']))
    except BaseException as exc:
        refused = isinstance(exc, StartRefused)
        print(json.dumps(dict(status='refused' if refused else 'error',
                              reason=str(exc) if refused else 'error',
                              exception_class=type(exc).__name__, last_phase='start',
                              report_unavailable='job_not_started')), flush=True)
        raise

    attempt_dir = job_dir / f'attempt-{attempt}'
    public = attempt_dir / 'public'
    report = dict(status='running', job=job, attempt=attempt, route=binding['route'],
                  binding_digest=digest, repo_commit=binding['repo_commit'])
    last_phase = 'output'

    def set_phase(phase):
        nonlocal last_phase
        last_phase = phase
        status.update(phase=phase)

    def save_report():
        return write_json(public / 'report.json', report)

    def publish(phase, counts):
        report[phase] = counts
        save_report()
        status.beat(phase=phase)

    def append(name, event):
        with (public / name).open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + '\n')

    def retain_event(event):
        append('events.jsonl', event)
        if event.get('event') == 'step_resources':
            status.beat(step=event['step'])
        else:
            status.beat()

    def record_error(exc, state='error', reason='error'):
        report.update(status=state, reason=reason, exception_class=type(exc).__name__,
                      last_phase=last_phase)

    try:
        public.mkdir(parents=True, exist_ok=False)
        local = Path(work) / f'{digest[:12]}-{plan.label(job)}-attempt-{attempt}'
        local.mkdir(parents=True, exist_ok=False)
        save_report()
        with deadline(binding['settings']['time_limits_seconds'][job['kind']],
                      hard=backend is None) as check:
            set_phase('preflight')
            factory = backend or local_backend
            tokenizer, base, train, compare, adapter = factory(
                binding=binding, local=local, attempt_dir=attempt_dir,
                model_dir=stage_dir.parent / plan.MODEL_FOLDER, retain_event=retain_event,
                publish=publish, check=check, set_phase=set_phase, status=status)
            set_phase('sequence')
            result = run_dry_run(
                base, train, compare, adapter, tokenizer,
                retain=lambda event: append('public_transcripts.jsonl', event),
                retain_counts=publish, check=check)
            report.update(result)
        report['status'] = 'complete'
    except DeadlineExceeded:
        report.update(status='stopped', reason='deadline', last_phase=last_phase)
    except KeyboardInterrupt as exc:
        record_error(exc, state='stopped', reason='interrupted')
        raise
    except BaseException as exc:
        record_error(exc)
        raise
    finally:
        try:
            contents = save_report()
        except BaseException:
            report['report_unavailable'] = 'report_write_failed'
            contents = json.dumps(report) + '\n'
        try:
            status.update(state=report['status'], phase=last_phase,
                          reason=report.get('reason'),
                          exception_class=report.get('exception_class'))
        finally:
            print(contents, end='', flush=True)
    return report


# ---- the real Colab backend (never called offline) ------------------------------

def install_stack(run=None, wheel_root=WHEEL_ROOT):
    """Install the Kaggle-pinned versions and stage the pinned wheel where core.install_wheels looks."""
    import importlib
    import subprocess
    import sys
    from importlib.metadata import PackageNotFoundError, version

    run = run or subprocess.run

    def installed(name):
        try:
            return version(name).split('+')[0]
        except PackageNotFoundError:
            return None

    pip = [sys.executable, '-m', 'pip']
    if installed('torch') != STACK['torch']:
        run([*pip, 'install', f"torch=={STACK['torch']}", '--index-url', plan.TORCH_INDEX], check=True)
    needed = [f'{name}=={STACK[name]}' for name in ('transformers', 'peft', 'accelerate')
              if installed(name) != STACK[name]]
    if needed:
        run([*pip, 'install', *needed], check=True)
    wheel_root = Path(wheel_root)
    wheel_root.mkdir(parents=True, exist_ok=True)
    for name in WHEELS:
        if not (wheel_root / name).is_file():
            package, wheel_version = name.split('-')[:2]
            run([*pip, 'download', f'{package}=={wheel_version}', '--no-deps',
                 '--only-binary=:all:', '--platform', 'manylinux_2_24_x86_64',
                 '--dest', str(wheel_root)], check=True)
    importlib.invalidate_caches()


def environment(binding, run=None):
    """GPU, driver, library versions, and commit, for public/environment.json."""
    import platform
    import subprocess
    import sys
    from importlib.metadata import distributions, version

    import torch

    run = run or subprocess.run
    query = run(['nvidia-smi', '--query-gpu=name,driver_version,memory.total',
                 '--format=csv,noheader'], capture_output=True, text=True, check=False)
    packages = sorted({f"{item.metadata['Name']}=={item.version}" for item in distributions()
                       if item.metadata['Name']})
    return dict(
        platform=plan.PLATFORM, repo_commit=binding['repo_commit'],
        binding_digest=binding_digest(binding),
        gpu=torch.cuda.get_device_name(0), visible_gpus=torch.cuda.device_count(),
        gpu_memory_bytes=torch.cuda.get_device_properties(0).total_memory,
        nvidia_smi=query.stdout.strip() if query.returncode == 0 else None,
        cuda=torch.version.cuda, cudnn=torch.backends.cudnn.version(), torch=torch.__version__,
        python=sys.version, os=platform.platform(),
        pinned={name: version(name) for name in STACK},
        packages=packages,
    )


def local_backend(*, binding, local, attempt_dir, model_dir, retain_event, publish, check,
                  set_phase, status):
    """The Colab counterpart of runner.local_backend. Called only after the receipt is verified.

    Model loading, training, and generation go through the same functions as on Kaggle
    (ft1.kaggle.prepare, evaluate_runner.load_base, training.train_lora). The differences are
    the GPU check, where the model and wheel come from, and that checkpoints are copied to
    Drive and kept.
    """
    set_phase('stack')
    install_stack()

    from exploratory.ft1 import evaluate_runner, kaggle
    from exploratory.k2_kaggle import core, ft0b
    from .training import train_lora

    retain_event(dict(event='local_wheels', sha256=core.install_wheels()))
    packages = core.check_stack()
    ft0b.check_internals()

    import torch
    import transformers

    wanted = binding['route']['accelerator']
    if torch.cuda.device_count() != 1 or wanted not in torch.cuda.get_device_name(0):
        raise ValueError('exactly one GPU of the approved type is required')
    record = environment(binding)
    write_json(attempt_dir / 'public' / 'environment.json', record)
    retain_event(dict(event='preflight_ok', packages=packages, gpu=record['gpu']))
    publish('environment', {key: record[key] for key in
                            ('gpu', 'gpu_memory_bytes', 'nvidia_smi', 'cuda', 'torch', 'pinned')})

    set_phase('model')
    path = fetch_model(model_dir, Path(local).parent / 'base-model', binding['model_sha256'], check,
                       status.beat)
    tokenizer = transformers.AutoTokenizer.from_pretrained(path, local_files_only=True,
                                                           trust_remote_code=False)
    folders = dict(resumed=Path(local) / 'resumed', uninterrupted=Path(local) / 'uninterrupted')
    keeper = DriveKeeper(attempt_dir, retain_event, status)

    @contextmanager
    def evaluation(adapter_path=None):
        model, _, _ = evaluate_runner.load_base(path, retain_event, check, attention=ATTENTION)
        evaluate_runner.attention_readback(model, ATTENTION, retain_event, 'base')
        if adapter_path is not None:
            from peft import PeftConfig, PeftModel

            config = PeftConfig.from_pretrained(adapter_path, local_files_only=True)
            config.base_model_name_or_path = str(path)
            model = PeftModel.from_pretrained(model, adapter_path, config=config,
                                              local_files_only=True, is_trainable=False)
            evaluate_runner.attention_readback(model, ATTENTION, retain_event, 'adapter')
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

    def train(rows, steps, split):
        name = 'uninterrupted' if split is None else 'resumed'
        keeper.start(name, folders[name])
        started = time.perf_counter()
        model, _ = kaggle.prepare(path, SEEDS[0], retain_event, check)
        load_seconds = time.perf_counter() - started
        try:
            result = train_lora(model, tokenizer, rows, SEEDS[0], folders[name], steps=steps,
                                split=split, dry_run=True, check=check, retain=keeper.event)
            if (not math.isfinite(result['seconds_per_training_step'])
                    or result['seconds_per_training_step'] <= 0):
                raise ValueError('training throughput measurement is invalid')
            keeper.keep(folders[name] / 'adapter', 'adapters')
            return dict(result, model_load_seconds=load_seconds)
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    def compare():
        from safetensors.torch import load_file

        first, second = (load_file(str(folder / 'adapter' / 'adapter_model.safetensors'), device='cpu')
                         for folder in (folders['resumed'], folders['uninterrupted']))
        return compare_tensor_maps(first, second)

    return tokenizer, evaluation, train, compare, lambda: evaluation(folders['resumed'] / 'adapter')
