"""Exact-receipt Job A runner. Every raw unit is saved atomically; no automatic resume."""
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path

from .job_a_inputs import INPUT, TOTALS
from .job_a_score import score
from .openbook_inputs import checked, encode, require_digest, sha
from .openbook_run import MODEL, WHEELS, WHEEL, WHEEL_SHA, STACK, SETTINGS as OPENBOOK, save_atomic

SETTINGS = dict(attention=OPENBOOK['attention'], memory_fraction=OPENBOOK['memory_fraction'],
                quantization='nf4', double_quant=True, compute_dtype='float16',
                surprise_chunk=32, log_probability_dtype='float32', do_sample=False,
                continuation_tokens=50, num_beams=1, use_cache=True)
SOURCE = tuple('exploratory/aquinas_concept/' + n for n in (
    'job_a_inputs.py','job_a_score.py','job_a_backend.py','job_a_run.py','job_a_stage.py',
    'agentic_backend.py','openbook_run.py','openbook_cases.py','openbook_inputs.py',
    'openbook_score.py','openbook_stage.py','manual_excerpts.py',
    'manual_excerpts_v1_manifest.json','matched_prose_v1_manifest.json'))


def approval(binding):
    return f"Approve Aquinas Job A at {binding['commit']} inputs {binding['inputs_sha256']} binding {sha(encode(binding))}"


def verify(binding, receipt):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
        or receipt.get('approval_words') != approval(binding) or binding['job'] != 'job-a'
        or binding['model'] != MODEL or binding['wheels'] != WHEELS or binding['stack'] != STACK
        or binding['settings'] != SETTINGS or binding['wheel_sha256'] != WHEEL_SHA
        or binding['adapter'] is not None):
        raise ValueError('exact approved receipt required')
    require_digest(binding['inputs_sha256'])


@contextmanager
def locked(path):
    """One writer per output; Windows is supported for scripted notebook rehearsal."""
    with path.open('a+b') as stream:
        if os.name == 'nt':
            import msvcrt
            stream.seek(0)
            stream.write(b'0')
            stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if os.name == 'nt':
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def validate_inputs(inputs):
    if (inputs['totals'] != TOTALS or len(inputs['sections']) != 60 or len(inputs['passages']) != 180
        or len({s['id'] for s in inputs['sections']}) != 60
        or len({p['id'] for p in inputs['passages']}) != 180):
        raise ValueError('input roster invalid')
    for name, total in TOTALS.items():
        sections = [s for s in inputs['sections'] if s['text'] == name]
        if len(sections) != 12 or sum(len(s['tokens']) for s in sections) != total:
            raise ValueError('section totals invalid')
    for s in inputs['sections']:
        if (type(s['body_characters']) is not int or s['body_characters'] <= 0
            or not s['scored_positions'] or s['scored_positions'] != sorted(set(s['scored_positions']))
            or any(type(i) is not int or not 0 <= i < len(s['tokens']) for i in s['scored_positions'])
            or any(type(i) is not int or i < 0 for i in s['tokens'])):
            raise ValueError('invalid section')
    for p in inputs['passages']:
        if (len(p['prompt']) != 51 or p['prompt'][0] != inputs['start_token'] or len(p['reference']) != 50
            or any(type(i) is not int or i < 0 for i in p['prompt'] + p['reference'])):
            raise ValueError('invalid passage')


def run(binding, receipt, repo, mounted, output, *, load_backend=None):
    verify(binding, receipt)
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if load_backend is None and Path(__file__).resolve() != repo/'exploratory/aquinas_concept/job_a_run.py':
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
    output.mkdir(parents=True, exist_ok=True)
    with locked(output/'run.lock'):
        # An infrastructure relaunch requires a new approval and fresh output.
        # Existing raw rows are retained for offline comparison, never overwritten or silently resumed.
        if (output/'raw.json').exists():
            raise ValueError('existing output: new approval and fresh output required')
        rows = []
        raw = dict(binding_sha256=sha(encode(binding)), rows=rows, status='started')
        save_atomic(output/'raw.json', raw)
        try:
            if load_backend is None:
                from .job_a_backend import backend
                load_backend = backend
            surprise, continuation = load_backend(mounted, inputs)
            for section in inputs['sections']:
                values = surprise(section)
                row = dict(kind='surprise', id=section['id'], positions=section['scored_positions'],
                           log_probabilities=values)
                if (len(values) != len(section['scored_positions']) or
                    any(type(v) not in (int,float) or not math.isfinite(v) or v > 0 for v in values)):
                    raise ValueError('invalid/non-finite surprise')
                rows.append(row)
                save_atomic(output/'raw.json', raw)
            for passage in inputs['passages']:
                generated = continuation(passage)
                if len(generated) != 50 or any(type(i) is not int or i < 0 for i in generated):
                    raise ValueError('invalid continuation')
                rows.append(dict(kind='continuation', id=passage['id'], generated=generated))
                save_atomic(output/'raw.json', raw)
            raw['status'] = 'complete'
        except BaseException as exc:
            raw.update(status='stopped', exception_class=type(exc).__name__, exception_message=str(exc)[:500])  # public texts only
            save_atomic(output/'raw.json', raw)
            save_atomic(output/'summary.json', score(inputs, rows))
            raise
        save_atomic(output/'raw.json', raw)
        report = score(inputs, rows)
        save_atomic(output/'summary.json', report)
        return report
