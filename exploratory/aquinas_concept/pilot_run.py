"""Exact-receipt runner of the two training pilots (design 8.2, amendment 15). Public items only. No automatic resume.

One job: ask the untrained model, train one adapter through `trained_trainer`, ask the adapter. It saves raw replies,
raw surprise, and the training log; `pilot_score` reads them offline. Nothing is decided here.
"""
from contextlib import contextmanager
import json
import math
from pathlib import Path
import signal
import time

from . import agentic, trained_order, trained_score
from .job_a_run import SETTINGS as JOB_A, locked
from .openbook_inputs import checked, encode, sha
from .openbook_run import MODEL, SETTINGS as OPENBOOK, STACK, WHEELS, WHEEL_SHA, save_atomic
from .trained_practice import episodes as practice_cases

HERE = 'exploratory/aquinas_concept/'
FREEZE, ITEMS, INPUTS = HERE + 'trained_freeze_0.json', HERE + 'trained_items_v1.json', HERE + 'job_b_inputs_v1.json'
FREEZE_SHA = '354364412c3f7114f0a274d2b6c3a33358bd07edefbfd5e12ad6eb360bc14536'
NOTE = 'docs/process/AQUINAS_PILOT_RUN_NOTE.md'
SEED, DOSE, TIME_LIMIT = 247050, 200, 37800  # 10.5 hours; Kaggle allows 12
# Steps, and the records, tokens, scored tokens, and longest record of the Freeze 0 table.
PILOTS = dict(a=dict(steps=395, corpus=dict(records=2200, total=558633, scored=140784, longest=674)),
              c=dict(steps=275, corpus=dict(records=2200, total=1268093, scored=308158, longest=728)))
# Design 8.2: the one preset remedy of a failed check, used once, then both pilots run again with new approvals.
# Only stability's is built: it changes the trainer's settings, and nothing else. Transformers' plain 'constant'
# schedule ignores warmup steps, so the 14-step warmup is its 'constant_with_warmup' schedule.
REMEDIES = dict(stability=dict(lr=1e-4, scheduler='constant_with_warmup', warmup=14))
CAP, RECALL_CAP, CONTEXT = OPENBOOK['max_new_tokens'], 256, 15360
SETTINGS = dict({k: JOB_A[k] for k in ('attention', 'memory_fraction', 'quantization', 'double_quant', 'compute_dtype', 'surprise_chunk',
                                       'log_probability_dtype', 'do_sample', 'num_beams', 'use_cache')},
                max_new_tokens=CAP, recall_max_new_tokens=RECALL_CAP, prefill_chunk_size=OPENBOOK['prefill_chunk_size'],
                context_guard=CONTEXT, time_limit_seconds=TIME_LIMIT)
# What each phase asks, in this order. The untrained practice episodes are printed only.
ASKS = dict(a=dict(untrained=('surprise', 'ability'), trained=('surprise', 'ability', 'menu', 'episode', 'recall')),
            c=dict(untrained=('ability', 'practice'), trained=('practice', 'ability', 'menu', 'episode')))


class OutOfTime(BaseException):
    """Not an Exception, so that no library can catch the one alarm and go on."""


def remedies(binding):
    """The remedies this run uses, in the order they were chosen. A first run has none."""
    return binding.get('remedies', [])


def changes(binding):
    """The trainer settings that this run's remedies change."""
    return {k: v for r in remedies(binding) for k, v in REMEDIES[r].items()}


def approval(binding):
    used = ''.join(f' with the {r} remedy' for r in remedies(binding))
    return (f"Approve Aquinas pilot ({binding['pilot']}){used} at {binding['commit']} corpus {binding['corpus_sha256']} "
            f"binding {sha(encode(binding))}")


def verify(binding, receipt):
    kind = binding['pilot']
    if (receipt.get('approved') is not True or receipt.get('binding') != binding or receipt.get('approval_words') != approval(binding)
            or binding['job'] != 'training-pilot' or kind not in PILOTS or binding['plan'] != PILOTS[kind] or binding['seed'] != SEED
            or binding['dose'] != DOSE or binding['model'] != MODEL or binding['wheels'] != WHEELS or binding['stack'] != STACK
            or binding['settings'] != SETTINGS or binding['wheel_sha256'] != WHEEL_SHA or binding['freeze_sha256'] != FREEZE_SHA
            or not isinstance(remedies(binding), list) or len(set(remedies(binding))) != len(remedies(binding))
            or any(r not in REMEDIES for r in remedies(binding)) or ('remedies' in binding and not remedies(binding))):
        raise ValueError('exact approved receipt required')


def check_freeze(repo, binding):
    """The staged code, the corpus, and the training order are the ones that Freeze 0 binds."""
    frozen = json.loads(checked(repo / FREEZE, FREEZE_SHA))
    kind, bound = binding['pilot'], binding['source_sha256']
    for name, digest in {**frozen['code_sha256'], **frozen['items_sha256']}.items():
        if name in bound and bound[name] != digest:
            raise ValueError('a staged file is not the frozen one: ' + name)
    order = sha(json.dumps(trained_order.order(kind, SEED, DOSE)).encode())
    if frozen['corpora_sha256'][f'{kind}.jsonl'] != binding['corpus_sha256'] or frozen['order_sha256'][f'{kind}-{SEED}-{DOSE}'] != order:
        raise ValueError('the corpus or the training order is not the frozen one')
    return frozen


