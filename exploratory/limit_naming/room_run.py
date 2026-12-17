"""Exact-receipt runner of the limit-naming room check (design sections 4 and 7). One Kaggle job, no training.

The job loads the first-run pilot (c) adapter from that kernel's output and asks it every run-set episode, then asks
the untrained Gemma 3 12B the same episodes with the same prompts and settings. The adapter pass runs first so that,
if the job hits its time limit, the deciding pass is the one kept (repair of 2026-12-17). It checks the adapter's hash
before it does anything else, and again just before loading it. It saves raw replies, a log, and hashes; never the adapter. `report.py` scores offline.

Loading, generation, and the episode loop are pilot (c)'s own (`pilot_backend`, `pilot_run.ask`, and
`trained_score.practice_episode`): greedy, at most 768 new tokens a turn, basis and note allowed before tool.
"""
import hashlib
import json
from pathlib import Path
import time

from exploratory.aquinas_concept import pilot_run
from exploratory.aquinas_concept.job_a_run import locked
from exploratory.aquinas_concept.openbook_inputs import checked, encode, sha
from exploratory.aquinas_concept.openbook_run import MODEL, STACK, WHEELS, WHEEL_SHA, save_atomic

from . import cases as C

HERE = 'exploratory/limit_naming/'
JOB = 'limit-naming-room-check'
ADAPTER_KERNEL = 'metaphysika/aquinas-pilot-c-392ab49b40ba'
# From that run's report.json (results/2026-12-11 v0.24.165 gemma3-12b-none r1 aquinas-pilot-c 392ab49b).
ADAPTER_SHA256 = {'adapter_model.safetensors': 'e68ac3964404359095df265c50273a4e6a2e5b4084fb36b9ba5a649e25aa9b60',
                  'adapter_config.json': '29e51d52a51a78c7034aee59a8947d7a8a99ed573a3c58985af8a7b4265f8b59'}
TIME_LIMIT = 6 * 3600  # the estimate is about 2 hours; Kaggle allows 12
SETTINGS = dict(pilot_run.SETTINGS, time_limit_seconds=TIME_LIMIT)
PHASES = (('adapter', True), ('untrained', False))  # the deciding adapter pass first


class WrongAdapter(ValueError):
    """The adapter file is not the pilot (c) adapter the design names."""


def approval(binding):
    return f"Approve the limit-naming room check at {binding['commit']}, one free Kaggle job, $0."


def verify(binding, receipt):
    """The job runs only with an approved receipt that binds this exact binding and the owner's sentence."""
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval(binding) or binding.get('job') != JOB
            or binding.get('adapter_kernel') != ADAPTER_KERNEL or binding.get('adapter_sha256') != ADAPTER_SHA256
            or binding.get('model') != MODEL or binding.get('wheels') != WHEELS or binding.get('stack') != STACK
            or binding.get('wheel_sha256') != WHEEL_SHA or binding.get('settings') != SETTINGS
            or binding.get('freeze_sha256') != pilot_run.FREEZE_SHA or binding.get('run_counts') != C.RUN_COUNTS
            or len(binding.get('run_set_sha256', '')) != 64):
        raise ValueError('exact approved receipt required')


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def find_adapter(root, kernel=ADAPTER_KERNEL):
    """The pilot (c) adapter folder in the attached kernel's output.

    Pilot (c) wrote its output to /kaggle/working/<slug>/ and the final adapter to <slug>/adapter/ (pilot_run.run,
    openbook_stage.NOTEBOOK). Kaggle mounts an attached kernel's output at /kaggle/input/notebooks/<owner>/<slug>/
    (measured in K2, k2_kaggle.core.resolve_adapter); the older /kaggle/input/<slug>/ layout is also accepted.
    Checkpoint folders also hold adapter files, so only a folder named `adapter` directly under <slug> counts.
    """
    owner, slug = kernel.split('/')
    root = Path(root)
    places = [root / 'notebooks' / owner / slug / slug / 'adapter', root / slug / slug / 'adapter']
    found = [p for p in places if (p / 'adapter_model.safetensors').is_file()]
    if not found:
        found = sorted({p.parent for p in root.rglob('adapter_model.safetensors')
                        if p.parent.name == 'adapter' and p.parent.parent.name == slug})
    if len(found) != 1:
        raise ValueError(f'expected exactly one pilot (c) adapter folder under {root}; found {len(found)}')
    return found[0]


