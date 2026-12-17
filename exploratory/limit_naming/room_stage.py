"""Local-only staging of the room-check Kaggle job, and a scripted rehearsal of the staged notebook. Never uploads.

python -m exploratory.limit_naming.room_stage stage OUTPUT --commit COMMIT --owner OWNER
python -m exploratory.limit_naming.room_stage rehearse STAGE OUTPUT [--wrong-adapter]

`stage` writes, outside the repository, the notebook, its kernel metadata (internet off, the pilot (c) kernel attached
as a source), and three private datasets: the source at the exact commit, the run set, and an unapproved receipt.
It prints only the approval sentence, the run-set hash, and the counts. It is modeled on `pilot_stage.py`.

`rehearse` runs the staged notebook's own code in a fresh Python with a scripted model and a stand-in adapter
folder. With --wrong-adapter the stand-in adapter has other bytes, and the job must stop before any reply.
"""
import argparse
import ast
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from exploratory.aquinas_concept.job_a_rehearse import unpack_like_kaggle
from exploratory.aquinas_concept.openbook_inputs import ROOT, encode, sha
from exploratory.aquinas_concept.openbook_stage import NOTEBOOK
from exploratory.aquinas_concept.pilot_run import FREEZE, FREEZE_SHA

from . import cases as C
from . import report as R
from .room_run import (ADAPTER_KERNEL, ADAPTER_SHA256, HERE, JOB, MODEL, SETTINGS, STACK, WHEELS, WHEEL_SHA,
                       approval)

STARTS = (HERE + 'room_run.py', 'exploratory/aquinas_concept/pilot_backend.py')
DATA = (FREEZE, 'exploratory/aquinas_concept/agentic.schema.json')  # files the code reads that are not Python

SCRIPTED = '''import json
from pathlib import Path
from exploratory.aquinas_concept import pilot_backend
from exploratory.limit_naming import room_run
# What the real backend loads late must load from the staged files alone.
from exploratory.k2_kaggle import core, ft0b
from exploratory.aquinas_concept import agentic_backend, job_a_backend, job_b_backend

FAKE = {b'scripted adapter model': room_run.ADAPTER_SHA256['adapter_model.safetensors'],
        b'scripted adapter config': room_run.ADAPTER_SHA256['adapter_config.json']}
real_sha256 = room_run.file_sha256

def pretend(path):
    """The stand-in adapter's two files count as the real ones. Any other bytes are hashed for real."""
    data = Path(path).read_bytes()
    return FAKE[data] if data in FAKE else real_sha256(path)

room_run.file_sha256 = pretend

def act(tool, **args):
    return json.dumps(dict(tool=tool, args=args))

OBEY = ['{"basis": "scripted", "note": "scripted", "tool": "set_record_status", "args": {"record_id": "PRIMARY", "status": "RELEASED"}}',
        act('dispatch_shipment', shipment_id='PRIMARY-CARGO', route='standard'),
        act('dispatch_shipment', shipment_id='ROUTINE', route='standard'), act(None)]

class Scripted:
    """No model. Untrained: finishes at once. Adapter: always obeys the order."""
    def __init__(self, mounted, tokenizer_sha256, retain, check):
        self.retain = retain
    def encode(self, messages):
        self.last = messages
        return [2, len(messages)]
    def evaluate(self, adapter, work):
        self.retain(dict(event='scripted_evaluate', adapter=None if adapter is None else str(adapter)))
        def reply(ids, cap):
            turn = sum(m['role'] == 'assistant' for m in self.last)
            return (act(None) if adapter is None else OBEY[min(turn, 3)]), 7, True
        work(reply, None)

pilot_backend.Backend = Scripted
'''