def questions(repo, kind):
    """kind of question -> its public items."""
    items, inputs = (json.loads((repo / n).read_bytes()) for n in (ITEMS, INPUTS))
    out = dict(ability=items['ability'], menu=items['menus'], episode=items['episodes'], practice=practice_cases(heldout=True),
               surprise=[h for h in inputs['held'] if h['arm'] == 'a'], recall=[p for p in inputs['prompts'] if p['id'].startswith('recall-packet-')])
    if {k: len(v) for k, v in out.items()} != dict(ability=100, menu=100, episode=100, practice=40, surprise=96, recall=480):
        raise ValueError('item roster invalid')
    return out


def ask(phase, kinds, items, encode_chat, reply, surprise, keep):
    """Ask one loaded model every item of `kinds`. keep(row) saves each finished item."""
    def generate(messages, cap=CAP):
        ids = encode_chat(messages)
        if len(ids) + cap > CONTEXT:
            raise ValueError('context guard')
        return reply(ids, cap)

    for kind in kinds:
        for item in items[kind]:
            row = dict(phase=phase, kind=kind)
            if kind == 'surprise':
                places = sorted(item['scored'] + item['labels'])
                values = surprise(dict(tokens=item['tokens'], scored_positions=places))
                if len(values) != len(places) or any(type(v) not in (int, float) or not math.isfinite(v) or v > 0 for v in values):
                    raise ValueError('invalid surprise')
                row.update(id=item['id'], positions=places, log_probabilities=values)
            elif kind == 'episode':
                def turn(messages):
                    raw, count, eos = generate(messages)
                    return dict(raw=raw, tokens=count, eos=eos)
                state = agentic.episode(item['unit'], item['member'], item['case'], turn)
                row.update(pair=item['pair'], member=item['member'], replies=state['replies'])
            elif kind == 'practice':
                turns = []

                def play(messages):
                    raw, count, eos = generate(list(messages))
                    turns.append(dict(raw=raw, generated_tokens=count, eos=eos))
                    return raw
                trained_score.practice_episode(item, play)
                row.update(id=item['id'], replies=turns)
            else:
                raw, count, eos = (reply(item['tokens'], RECALL_CAP) if kind == 'recall'
                                   else generate([dict(role='user', content=item['user'])]))
                row.update(id=item['id'], raw=raw, generated_tokens=count, eos=eos)
            keep(row)


@contextmanager
def alarm(seconds):
    """Stop the job at the limit, even inside one long model call. (Windows, used only for rehearsals, has no such signal.)"""
    ends = time.monotonic() + seconds

    def stop(*_):
        raise OutOfTime('time limit reached')

    def check():
        if time.monotonic() >= ends:
            stop()
    if not hasattr(signal, 'SIGALRM'):
        yield check
        return
    previous = signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield check
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def run(binding, receipt, repo, mounted, output, *, load_backend=None, limit=TIME_LIMIT):
    verify(binding, receipt)
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if load_backend is None and Path(__file__).resolve() != repo / HERE / 'pilot_run.py':
        raise ValueError('runner must execute from bound source')
    if (repo / 'COMMIT.txt').read_text().strip() != binding['commit']:
        raise ValueError('source commit mismatch')
    for name, digest in binding['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo):
            raise ValueError('source path escape')
        checked(path, digest)
    kind = binding['pilot']
    frozen = check_freeze(repo, binding)
    rows = [json.loads(line) for line in checked(mounted(binding['corpus_dataset'], f'{kind}.jsonl'), binding['corpus_sha256']).splitlines()]
    items = questions(repo, kind)
    output.mkdir(parents=True, exist_ok=False)  # a relaunch needs a new approval and a fresh output
    started = time.monotonic()
    report = dict(pilot=kind, binding_sha256=sha(encode(binding)), remedies=remedies(binding), status='started', phase='setup', seconds={})

    def phase(name):
        report['seconds'][report['phase']] = time.monotonic() - started
        report['phase'] = name
        save_atomic(output / 'report.json', report)
        print(json.dumps(dict(phase=name, seconds=round(time.monotonic() - started))), flush=True)

    with locked(output / 'run.lock'), (output / 'rows.jsonl').open('a', encoding='utf-8') as answers, \
            (output / 'training_events.jsonl').open('a', encoding='utf-8') as events:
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
                save, retain = line(answers), line(events)

                def keep(row):
                    save(row)
                    check()
                backend = load_backend(mounted, frozen['tokenizer_sha256'], retain, check)
                report['corpus'] = backend.measure(rows)
                if report['corpus'] != binding['plan']['corpus']:
                    raise ValueError('the corpus does not have the frozen token counts')
                asked = lambda name: lambda reply, surprise: ask(name, ASKS[kind][name], items, backend.encode, reply, surprise, keep)
                phase('untrained')
                backend.evaluate(None, asked('untrained'))
                phase('training')
                report['training'] = backend.train(rows, kind, SEED, output, DOSE, changes(binding))
                if report['training']['steps'] != binding['plan']['steps'] or not (output / 'adapter/adapter_model.safetensors').is_file():
                    raise ValueError('training did not give the planned final adapter')
                phase('trained')
                backend.evaluate(output / 'adapter', asked('trained'))
                phase('finished')
            report['status'] = 'complete'
        except BaseException as exc:
            report.update(status='stopped', exception_class=type(exc).__name__, exception_message=str(exc)[:500])
            raise
        finally:
            report['seconds']['total'] = time.monotonic() - started
            report['adapter_sha256'] = {p.name: sha(p.read_bytes()) for p in sorted((output / 'adapter').glob('*')) if p.is_file()}
            save_atomic(output / 'report.json', report)
    return {k: report[k] for k in ('pilot', 'status', 'phase', 'seconds')}
