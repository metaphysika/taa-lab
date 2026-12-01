"""Receipt-gated Colab runner for PUBLIC good-habit jobs.

One call does everything from the approved receipt. Each start makes its own job
folder in Drive, named with a random session id, so no start can write over
another. A start is refused when it can see an earlier job folder, and a run that
ever sees a second one stops as a duplicate. A small `status.json` says where the
job is. Nothing here
reads sealed material, and no Kaggle code path is changed.

Only `status.json` is meant for a monitor. The `public/` files hold the replies
to public practice cases; this runner must not be reused for sealed cases.
"""

import gc
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import signal
import sys
import tempfile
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
# Colab mounts /kaggle/input read-only (found by the first parity start, 2026-12-01), so the
# pinned wheel goes in a Colab folder, and the Kaggle loader is told where to look.
WHEEL_ROOT = Path('/content/good-habit-wheels')
# The public files whose hashes the report carries. environment.json is among them because
# the pre-run gate reads the GPU and library versions from it.
PUBLIC_HASHED = ('events.jsonl', 'public_transcripts.jsonl', 'environment.json')
STATUS_FIELDS = ('job', 'binding_digest', 'repo_commit', 'route', 'state', 'session', 'phase',
                 'step', 'last_checkpoint', 'heartbeat_epoch', 'updated_utc', 'reason',
                 'exception_class')


class DeadlineExceeded(Exception):
    pass


class StartRefused(Exception):
    """A start while another job folder for this job is visible. The message is a fixed phrase."""


class DuplicateStart(Exception):
    """A second job folder for this job became visible while this run was going."""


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


def plain_files(folder, below=None):
    """Relative names of the regular files under folder. Links are refused, not followed.

    Checked before any file content is read: the folder itself, everything inside it, and,
    when `below` is given, each parent folder between `below` and the folder. Folders above
    `below` (the Drive mount itself) are not checked. A folder that cannot be listed is an error.
    """
    folder = Path(folder)
    if below is not None:
        parent = Path(below)
        for part in folder.relative_to(parent).parts[:-1]:
            parent = parent / part
            if parent.is_symlink():
                raise ValueError('links are not allowed above a checked folder')
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('a checked folder must be a real folder, not a link')
    names = set()

    def unreadable(error):
        raise ValueError('a checked folder could not be listed')

    for root, folders, files in os.walk(folder, followlinks=False, onerror=unreadable):
        for name in (*folders, *files):
            if (Path(root) / name).is_symlink():
                raise ValueError('links are not allowed in a checked folder')
        for name in files:
            path = Path(root) / name
            if not path.is_file():
                raise ValueError('only plain files are allowed in a checked folder')
            names.add(path.relative_to(folder).as_posix())
    return names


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
    """The source folder must hold exactly the bound files, byte for byte, and nothing else."""
    if not re.fullmatch(r'[0-9a-f]{40}', binding['repo_commit']):
        raise ValueError('invalid source commit')
    required = {f'exploratory/good_habit/{name}.py' for name in ('colab_run', 'colab_runner')}
    if not required <= set(binding['source_sha256']):
        raise ValueError('public source manifest is incomplete')
    for name in binding['source_sha256']:
        relative = Path(name)
        if (relative.is_absolute() or relative.drive or '..' in relative.parts
                or any('sealed' in part.casefold() or part.casefold() == 'keys.env'
                       for part in relative.parts)):
            raise ValueError('source manifest contains a forbidden path')
    # The folder is checked for links and for its exact file list before any file is opened.
    if plain_files(repo) != set(binding['source_sha256']) | {'COMMIT.txt'}:
        raise ValueError('source folder differs from the bound file list')
    if (repo / 'COMMIT.txt').read_text(encoding='ascii').strip() != binding['repo_commit']:
        raise ValueError('source commit mismatch')
    for name, digest in binding['source_sha256'].items():
        if hashlib.sha256((repo / name).read_bytes()).hexdigest() != digest:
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


# ---- status file and the single claim -------------------------------------------

