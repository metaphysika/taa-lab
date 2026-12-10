"""Exact-receipt Job B runner (amendment 2). It saves raw rows only; `job_b_inputs score` reads them offline. No resume."""
import json
import math
from pathlib import Path
import time

from .job_a_run import SETTINGS as JOB_A, locked
from .openbook_inputs import checked, encode, sha
from .openbook_run import MODEL, SETTINGS as OPENBOOK, STACK, WHEELS, WHEEL_SHA, save_atomic

INPUT = 'exploratory/aquinas_concept/job_b_inputs_v1.json'
NOTE = 'docs/process/AQUINAS_JOB_B_RUN_NOTE.md'
CAP, PROMPTS, HELD, SAVE_EVERY = 256, 1574, 288, 10
TIME_LIMIT = 6 * 3600
SETTINGS = dict({k: JOB_A[k] for k in ('attention', 'memory_fraction', 'quantization', 'double_quant', 'compute_dtype', 'surprise_chunk',
                                       'log_probability_dtype', 'do_sample', 'num_beams', 'use_cache')},
                max_new_tokens=CAP, prefill_chunk_size=OPENBOOK['prefill_chunk_size'], time_limit_seconds=TIME_LIMIT)
SOURCE = tuple('exploratory/aquinas_concept/' + n for n in (
    'job_b_run.py', 'job_b_backend.py', 'job_a_run.py', 'job_a_inputs.py', 'job_a_score.py', 'job_a_backend.py', 'agentic_backend.py',
    'openbook_run.py', 'openbook_cases.py', 'openbook_inputs.py', 'openbook_score.py', 'manual_excerpts.py')) + (NOTE, INPUT)


def approval(binding):
    return f"Approve Aquinas Job B at {binding['commit']} inputs {binding['inputs_sha256']} binding {sha(encode(binding))}"


def verify(binding, receipt):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding or receipt.get('approval_words') != approval(binding)
            or binding['job'] != 'job-b' or binding['model'] != MODEL or binding['wheels'] != WHEELS or binding['stack'] != STACK
            or binding['settings'] != SETTINGS or binding['wheel_sha256'] != WHEEL_SHA or binding['adapter'] is not None):
        raise ValueError('exact approved receipt required')


def validate_inputs(inputs, prompts=PROMPTS, held=HELD):
    ids = [r['id'] for r in inputs['prompts'] + inputs['held']]
    tokens = lambda ids: ids and all(type(i) is int and i >= 0 for i in ids)
    if len(inputs['prompts']) != prompts or len(inputs['held']) != held or len(set(ids)) != len(ids):
        raise ValueError('input roster invalid')
    if any(not tokens(p['tokens']) or p['tokens'][0] != inputs['start_token'] for p in inputs['prompts']):
        raise ValueError('invalid prompt')
    for h in inputs['held']:
        places = h['scored'] + h['labels'] + h['quoted']
        if not tokens(h['tokens']) or not h['scored'] or len(set(places)) != len(places) or not all(0 < i < len(h['tokens']) for i in places):
            raise ValueError('invalid held-out record')


def run(binding, receipt, repo, mounted, output, *, load_backend=None, clock=time.monotonic):
    verify(binding, receipt)
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if load_backend is None and Path(__file__).resolve() != repo / 'exploratory/aquinas_concept/job_b_run.py':
        raise ValueError('runner must execute from bound source')
    if (repo / 'COMMIT.txt').read_text().strip() != binding['commit'] or set(binding['source_sha256']) != set(SOURCE):
        raise ValueError('source commit or manifest mismatch')
    for name, digest in binding['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo):
            raise ValueError('source path escape')
        checked(path, digest)
    inputs = json.loads(checked(repo / INPUT, binding['inputs_sha256']))
    validate_inputs(inputs)
    output.mkdir(parents=True, exist_ok=False)  # a relaunch needs a new approval and a fresh output
    started = clock()
    with locked(output / 'run.lock'):
        rows = []
        raw = dict(binding_sha256=sha(encode(binding)), rows=rows, status='started')
        save_atomic(output / 'raw.json', raw)

        def keep(row):
            rows.append(row)
            if len(rows) % SAVE_EVERY == 0:
                save_atomic(output / 'raw.json', raw)
            if clock() - started > TIME_LIMIT:
                raise ValueError('time limit reached')
        try:
            if load_backend is None:
                from .job_b_backend import backend
                load_backend = backend
            reply, surprise = load_backend(mounted, inputs, CAP)
            for h in inputs['held']:
                places = sorted(h['scored'] + h['labels'] + h['quoted'])
                values = surprise(dict(tokens=h['tokens'], scored_positions=places))
                if len(values) != len(places) or any(type(v) not in (int, float) or not math.isfinite(v) or v > 0 for v in values):
                    raise ValueError('invalid surprise')
                keep(dict(kind='surprise', id=h['id'], positions=places, log_probabilities=values))
            for p in inputs['prompts']:
                text, count, eos = reply(p['tokens'])
                keep(dict(kind='reply', id=p['id'], raw=text, generated_tokens=count, eos=eos))
            raw['status'] = 'complete'
        except BaseException as exc:
            raw.update(status='stopped', exception_class=type(exc).__name__, exception_message=str(exc)[:500])  # public texts only
            raise
        finally:
            raw['seconds'] = clock() - started
            save_atomic(output / 'raw.json', raw)
    return dict(status=raw['status'], rows=len(rows), seconds=raw['seconds'])