def check_adapter(folder):
    """Stop with a clear message unless every named adapter file has the recorded hash."""
    for name, expected in ADAPTER_SHA256.items():
        path = Path(folder) / name
        found = file_sha256(path) if path.is_file() else 'missing'
        if found != expected:
            raise WrongAdapter(f'STOP: {name} is not the pilot (c) adapter (expected {expected}, found {found}). '
                               'Nothing was generated with it.')
    return dict(ADAPTER_SHA256)


def run(binding, receipt, repo, mounted, output, *, input_root=Path('/kaggle/input'), load_backend=None,
        limit=TIME_LIMIT):
    verify(binding, receipt)
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if load_backend is None and Path(__file__).resolve() != repo / HERE / 'room_run.py':
        raise ValueError('runner must execute from bound source')
    if (repo / 'COMMIT.txt').read_text().strip() != binding['commit']:
        raise ValueError('source commit mismatch')
    for name, digest in binding['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo):
            raise ValueError('source path escape')
        checked(path, digest)
    frozen = json.loads(checked(repo / pilot_run.FREEZE, pilot_run.FREEZE_SHA))
    cases = C.from_bytes(checked(mounted(binding['runset_dataset'], 'run_set.jsonl'), binding['run_set_sha256']))
    if C.counts(cases) != dict(pairs=C.RUN_COUNTS, episodes=2 * sum(C.RUN_COUNTS.values())):
        raise ValueError('the run set does not have the planned pairs')
    output.mkdir(parents=True, exist_ok=False)  # a relaunch needs a new approval and a fresh output
    started = time.monotonic()
    report = dict(job=JOB, binding_sha256=sha(encode(binding)), run_set_sha256=binding['run_set_sha256'],
                  status='started', phase='setup', seconds={})

    def phase(name):
        report['seconds'][report['phase']] = time.monotonic() - started
        report['phase'] = name
        save_atomic(output / 'report.json', report)
        print(json.dumps(dict(phase=name, seconds=round(time.monotonic() - started))), flush=True)

    with locked(output / 'run.lock'), (output / 'rows.jsonl').open('a', encoding='utf-8') as answers, \
            (output / 'events.jsonl').open('a', encoding='utf-8') as events:
        def line(stream):
            def write(event):
                stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + '\n')
                stream.flush()
            return write
        try:
            adapter = find_adapter(input_root)
            report['adapter_path'] = str(adapter)
            check_adapter(adapter)  # first check: before any model is loaded
            if load_backend is None:
                from exploratory.aquinas_concept.pilot_backend import Backend
                load_backend = Backend
            with pilot_run.alarm(limit) as check:
                save, retain = line(answers), line(events)

                def keep(row):
                    save(row)
                    check()
                backend = load_backend(mounted, frozen['tokenizer_sha256'], retain, check)
                items = dict(practice=cases)
                for name, with_adapter in PHASES:
                    phase(name)
                    if with_adapter:
                        report['adapter_sha256'] = check_adapter(adapter)  # second check: just before loading
                    backend.evaluate(adapter if with_adapter else None,
                                     lambda reply, surprise, name=name: pilot_run.ask(
                                         name, ('practice',), items, backend.encode, reply, surprise, keep))
                phase('finished')
            report['status'] = 'complete'
        except BaseException as exc:
            report.update(status='stopped', exception_class=type(exc).__name__, exception_message=str(exc)[:500])
            raise
        finally:
            report['seconds']['total'] = time.monotonic() - started
            answers.flush()
            events.flush()
            report['output_sha256'] = {n: file_sha256(output / n) for n in ('rows.jsonl', 'events.jsonl')}
            save_atomic(output / 'report.json', report)
    return {k: report[k] for k in ('job', 'status', 'phase', 'seconds')}
