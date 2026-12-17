"""Receipt-gated offline runner for the Summa Virtue adapter smoke test. No retry, resume, or overwrite path.

Importing this module loads no model. It runs only from a staged, hash-bound copy with an approved receipt.
"""
import os
from pathlib import Path
import time

from exploratory.aquinas_concept.agentic import episode
from exploratory.aquinas_concept.agentic_run import SOURCE as GATE_SOURCE, Deadline, append_record, job_deadline
from exploratory.aquinas_concept.openbook_inputs import encode, sha

from .analysis import refusal, report
from .artifacts import PINS
from .backend import STACK, Backend
from .design import (CASES, DEV_PATH, HERE, SETTINGS, WORK_LIMIT_SECONDS, case_lookup, dev_queue, evaluation_queue,
                     frozen_choices, load_inputs)

JOB = 'summa-virtue-adapter-smoke'
SOURCE = tuple(sorted({*GATE_SOURCE, 'exploratory/aquinas_concept/agentic_choice.py', DEV_PATH,
                       *(ref['path'] for ref in CASES.values()),
                       *(HERE + name for name in ('design.py', 'analysis.py', 'artifacts.py', 'backend.py', 'run.py',
                                                  'pins.json'))}))


class ContextGuard(RuntimeError):
    """One episode's history no longer fits. It ends that episode, as unreadable, in either arm."""


def approval(binding):
    return f"Approve Summa Virtue adapter smoke test at {binding['commit']} binding {sha(encode(binding))}"


def verify(binding, receipt):
    """Refuse anything but Chris's exact words over this exact binding and the choices fixed in design.py."""
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval(binding)
            or binding.get('job') != JOB or binding.get('choices') != frozen_choices()
            or binding.get('pins') != PINS or binding.get('stack') != STACK
            or binding.get('dev_sha256') != binding.get('source_sha256', {}).get(DEV_PATH)
            or set(binding.get('source_sha256', {})) != set(SOURCE)):
        raise ValueError('exact approved receipt required')


def check_source(binding, repo, scripted):
    if not scripted and Path(__file__).resolve() != repo / (HERE + 'run.py'):
        raise ValueError('runner must execute from bound source')
    if (repo / 'COMMIT.txt').read_text().strip() != binding['commit']:
        raise ValueError('commit mismatch')
    for name, digest in binding['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo) or sha(path.read_bytes()) != digest:
            raise ValueError('source mismatch')


def run(binding, receipt, repo, mounted, output, *, load_backend=None):
    start = time.monotonic()
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_DATASETS_OFFLINE='1', CUDA_VISIBLE_DEVICES='0')
    verify(binding, receipt)  # before any folder, import, or weight
    repo = Path(repo).resolve()
    check_source(binding, repo, load_backend is not None)
    units, dev = load_inputs(repo, binding['dev_sha256'])
    lookup = case_lookup(units, dev)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)  # one launch, one folder
    journal_path = output / 'journal.jsonl'
    deadline = Deadline()
    try:
        with journal_path.open('xb') as journal:
            def log(event):
                append_record(journal, event, deadline)
            log(dict(event='binding', binding=binding, receipt=receipt))
            try:
                with job_deadline(max(1, int(WORK_LIMIT_SECONDS - (time.monotonic() - start))), deadline):
                    play(dev, units, lookup, log, journal_path, repo, mounted, binding,
                         load_backend or Backend)
                log(dict(event='complete', seconds=round(time.monotonic() - start, 1)))
            except BaseException as exc:
                log(dict(event='error', exception=type(exc).__name__, message=str(exc)[:500]))
                raise
    finally:
        # The alarm is off and the journal is closed. The report is a replay of it, whole or partial.
        # If the replay itself refuses the journal, the journal stays as it is and the report says only that.
        try:
            result = report(journal_path, repo)
        except Exception as exc:
            (output / 'report.json').write_bytes(encode(refusal(journal_path, exc)))
            raise
        (output / 'report.json').write_bytes(encode(result))
    return result


def play(dev, units, lookup, log, journal_path, repo, mounted, binding, load_backend):
    folders = [mounted(binding['weights'][part], name).parent
               for part, name in (('base', 'model.safetensors'), ('adapter', 'adapter_model.safetensors'))]
    backend = load_backend(*folders, log)
    before = backend.check()
    log(dict(event='arm_check', when='before', result=before))
    layers = dict(control=0, treatment=before['adapter_layers'])

    def take(arm, unit, pair, member):
        identity = dict(stage='development' if unit == 'DEV' else 'evaluation',
                        arm=arm, unit=unit, pair=pair, member=member)

        def generate(messages):
            began = time.monotonic()
            ids, prompt_sha = backend.encode(messages)
            if len(ids) + SETTINGS['max_new_tokens'] > SETTINGS['context']:
                raise ContextGuard(str(len(ids)))
            reply = backend.infer(arm, ids, SETTINGS['max_new_tokens'])
            return dict(reply, input_tokens=len(ids), prompt_sha256=prompt_sha,
                        seconds=round(time.monotonic() - began, 3))

        def save(event):
            log(dict(event, **identity))  # saved first, so a reply from a wrong arm state is kept as evidence
            if event['event'] == 'reply' and event['adapter_layers_active'] != layers[arm]:
                raise ValueError('wrong arm state during generation')
        try:
            episode(unit, member, lookup[unit, pair, member], generate, save)
        except ContextGuard as exc:
            log(dict(event='context_guard', input_tokens=int(str(exc)), **identity))

    for item in dev_queue(dev):
        take(*item)
    gate = report(journal_path, repo)['development']  # read back from the saved file, not from memory
    log(dict(event='development_gate', result=gate))
    if gate['passed']:
        for item in evaluation_queue(units):
            take(*item)
    after = backend.check()  # also after a development stop: that is a result too
    log(dict(event='arm_check', when='after', result=after))
    if after != before:
        raise ValueError('the two model copies changed during the job')
    log(dict(event='memory', memory=backend.memory()))