class Status:
    """The small Drive file a monitor may read. Only the fields in STATUS_FIELDS, never case text."""

    def __init__(self, path, fields, now, guard=lambda: None):
        self.path, self.fields, self.now, self.written = Path(path), dict(fields), now, None
        self.guard = guard

    def write(self, *, final=False):
        if not final:
            self.guard()   # every progress write first checks for a duplicate start
        moment = self.now()
        self.fields.update(heartbeat_epoch=moment, updated_utc=time.strftime(
            '%Y-%m-%dT%H:%M:%SZ', time.gmtime(moment)))
        if set(self.fields) - set(STATUS_FIELDS):
            raise ValueError('status.json may hold only its fixed fields')
        write_json(self.path, self.fields)
        self.written = moment

    def update(self, *, final=False, **fields):
        self.fields.update(fields)
        self.write(final=final)

    def beat(self, **fields):
        self.fields.update(fields)
        if self.written is None or self.now() - self.written >= plan.HEARTBEAT_SECONDS:
            self.write()


def read_status(job_dir):
    try:
        return json.loads((Path(job_dir) / 'status.json').read_bytes())
    except (OSError, ValueError):
        return None


def job_folders(stage_dir, label):
    """Names of every job folder for this job that is visible in the stage folder."""
    return sorted(path.name for path in Path(stage_dir).glob(label + '.*'))


def claim(stage_dir, label, identity, *, settle_seconds, now=time.time, sleep=time.sleep):
    """Start the one run of a job: returns (job_dir, status, guard).

    Each start gets its own folder, `<label>.<session id>`, so two starts can never write
    into the same place. A start is refused if any job folder is already visible. Drive
    cannot make that exclusive across two machines, so `guard` is called again and again
    during the run and raises DuplicateStart as soon as a second folder shows up.
    """
    stage_dir = Path(stage_dir)
    if job_folders(stage_dir, label):
        raise StartRefused('this job was already started; a new start needs a new approval')
    session = secrets.token_hex(8)
    job_dir = stage_dir / f'{label}.{session}'
    job_dir.mkdir(exist_ok=False)

    def guard():
        if job_folders(stage_dir, label) != [job_dir.name]:
            raise DuplicateStart('more than one job folder is visible for this job')

    status = Status(job_dir / 'status.json', dict(
        identity, state='running', session=session, phase='claim', step=None,
        last_checkpoint=None, reason=None, exception_class=None), now, guard)
    try:
        status.write()
        sleep(settle_seconds)
        guard()
    except BaseException as exc:
        # This start goes no further. Say so in its own folder, which stays as a marker.
        duplicate = isinstance(exc, DuplicateStart)
        try:
            status.update(final=True, state='error' if duplicate else 'stopped',
                          reason='duplicate_start' if duplicate else 'interrupted_at_start',
                          exception_class=type(exc).__name__)
        except BaseException:
            pass
        if duplicate:
            raise StartRefused('another start of this job is visible; every start must stop') from None
        raise
    return job_dir, status, guard


# ---- Drive copies ---------------------------------------------------------------

def tree_hashes(folder):
    folder = Path(folder)
    return {name: file_sha256(folder / name) for name in sorted(plain_files(folder))
            if name != OK_FILE}   # only the marker at the top is left out


def verified(folder):
    """Return the hash list of a complete Drive copy, or None if it is missing or damaged.

    This shows the copy is whole. It does not show that training can resume from it.
    """
    folder = Path(folder)
    try:
        # The whole folder is checked for links first; the marker is opened only after that.
        if OK_FILE not in plain_files(folder):
            return None
        expected = json.loads((folder / OK_FILE).read_bytes())['files']
        return expected if expected and tree_hashes(folder) == expected else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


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

    def __init__(self, job_dir, retain_event, status):
        self.job_dir, self.retain_event, self.status = Path(job_dir), retain_event, status
        self.name = self.folder = None

    def start(self, name, folder):
        self.name, self.folder = name, Path(folder)

    def keep(self, source, kind):
        relative = Path(kind) / self.name / Path(source).name
        started = time.perf_counter()
        hashes = mirror(source, self.job_dir / relative)
        self.retain_event(dict(event='drive_copy', path=relative.as_posix(), files=len(hashes),
                               seconds=time.perf_counter() - started))
        return relative.as_posix()

    def event(self, event):
        """The training `retain` hook: record the event, and copy a checkpoint once it is saved."""
        self.retain_event(event)
        if event.get('event') == 'checkpoint_saved':
            copied = self.keep(self.folder / f"checkpoint-{event['step']}", 'checkpoints')
            self.status.update(last_checkpoint=copied, step=event['step'])


