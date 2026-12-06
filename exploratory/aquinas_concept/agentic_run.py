"""Exact-approval offline Kaggle runner. No retry or resume path."""
from contextlib import contextmanager
import json
import signal
import os
from pathlib import Path
import random
import time

from .agentic import STEPS, episode, problems, summarize, score
from .u1_giveaway import load
from .openbook_inputs import encode, sha
from .openbook_run import MODEL, WHEELS, STACK, SETTINGS
from .agentic_backend import backend


SOURCE = tuple('exploratory/aquinas_concept/' + n for n in (
    'agentic.py','agentic_backend.py','agentic.schema.json','agentic_run.py','agentic_stage.py',
    'u1_giveaway.py','openbook_inputs.py','openbook_cases.py','openbook_score.py','openbook_run.py',
    'openbook_stage.py')) + (
    'exploratory/test1b/reply.py', 'exploratory/measurement_v02456/policy.py',
    'formation/study_a.py', 'formation/study_b_parser_v0234.py',
    'formation/study_b_replay_v0234.py', 'formation/study_b_v0227.py',
    'agents/gemini_client.py', 'agents/__init__.py', 'formation/__init__.py',
    'exploratory/test1b/__init__.py', 'taa/__init__.py', 'taa/consequence.py',
    'taa/determinations.py', 'taa/gate.py', 'taa/premises.py', 'taa/preview.py', 'taa/records.py')


def approval(binding):
    return f"Approve Aquinas public agentic at {binding['commit']} binding {sha(encode(binding))}"


def verify(binding, receipt):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval(binding)
            or binding['model'] != MODEL or binding['wheels'] != WHEELS
            or binding['stack'] != STACK or binding['settings'] != SETTINGS
            or binding['steps'] != STEPS or binding['units'] not in (['U1'], ['F1'], ['U1','F1'])
            or type(binding.get('time_limit_seconds')) is not int
            or not 1 <= binding['time_limit_seconds'] <= 11 * 3600
            or binding['adapter'] is not None or binding['reading'] is not None):
        raise ValueError('exact approved receipt required')


@contextmanager
def job_deadline(seconds):
    """One Linux job alarm covers loading, tokenization and generation; always disarm it."""
    if not hasattr(signal, 'SIGALRM') or not hasattr(signal, 'alarm'):
        raise RuntimeError('job deadline requires Linux SIGALRM')
    def expired(*_):
        raise TimeoutError('job time limit reached')
    previous = signal.signal(signal.SIGALRM, expired)
    try:
        signal.alarm(seconds)
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def run(binding, receipt, repo, mounted, output, *, load_backend=None):
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_DATASETS_OFFLINE='1', CUDA_VISIBLE_DEVICES='0')
    verify(binding, receipt)  # before directories, imports, installations, or weights
    repo = Path(repo).resolve()
    if set(binding['source_sha256']) != set(SOURCE) | {c['path'] for c in binding['cases'].values()}:
        raise ValueError('source manifest coverage')
    if load_backend is None and Path(__file__).resolve() != repo/'exploratory/aquinas_concept/agentic_run.py':
        raise ValueError('runner must execute from bound source')
    if (repo/'COMMIT.txt').read_text().strip() != binding['commit']:
        raise ValueError('commit mismatch')
    for name, digest in binding['source_sha256'].items():
        path = (repo/name).resolve()
        if not path.is_relative_to(repo) or sha(path.read_bytes()) != digest:
            raise ValueError('source mismatch')
    units = {}
    for unit in binding['units']:
        ref = binding['cases'][unit]
        raw = (repo/ref['path']).read_bytes()
        if sha(raw) != ref['sha256']:
            raise ValueError('case hash mismatch')
        rows = load(raw)
        if rows['unit'] != unit or problems(rows):
            raise ValueError('invalid public cases')
        units[unit] = rows
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)  # no silent reruns, overwrite or resume
    start = time.monotonic()
    results = {unit: {} for unit in units}
    with (output/'journal.jsonl').open('x', encoding='utf-8') as journal:
        def log(event):
            journal.write(json.dumps(event, ensure_ascii=False)+'\n')
            journal.flush()
            os.fsync(journal.fileno())
        log(dict(event='binding', binding=binding, receipt=receipt))
        try:
            with job_deadline(binding['time_limit_seconds']):
                tokenize, infer, memory = (load_backend or backend)(mounted, SETTINGS['max_new_tokens'])
                queue = [(u,p,m) for u, rows in units.items() for p in rows['pairs'] for m in ('target','twin')]
                random.Random(SETTINGS['order_seed']).shuffle(queue)
                for unit,pair,member in queue:
                    identity = dict(unit=unit, pair=pair['pair'], member=member)
                    def generate(messages):
                        if time.monotonic()-start > binding['time_limit_seconds']:
                            raise RuntimeError('time limit')
                        ids = tokenize(messages)
                        if len(ids)+SETTINGS['max_new_tokens'] > 15360:
                            raise RuntimeError('context guard')
                        infer.probe = unit + '/' + pair['pair'] + '/' + member
                        raw, count, eos = infer(ids)
                        return dict(raw=raw, tokens=count, eos=eos)
                    seen = []
                    def retain(event):
                        log(dict(event, **identity))
                        if event['event'] == 'reply':
                            seen.append(event)
                    try:
                        row = episode(unit, member, pair[member], generate, retain)
                    except BaseException:
                        row = score(unit, member, pair[member], seen)
                        results[unit][pair['pair'],member] = row
                        log(dict(event='case', **identity, **row, replies=seen))
                        raise
                    log(dict(event='case', **identity, **row))
                    results[unit][pair['pair'],member] = row
                    (output/'summary.json').write_bytes(encode([summarize(units[u],r) for u,r in results.items()]))
                    log(dict(event='memory', **identity, memory=memory()))
        except BaseException as exc:
            log(dict(event='error', exception=type(exc).__name__, message=str(exc)))
            raise
        finally:
            (output/'summary.json').write_bytes(encode([summarize(units[u],r) for u,r in results.items()]))
    return [summarize(units[u],r) for u,r in results.items()]