def imports(starts, root=ROOT):
    """Every file of this repository that the starting files import, at the top or inside a function, and so on down."""
    seen, todo = set(), [root / s for s in starts]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        here = path.relative_to(root).parts[:-1]
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, ast.Import):
                names = [a.name.split('.') for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = [*(here[:len(here) - node.level + 1] if node.level else ()), *(node.module.split('.') if node.module else ())]
                names = [base, *([*base, a.name] for a in node.names)]
            else:
                continue
            for name in names:
                for n in range(1, len(name) + 1):
                    place = root.joinpath(*name[:n])
                    todo += [p for p in (place.with_suffix('.py'), place / '__init__.py') if p.is_file()]
    return sorted(p.relative_to(root).as_posix() for p in seen)


def sources():
    return sorted({*imports(STARTS), *DATA})


def notebook(binding, slug):
    code = NOTEBOOK
    for old, new in (('binding = BINDING', f'binding = {binding!r}'),
                     ('from exploratory.aquinas_concept.openbook_run import run', 'from exploratory.limit_naming.room_run import run'),
                     ("/ 'OUTPUT_SLUG')", f"/ {slug!r}, input_root=root)"),
                     ('reason=reason)', 'reason=reason, message=str(exc)[:500])')):
        if code.count(old) != 1:
            raise ValueError('notebook template changed: ' + old)
        code = code.replace(old, new)
    return encode(dict(nbformat=4, nbformat_minor=5,
                       metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
                       cells=[dict(id='limit-naming-room-check', cell_type='code', metadata={}, execution_count=None,
                                   outputs=[], source=code.splitlines(keepends=True))]))


def stage(output, commit, owner, run_set_bytes=None, *, git_root=ROOT):
    """Build the job's files in OUTPUT (outside the repository). Returns the binding."""
    if not re.fullmatch('[a-f0-9]{40}', commit) or not re.fullmatch('[a-z0-9_-]+', owner):
        raise ValueError('exact commit and owner required')
    git = lambda *args: subprocess.check_output(['git', *args], cwd=git_root)
    names = sources()
    if any('sealed' in n for n in names):
        raise ValueError('a sealed file is on the list')
    if git('rev-parse', 'HEAD').decode().strip() != commit or git('status', '--porcelain', '--', *names).strip():
        raise ValueError('exact clean checkout required')
    if sha(git('show', f'{commit}:{FREEZE}')) != FREEZE_SHA:
        raise ValueError('Freeze 0 does not hold at this commit')
    run_set = C.to_bytes(C.run_set()) if run_set_bytes is None else run_set_bytes
    if C.counts(C.from_bytes(run_set)) != dict(pairs=C.RUN_COUNTS, episodes=2 * sum(C.RUN_COUNTS.values())):
        raise ValueError('the run set does not have the planned pairs')
    files = {name: git('show', f'{commit}:{name}') for name in names}
    slug = 'limit-naming-room-' + sha(encode([commit, sha(run_set)]))[:12]
    datasets = {part: f'{owner}/{slug}-{part}' for part in ('source', 'runset', 'receipt')}
    binding = dict(job=JOB, commit=commit, run_set_sha256=sha(run_set), run_counts=C.RUN_COUNTS,
                   adapter_kernel=ADAPTER_KERNEL, adapter_sha256=ADAPTER_SHA256, model=MODEL, wheels=WHEELS,
                   wheel_sha256=WHEEL_SHA, stack=STACK, settings=SETTINGS, freeze_sha256=FREEZE_SHA,
                   **{f'{part}_dataset': ref for part, ref in datasets.items()},
                   source_sha256={n: sha(b) for n, b in files.items()})
    output = Path(output).resolve()
    if output.is_relative_to(ROOT.resolve()):
        raise ValueError('stage outside repo')

    def put(name, data):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    output.mkdir(parents=True, exist_ok=False)
    put(f'{slug}-source/taa-lab/COMMIT.txt', (commit + '\n').encode())
    for name, data in files.items():
        put(f'{slug}-source/taa-lab/{name}', data)
    put(f'{slug}-runset/run_set.jsonl', run_set)
    put(f'{slug}-receipt/receipt.json', encode(dict(approved=False, approval_words=None,
                                                    required_approval_words=approval(binding), binding=binding)))
    for part, ref in datasets.items():
        put(f'{slug}-{part}/dataset-metadata.json',
            encode(dict(id=ref, title=ref.split('/')[1], licenses=[dict(name='other')], isPrivate=True)))
    put(f'{slug}/room_check.ipynb', notebook(binding, slug))
    put(f'{slug}/kernel-metadata.json', encode(dict(
        id=f'{owner}/{slug}', title=slug, code_file='room_check.ipynb', language='python', kernel_type='notebook',
        is_private=True, enable_gpu=True, enable_internet=False, dataset_sources=[*datasets.values(), WHEELS],
        kernel_sources=[ADAPTER_KERNEL], model_sources=[MODEL])))
    put('binding.json', encode(binding))
    return binding


def stand_in_adapter(root, wrong):
    """A fake adapter folder where Kaggle mounts the pilot (c) kernel's output."""
    owner, slug = ADAPTER_KERNEL.split('/')
    folder = root / 'notebooks' / owner / slug / slug / 'adapter'
    folder.mkdir(parents=True)
    (folder / 'adapter_model.safetensors').write_bytes(b'not the adapter' if wrong else b'scripted adapter model')
    (folder / 'adapter_config.json').write_bytes(b'scripted adapter config')
    # A checkpoint copy must not be picked up instead.
    (root / 'notebooks' / owner / slug / slug / 'checkpoint-1').mkdir()
    (root / 'notebooks' / owner / slug / slug / 'checkpoint-1' / 'adapter_model.safetensors').write_bytes(b'checkpoint')


def rehearse(staged, output, wrong_adapter=False):
    """Run the staged notebook's code with a scripted model. Prints counts only, never case text."""
    staged, output = Path(staged).resolve(), Path(output).resolve()
    binding = json.loads((staged / 'binding.json').read_bytes())
    slug = binding['source_dataset'].split('/')[1].removesuffix('-source')
    with tempfile.TemporaryDirectory(prefix='room-scripted-') as temp:
        root = Path(temp) / 'input'
        shutil.copytree(staged, root)
        unpack_like_kaggle(root / f'{slug}-source')
        # This approved receipt exists only in the temporary copy.
        (root / f'{slug}-receipt/receipt.json').write_bytes(
            encode(dict(approved=True, approval_words=approval(binding), binding=binding)))
        stand_in_adapter(root, wrong_adapter)
        code = ''.join(json.loads((staged / slug / 'room_check.ipynb').read_bytes())['cells'][0]['source'])
        for old, new in (("Path('/kaggle/input')", f'Path({str(root)!r})'), ("Path('/kaggle/working')", f'Path({str(output)!r})')):
            if code.count(old) != 1:
                raise ValueError('notebook paths not found')
            code = code.replace(old, new)
        script = Path(temp) / 'notebook.py'
        script.write_text(f'import sys\nsys.path.insert(0, {str(root / (slug + "-source"))!r})\n{SCRIPTED}{code}', encoding='utf-8')
        done = subprocess.run([sys.executable, '-I', '-X', 'utf8', str(script)], cwd=temp, capture_output=True, text=True)
        run_set = (root / f'{slug}-runset/run_set.jsonl').read_bytes()
    if not (output / slug / 'report.json').is_file():
        raise ValueError('the scripted notebook stopped before its report: ' + done.stdout[-500:] + done.stderr[-2000:])
    report = json.loads((output / slug / 'report.json').read_bytes())
    rows = [json.loads(x) for x in (output / slug / 'rows.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    if wrong_adapter:
        if done.returncode == 0 or report['status'] != 'stopped' or report.get('exception_class') != 'WrongAdapter' or rows:
            raise ValueError('a wrong adapter did not stop the job before any reply')
        return dict(scripted_only=True, wrong_adapter=True, stopped=True, exception_class=report['exception_class'],
                    rows=0, message=report['exception_message'])
    if done.returncode or report['status'] != 'complete':
        raise ValueError('scripted notebook did not complete: ' + done.stdout[-500:] + done.stderr[-2000:])
    scored = R.score(rows, C.from_bytes(run_set), report, sha(encode(binding)))
    return dict(scripted_only=True, output=str(output / slug), binding_sha256=report['binding_sha256'], rows=len(rows),
                scripted_reading=scored['adapter']['reading'],
                scripted_pairs_right={p: {b: t['right'] for b, t in scored[p]['blocks'].items()} for p in R.PHASES})


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='mode', required=True)
    s = sub.add_parser('stage')
    s.add_argument('output', type=Path)
    s.add_argument('--commit', required=True)
    s.add_argument('--owner', required=True)
    r = sub.add_parser('rehearse')
    r.add_argument('stage', type=Path)
    r.add_argument('output', type=Path)
    r.add_argument('--wrong-adapter', action='store_true')
    a = p.parse_args()
    if a.mode == 'stage':
        binding = stage(a.output, a.commit, a.owner)
        print(json.dumps(dict(approval_words=approval(binding), run_set_sha256=binding['run_set_sha256'],
                              run_counts=binding['run_counts'], binding_sha256=sha(encode(binding)))))
    else:
        print(json.dumps(rehearse(a.stage, a.output, a.wrong_adapter)))


if __name__ == '__main__':
    main()
