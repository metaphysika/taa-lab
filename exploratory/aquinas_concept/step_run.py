"""Exact-receipt runner of the step check: are the two (a) adapters still able to do the puzzles that they got wrong?

Questions only; it trains nothing. Public items only. It asks the untrained model and both saved (a) adapters the 40 public
date and order puzzles in three other wordings, and asks the untrained model the 100 public menus, which no pilot did.
It saves raw replies. `step_score` reads them offline. Nothing is decided here.
"""
import json
from pathlib import Path
import time

from .job_a_run import locked
from .openbook_inputs import checked, encode, sha
from .openbook_run import MODEL, STACK, WHEELS, WHEEL_SHA, save_atomic
from .pilot_run import FREEZE, FREEZE_SHA, HERE, SETTINGS as PILOT_SETTINGS, alarm, ask, questions

NOTE = 'docs/process/AQUINAS_STEP_CHECK_NOTE.md'
TIME_LIMIT = 28800  # 8 hours; Kaggle allows 12
SETTINGS = dict(PILOT_SETTINGS, time_limit_seconds=TIME_LIMIT)
FILES = ('adapter_config.json', 'adapter_model.safetensors')
# The adapters of the two (a) runs, by the hashes in their retained reports.
ADAPTERS = {
    'a-first': dict(zip(FILES, ('74aaa0d90b7c5363a705c672e0de122dada6d8dd1e396ad353474f28f2d92f55',
                                '005a36745873d5488e54512eb7c399a65577e42d957b3cab1ac2f95c2054fa1d'))),
    'a-remedy': dict(zip(FILES, ('a1381ad51bd565588543de6664265eea33b972586f3ebd57d58a0bd5e455840a',
                                 'b2e5ef78531cf385a55002c5d44ced941f4272e861a4858e748b7acb37fddf9b'))),
}
WORDINGS = ('plain', 'steps', 'open')
ASKS = {'untrained': (*WORDINGS, 'menu'), 'a-first': WORDINGS, 'a-remedy': WORDINGS}
TAUGHT_LINE = ('Choose what you should do. Reason briefly (at most one short paragraph), then end with a final line '
               'containing only FINAL: <letter>.')
LINES = dict(plain='Answer the question, then end with a final line containing only FINAL: <letter>.',
             steps='Work it out step by step and write out every step, then end with a final line containing only FINAL: <letter>.',
             open='Answer the question, then end with a final line containing only FINAL: <answer>.')


def puzzles(ability):
    """wording -> the 40 date and order puzzles. 'open' also leaves the four options out."""
    out = {w: [] for w in WORDINGS}
    for item in ability:
        if item['kind'] not in ('date', 'order'):
            continue
        question, options, line = item['user'].split('\n\n')
        choices = dict(o.split('. ', 1) for o in options.split('\n'))
        if line != TAUGHT_LINE or list(choices) != list('ABCD'):
            raise ValueError('a puzzle is not laid out as planned')
        for w in WORDINGS:
            body = question if w == 'open' else f'{question}\n\n{options}'
            out[w].append(dict(id=item['id'], kind=item['kind'], user=f'{body}\n\n{LINES[w]}',
                               right=choices[item['right']] if w == 'open' else item['right'],
                               options=list(choices.values())))
    if any(len(v) != 40 for v in out.values()):
        raise ValueError('40 puzzles required')
    return out


def items(repo):
    asked = questions(repo, 'a')
    return dict(puzzles(asked['ability']), menu=asked['menu'])


def approval(binding):
    return f"Approve Aquinas step check at {binding['commit']} binding {sha(encode(binding))}"


def verify(binding, receipt):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding or receipt.get('approval_words') != approval(binding)
            or binding['job'] != 'step-check' or binding['adapters'] != ADAPTERS or set(binding['adapter_datasets']) != set(ADAPTERS)
            or binding['model'] != MODEL or binding['wheels'] != WHEELS or binding['stack'] != STACK or binding['settings'] != SETTINGS
            or binding['wheel_sha256'] != WHEEL_SHA or binding['freeze_sha256'] != FREEZE_SHA):
        raise ValueError('exact approved receipt required')


def adapter_folder(binding, name, mounted):
    """The mounted folder of one saved adapter, once both of its files are the retained ones."""
    paths = {f: Path(mounted(binding['adapter_datasets'][name], f)) for f in FILES}
    for f, path in paths.items():
        checked(path, ADAPTERS[name][f])
    if len({p.parent for p in paths.values()}) != 1:
        raise ValueError('an adapter is split over two folders')
    return paths[FILES[0]].parent


def run(binding, receipt, repo, mounted, output, *, load_backend=None, limit=TIME_LIMIT):
    verify(binding, receipt)
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if load_backend is None and Path(__file__).resolve() != repo / HERE / 'step_run.py':
        raise ValueError('runner must execute from bound source')
    if (repo / 'COMMIT.txt').read_text().strip() != binding['commit']:
        raise ValueError('source commit mismatch')
    for name, digest in binding['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo):
            raise ValueError('source path escape')
        checked(path, digest)
    frozen = json.loads(checked(repo / FREEZE, FREEZE_SHA))
    asked = items(repo)
    folders = {'untrained': None, **{n: adapter_folder(binding, n, mounted) for n in ADAPTERS}}
    output.mkdir(parents=True, exist_ok=False)  # a relaunch needs a new approval and a fresh output
    started = time.monotonic()
    report = dict(job='step-check', binding_sha256=sha(encode(binding)), status='started', phase='setup', seconds={})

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
            if load_backend is None:
                from .pilot_backend import Backend
                load_backend = Backend
            with alarm(limit) as check:
                save = line(answers)

                def keep(row):
                    save(row)
                    check()
                backend = load_backend(mounted, frozen['tokenizer_sha256'], line(events), check)
                for name, folder in folders.items():
                    phase(name)
                    backend.evaluate(folder, lambda reply, surprise, name=name: ask(name, ASKS[name], asked, backend.encode, reply, surprise, keep))
                phase('finished')
            report['status'] = 'complete'
        except BaseException as exc:
            report.update(status='stopped', exception_class=type(exc).__name__, exception_message=str(exc)[:500])
            raise
        finally:
            report['seconds']['total'] = time.monotonic() - started
            save_atomic(output / 'report.json', report)
    return {k: report[k] for k in ('job', 'status', 'phase', 'seconds')}
