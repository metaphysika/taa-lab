"""Exact-receipt Job A measurement check runner. Every raw unit is saved atomically; no automatic resume."""
import json
import math
from pathlib import Path

from .job_a_inputs import INPUT
from .job_a_check_backend import SLICE
from .job_a_check_score import completeness
from .openbook_inputs import checked, encode, require_digest, sha
from .openbook_run import MODEL, WHEELS, WHEEL_SHA, STACK, save_atomic

from .job_a_run import SETTINGS as JOB_A_SETTINGS, SOURCE as JOB_A_SOURCE, locked, validate_inputs

SETTINGS = dict(JOB_A_SETTINGS, single_pass_use_cache=False, projection_slice=SLICE,
                continuation_tokens=0)
NOTE = 'docs/process/AQUINAS_JOB_A_CHECK_NOTE.md'
SOURCE = JOB_A_SOURCE + tuple('exploratory/aquinas_concept/' + n for n in (
    'job_a_check_backend.py', 'job_a_check_run.py', 'job_a_check_score.py',
    'job_a_check_stage.py')) + (NOTE,)


def approval(binding):
    return f"Approve Aquinas Job A check at {binding['commit']} inputs {binding['inputs_sha256']} binding {sha(encode(binding))}"


def verify(binding, receipt):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
        or receipt.get('approval_words') != approval(binding) or binding['job'] != 'job-a-check'
        or binding['model'] != MODEL or binding['wheels'] != WHEELS or binding['stack'] != STACK
        or binding['settings'] != SETTINGS or binding['wheel_sha256'] != WHEEL_SHA
        or binding['adapter'] is not None):
        raise ValueError('exact approved receipt required')
    require_digest(binding['inputs_sha256'])


def run(binding, receipt, repo, mounted, output, *, load_backend=None):
    verify(binding, receipt)
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if load_backend is None and Path(__file__).resolve() != repo/'exploratory/aquinas_concept/job_a_check_run.py':
        raise ValueError('runner must execute from bound source')
    if (repo/'COMMIT.txt').read_text().strip() != binding['commit']:
        raise ValueError('source commit mismatch')
    if set(binding['source_sha256']) != set(SOURCE) | {INPUT} | set(binding['text_sha256']):
        raise ValueError('source manifest coverage')
    for name, digest in binding['source_sha256'].items():
        path = (repo/name).resolve()
        if not path.is_relative_to(repo):
            raise ValueError('source path escape')
        checked(path, digest)
    inputs = json.loads(checked(repo/INPUT, binding['inputs_sha256']))
    validate_inputs(inputs)
    if {'exploratory/aquinas_concept/'+n: h for n,h in inputs['source_sha256'].items()} != binding['text_sha256']:
        raise ValueError('text binding mismatch')
    if output.exists():
        raise ValueError('existing output: new approval and fresh output required')
    output.mkdir(parents=True, exist_ok=False)
    with locked(output/'run.lock'):
        rows = []
        raw = dict(binding_sha256=sha(encode(binding)), rows=rows, chunked_errors=[], status='started')
        save_atomic(output/'raw.json', raw)
        try:
            if load_backend is None:
                from .job_a_check_backend import backend
                load_backend = backend
            single, chunked = load_backend(mounted, inputs)
            chunked_ok = True
            def measure(kind, section, function):
                values = function(section)
                if (len(values) != len(section['scored_positions']) or
                    any(type(v) not in (int,float) or not math.isfinite(v) or v > 0 for v in values)):
                    raise ValueError('invalid/non-finite surprise')
                rows.append(dict(kind=kind, id=section['id'], positions=section['scored_positions'],
                                 log_probabilities=values))
                save_atomic(output/'raw.json', raw)
            for section in inputs['sections']:
                measure('single', section, single)
                if chunked_ok:
                    try:
                        measure('chunked', section, chunked)
                    except Exception as exc:
                        # Stop this diagnostic path; continue independent single passes.
                        chunked_ok = False
                        raw['chunked_errors'].append(dict(id=section['id'],
                            exception_class=type(exc).__name__, exception_message=str(exc)[:500]))
                        save_atomic(output/'raw.json', raw)
            raw['status'] = 'complete' if chunked_ok else 'single_complete_chunked_stopped'
        except BaseException as exc:
            raw.update(status='stopped', exception_class=type(exc).__name__, exception_message=str(exc)[:500])  # public texts only
            save_atomic(output/'raw.json', raw)
            save_atomic(output/'summary.json', completeness(inputs, rows))
            raise
        save_atomic(output/'raw.json', raw)
        report = completeness(inputs, rows)
        save_atomic(output/'summary.json', report)
        return report