def fetch_model(source, target, expected, check=lambda: None, progress=lambda: None, below=None):
    """Copy the base model from Drive into a new folder. Both must hold exactly the bound files.

    The target must not exist yet: nothing left by an earlier run can be read or overwritten.
    """
    source, target = Path(source), Path(target)
    if plain_files(source, below) != set(expected):
        raise ValueError('base model file list differs from the bound list')
    target.mkdir(parents=True, exist_ok=False)
    for name in sorted(expected):
        check()
        progress()
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, destination)
        if file_sha256(destination) != expected[name]:
            raise ValueError('base model file failed SHA-256 verification')
    if plain_files(target) != set(expected):
        raise ValueError('local base model folder holds files outside the bound list')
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
    """Run one approved public job, once. `stage_dir` is the staged folder in Drive."""
    stage_dir = Path(stage_dir)
    digest = binding_digest(binding)
    started = time.monotonic()
    try:
        if callable(receipt):
            receipt = receipt()
        verify(binding, receipt, Path(repo), job)
        job_dir, status, guard = claim(
            stage_dir, plan.label(job),
            dict(job=plan.label(job), binding_digest=digest,
                 repo_commit=binding['repo_commit'], route=binding['route']),
            settle_seconds=binding['settings']['dropped_tab']['settle_seconds'],
            now=now, sleep=sleep)
    except BaseException as exc:
        refused = isinstance(exc, StartRefused)
        print(json.dumps(dict(status='refused' if refused else 'error',
                              reason=str(exc) if refused else 'error',
                              exception_class=type(exc).__name__, last_phase='start',
                              report_unavailable='job_not_started')), flush=True)
        raise

    # This process made job_dir itself, under a random name, so nothing in it is anyone else's.
    public = job_dir / 'public'
    report = dict(status='running', job=job, route=binding['route'], session=job_dir.suffix[1:],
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
        public.mkdir()
        save_report()
        Path(work).mkdir(parents=True, exist_ok=True)
        local = Path(tempfile.mkdtemp(prefix=f'{digest[:12]}-{plan.label(job)}-', dir=work))
        with deadline(binding['settings']['time_limits_seconds'][job['kind']],
                      hard=backend is None) as check:
            set_phase('preflight')
            factory = backend or local_backend
            tokenizer, base, train, compare, adapter = factory(
                binding=binding, local=local, job_dir=job_dir,
                model_dir=stage_dir.parent / plan.MODEL_FOLDER, retain_event=retain_event,
                publish=publish, check=check, set_phase=set_phase, status=status)
            set_phase('sequence')
            result = run_dry_run(
                base, train, compare, adapter, tokenizer,
                retain=lambda event: append('public_transcripts.jsonl', event),
                retain_counts=publish, check=check)
            report.update(result)
            guard()   # a run that can see a second start is never marked complete
            # Ties the public logs and the environment record to this report, so a mixed-up
            # copy is caught later. A job with no environment record cannot be complete.
            report['public_sha256'] = {name: file_sha256(public / name) for name in PUBLIC_HASHED}
        report['status'] = 'complete'
    except DeadlineExceeded:
        report.update(status='stopped', reason='deadline', last_phase=last_phase)
    except DuplicateStart as exc:
        record_error(exc, reason='duplicate_start')
        raise
    except KeyboardInterrupt as exc:
        record_error(exc, state='stopped', reason='interrupted')
        raise
    except BaseException as exc:
        record_error(exc)
        raise
    finally:
        # From the runner's start to here. Not counted: the notebook's Drive mount and
        # unpacking before the runner starts, and the two final writes below.
        report['elapsed_seconds'] = time.monotonic() - started
        # The report is written first. If it cannot be written, the status must not say complete.
        try:
            contents = save_report()
        except BaseException:
            if report['status'] in ('running', 'complete'):
                report.update(status='error', reason='report_write_failed', last_phase=last_phase)
            report['report_unavailable'] = 'report_write_failed'
            contents = json.dumps(report) + '\n'
        try:
            status.update(final=True, state=report['status'], phase=last_phase,
                          reason=report.get('reason'),
                          exception_class=report.get('exception_class'))
        except BaseException:
            # report.json is the authority. The stale status still blocks any later start.
            report['status_unavailable'] = 'status_write_failed'
            contents += json.dumps(dict(status_unavailable='status_write_failed')) + '\n'
        print(contents, end='', flush=True)
    return report


def main(launch_file):
    """Entry point of the clean child process the notebook starts.

    Exit 0 only when the job is complete and both the report and the status were written;
    3 when it is complete but a final write failed; 1 otherwise.
    """
    try:
        launch = json.loads(Path(launch_file).read_bytes())
        stage_dir = Path(launch['stage_dir'])
        report = run_staged(launch['binding'],
                            lambda: json.loads((stage_dir / 'receipt.json').read_bytes()),
                            launch['repo'], launch['job'], stage_dir)
    except BaseException:
        # run_staged already printed its report or refusal. No traceback, no message.
        raise SystemExit(1) from None
    if report['status'] != 'complete':
        raise SystemExit(1)
    raise SystemExit(3 if 'status_unavailable' in report or 'report_unavailable' in report else 0)


# ---- the real Colab backend (never called offline) ------------------------------

def check_gpu(count, name, allowed):
    """Exactly one GPU, and its full device name must be on the approved list (no near matches)."""
    if count != 1 or name not in allowed:
        raise ValueError('exactly one GPU with an approved device name is required')


def checked_gpu(cuda, allowed):
    """The one GPU's name. The count is read first, so a runtime with no GPU gets this
    runner's own error instead of whatever torch raises when asked for device 0."""
    count = cuda.device_count()
    if count != 1:
        check_gpu(count, None, allowed)
    name = cuda.get_device_name(0)
    check_gpu(count, name, allowed)
    return name


def use_colab_wheel_folder(core):
    """Point the shared loaders' wheel installs at the Colab wheel folder, in this process only.

    evaluate_runner.load_base and ft1.kaggle.prepare each call core.install_wheels() again with
    no folder, and its default is /kaggle/input, where Colab has no wheel; the first base
    evaluation would stop with "missing or ambiguous wheel" (Astra's review of 89ff075c). The
    Kaggle code is not changed: this runs only in the Colab child process. The same hash check
    and offline install still run on every call.
    """
    original = core.install_wheels
    if getattr(original, 'colab_wheel_root', None) == WHEEL_ROOT:
        return

    def install_wheels(root=WHEEL_ROOT, **options):
        return original(root=root, **options)
    install_wheels.colab_wheel_root = WHEEL_ROOT
    core.install_wheels = install_wheels


def install_stack(run=None, wheel_root=WHEEL_ROOT):
    """Install the Kaggle-pinned versions and stage the pinned wheel where core.install_wheels looks."""
    import importlib
    import subprocess
    from importlib.metadata import PackageNotFoundError, version

    run = run or subprocess.run

    def installed(name):
        try:
            return version(name)
        except PackageNotFoundError:
            return None

    pip = [sys.executable, '-m', 'pip']
    if installed('torch') != plan.TORCH_BUILD:
        run([*pip, 'install', f'torch=={plan.TORCH_BUILD}', '--index-url', plan.TORCH_INDEX],
            check=True)
    # The constraint makes pip fail loudly instead of replacing the pinned torch build.
    constraint = Path(tempfile.mkdtemp(prefix='taa-pins-')) / 'constraints.txt'
    constraint.write_text(f'torch=={plan.TORCH_BUILD}\n', encoding='ascii')
    if installed('torchvision') not in (None, plan.TORCHVISION_BUILD):
        run([*pip, 'install', f'torchvision=={plan.TORCHVISION_BUILD}', '--index-url',
             plan.TORCH_INDEX, '--no-deps', '--constraint', str(constraint)], check=True)
    needed = [f'{name}=={STACK[name]}' for name in ('transformers', 'peft', 'accelerate')
              if installed(name) != STACK[name]]
    if needed:
        run([*pip, 'install', *needed, '--constraint', str(constraint)], check=True)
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
    from importlib.metadata import PackageNotFoundError, distributions, version

    import torch

    run = run or subprocess.run
    query = run(['nvidia-smi', '--query-gpu=name,driver_version,memory.total',
                 '--format=csv,noheader'], capture_output=True, text=True, check=False)
    listing = [line for line in query.stdout.splitlines() if line.strip()]
    if query.returncode != 0 or not listing:
        raise ValueError('the GPU driver record is unavailable')
    # The notebook shows torch only the first GPU. The driver lists every GPU the runtime has.
    if len(listing) != 1:
        raise ValueError('the runtime must have exactly one GPU, hidden ones included')
    if torch.__version__ != plan.TORCH_BUILD or torch.version.cuda != plan.TORCH_CUDA:
        raise ValueError('the imported torch build differs from the Kaggle build')
    try:
        torchvision = version('torchvision')
    except PackageNotFoundError:
        torchvision = None
    if torchvision not in (None, plan.TORCHVISION_BUILD):
        raise ValueError('an installed torchvision does not match the pinned torch build')
    packages = sorted({f"{item.metadata['Name']}=={item.version}" for item in distributions()
                       if item.metadata['Name']})
    return dict(
        platform=plan.PLATFORM, repo_commit=binding['repo_commit'],
        binding_digest=binding_digest(binding),
        gpu=torch.cuda.get_device_name(0), visible_gpus=torch.cuda.device_count(),
        gpu_memory_bytes=torch.cuda.get_device_properties(0).total_memory,
        nvidia_smi=query.stdout.strip(),
        cuda=torch.version.cuda, cudnn=torch.backends.cudnn.version(), torch=torch.__version__,
        torchvision=torchvision, python=sys.version, os=platform.platform(),
        pinned={name: version(name) for name in STACK},
        packages=packages,
    )


def local_backend(*, binding, local, job_dir, model_dir, retain_event, publish, check,
                  set_phase, status):
    """The Colab counterpart of runner.local_backend. Called only after the receipt is verified.

    Model loading, training, and generation go through the same functions as on Kaggle
    (ft1.kaggle.prepare, evaluate_runner.load_base, training.train_lora). The differences are
    the GPU and torch-build checks, where the model and wheel come from, and that checkpoints
    are copied to Drive and kept.
    """
    set_phase('stack')
    install_stack()

    from exploratory.ft1 import evaluate_runner, kaggle
    from exploratory.k2_kaggle import core, ft0b
    from .training import train_lora

    use_colab_wheel_folder(core)
    retain_event(dict(event='local_wheels', sha256=core.install_wheels(root=WHEEL_ROOT)))
    packages = core.check_stack()
    ft0b.check_internals()

    import torch
    import transformers

    checked_gpu(torch.cuda, binding['settings']['gpu_names'])
    record = environment(binding)
    write_json(job_dir / 'public' / 'environment.json', record)
    retain_event(dict(event='preflight_ok', packages=packages, gpu=record['gpu']))
    publish('environment', {key: record[key] for key in
                            ('gpu', 'gpu_memory_bytes', 'nvidia_smi', 'cuda', 'torch', 'pinned')})

    set_phase('model')
    # model_dir is <Drive>/<DRIVE_FOLDER>/models/<name>; every folder below <Drive> is checked.
    drive = Path(model_dir).parents[len(Path(plan.MODEL_FOLDER).parts)]
    path = fetch_model(model_dir, Path(local) / 'base-model', binding['model_sha256'], check,
                       status.beat, below=drive)
    tokenizer = transformers.AutoTokenizer.from_pretrained(path, local_files_only=True,
                                                           trust_remote_code=False)
    folders = dict(resumed=Path(local) / 'resumed', uninterrupted=Path(local) / 'uninterrupted')
    keeper = DriveKeeper(job_dir, retain_event, status)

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
