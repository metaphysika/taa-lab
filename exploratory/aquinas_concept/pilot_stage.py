"""Local-only staging of one training pilot, and a scripted rehearsal of the staged notebook. It never uploads anything.

python -m exploratory.aquinas_concept.pilot_stage stage OUTPUT --pilot a|c --corpora FOLDER --commit COMMIT --owner OWNER
python -m exploratory.aquinas_concept.pilot_stage rehearse STAGE OUTPUT

The corpus goes into a private dataset of its own. It is never written into this repository.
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

from . import trained_freeze
from .job_a_rehearse import unpack_like_kaggle
from .openbook_inputs import ROOT, checked, encode, sha
from .openbook_stage import NOTEBOOK
from .pilot_run import (DOSE, FREEZE, FREEZE_SHA, HERE, INPUTS, ITEMS, MODEL, NOTE, PILOTS, REMEDIES, SEED, SETTINGS, STACK, WHEELS, WHEEL_SHA, approval,
                        questions)

STARTS = ('pilot_run.py', 'pilot_backend.py')
# Files that the code reads, not Python. The rehearsal runs outside the repository, so a missing one shows there.
DATA = (FREEZE, ITEMS, INPUTS, NOTE, HERE + 'agentic.schema.json')

SCRIPTED = '''import json
from exploratory.aquinas_concept import pilot_backend, pilot_run
# What the real backend loads late must load from the staged files alone.
from exploratory.ft1 import kaggle, training
from exploratory.good_habit import data_v2, real_runner
from exploratory.k2_kaggle import core, ft0b
from exploratory.aquinas_concept import trained_trainer

class Scripted:
    """No model: fixed replies, and an empty adapter file."""
    def __init__(self, mounted, tokenizer_sha256, retain, check):
        self.kind, self.retain = pilot_run_kind, retain
    def encode(self, messages):
        return [2, len(messages)]
    def measure(self, rows):
        return dict(pilot_run.PILOTS[self.kind]['corpus'], records=len(rows))
    def evaluate(self, adapter, work):
        fall = 0.0 if adapter is None else 0.5
        work(lambda ids, cap: ('FINAL: A', 5, True), lambda h: [fall - 1.0] * len(h['scored_positions']))
    def train(self, rows, arm, seed, output, dose, changes=None):
        self.retain(dict(event='pilot_recipe', changes=changes or {}))
        (output / 'adapter').mkdir()
        (output / 'adapter/adapter_model.safetensors').write_bytes(b'scripted')
        steps = pilot_run.PILOTS[arm]['steps']
        for n in range(steps):
            self.retain(dict(event='optimizer_step', step=n + 1, skipped=False))
        return dict(steps=steps, skipped_updates=0, skipped_steps=[])

pilot_backend.Backend = Scripted
'''


def imports(starts, root=ROOT):
    """Every file of this repository that the starting files import, at the top or inside a function, and so on down."""
    seen, todo = set(), [root / HERE / s for s in starts]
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


def stage(output, kind, corpora, commit, owner, remedies=()):
    if kind not in PILOTS or not re.fullmatch('[a-f0-9]{40}', commit) or not re.fullmatch('[a-z0-9_-]+', owner):
        raise ValueError('pilot, exact commit, and owner required')
    remedies = list(remedies)
    if len(set(remedies)) != len(remedies) or any(r not in REMEDIES for r in remedies):
        raise ValueError('unknown or repeated remedy')
    git = lambda *args: subprocess.check_output(['git', *args], cwd=ROOT)
    names = sources()
    if any('sealed' in n for n in names):
        raise ValueError('a sealed file is on the list')
    if git('rev-parse', 'HEAD').decode().strip() != commit or git('status', '--porcelain', '--', *names).strip():
        raise ValueError('exact clean checkout required')
    frozen = json.loads(git('show', f'{commit}:{FREEZE}'))
    if sha(git('show', f'{commit}:{FREEZE}')) != FREEZE_SHA or trained_freeze.changed(frozen):
        raise ValueError('Freeze 0 does not hold at this commit')
    corpus = checked(Path(corpora) / f'{kind}.jsonl', frozen['corpora_sha256'][f'{kind}.jsonl'])
    questions(ROOT, kind)
    files = {name: git('show', f'{commit}:{name}') for name in names}
    slug = f'aquinas-pilot-{kind}-' + sha(encode([commit, kind, *remedies]))[:12]
    datasets = {part: f'{owner}/{slug}-{part}' for part in ('source', 'corpus', 'receipt')}
    binding = dict(job='training-pilot', pilot=kind, commit=commit, plan=PILOTS[kind], seed=SEED, dose=DOSE, corpus_sha256=sha(corpus),
                   freeze_sha256=FREEZE_SHA, model=MODEL, wheels=WHEELS, wheel_sha256=WHEEL_SHA, stack=STACK, settings=SETTINGS,
                   **{f'{part}_dataset': ref for part, ref in datasets.items()}, source_sha256={n: sha(b) for n, b in files.items()},
                   **(dict(remedies=remedies) if remedies else {}))
    output = Path(output).resolve()
    if output.is_relative_to(ROOT.resolve()):
        raise ValueError('stage outside repo')

    def put(name, data):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    output.mkdir(parents=True, exist_ok=False)
    # Kaggle unpacks each top-level folder without its own name; the wrapper keeps exploratory/ (openbook_stage).
    put(f'{slug}-source/taa-lab/COMMIT.txt', (commit + '\n').encode())
    for name, data in files.items():
        put(f'{slug}-source/taa-lab/{name}', data)
    put(f'{slug}-corpus/{kind}.jsonl', corpus)
    put(f'{slug}-receipt/receipt.json', encode(dict(approved=False, approval_words=None, required_approval_words=approval(binding), binding=binding)))
    for part, ref in datasets.items():
        put(f'{slug}-{part}/dataset-metadata.json', encode(dict(id=ref, title=ref.split('/')[1], licenses=[dict(name='other')], isPrivate=True)))
    code = NOTEBOOK.replace('binding = BINDING', f'binding = {binding!r}').replace('OUTPUT_SLUG', slug).replace('openbook_run import run', 'pilot_run import run')
    code = code.replace('reason=reason)', 'reason=reason, message=str(exc)[:500])')  # public items and no sealed text
    put(f'{slug}/pilot.ipynb', encode(dict(nbformat=4, nbformat_minor=5, metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
        cells=[dict(id='aquinas-pilot', cell_type='code', metadata={}, execution_count=None, outputs=[], source=code.splitlines(keepends=True))])))
    put(f'{slug}/kernel-metadata.json', encode(dict(id=f'{owner}/{slug}', title=slug, code_file='pilot.ipynb', language='python', kernel_type='notebook',
        is_private=True, enable_gpu=True, enable_internet=False, dataset_sources=[*datasets.values(), WHEELS], model_sources=[MODEL])))
    put('binding.json', encode(binding))
    return binding


def rehearse(staged, output):
    """Run the staged notebook's own code in a fresh Python, on a copy laid out like Kaggle, with a scripted model."""
    staged, output = Path(staged).resolve(), Path(output).resolve()
    binding = json.loads((staged / 'binding.json').read_bytes())
    slug = binding['source_dataset'].split('/')[1].removesuffix('-source')
    with tempfile.TemporaryDirectory(prefix='pilot-scripted-') as temp:
        root = Path(temp) / 'input'
        shutil.copytree(staged, root)
        unpack_like_kaggle(root / f'{slug}-source')
        # This approved receipt exists only in the temporary copy.
        (root / f'{slug}-receipt/receipt.json').write_bytes(encode(dict(approved=True, approval_words=approval(binding), binding=binding)))
        code = ''.join(json.loads((staged / slug / 'pilot.ipynb').read_bytes())['cells'][0]['source'])
        for old, new in (("Path('/kaggle/input')", f'Path({str(root)!r})'), ("Path('/kaggle/working')", f'Path({str(output)!r})')):
            if code.count(old) != 1:
                raise ValueError('notebook paths not found')
            code = code.replace(old, new)
        script = Path(temp) / 'notebook.py'
        script.write_text(f'import sys\nsys.path.insert(0, {str(root / (slug + "-source"))!r})\npilot_run_kind = {binding["pilot"]!r}\n{SCRIPTED}{code}',
                          encoding='utf-8')
        subprocess.run([sys.executable, '-I', '-X', 'utf8', str(script)], cwd=temp, check=True)
    report = json.loads((output / slug / 'report.json').read_bytes())
    if report['status'] != 'complete':
        raise ValueError('scripted notebook did not complete')
    return dict(scripted_only=True, output=str(output / slug), binding_sha256=report['binding_sha256'],
                rows=len((output / slug / 'rows.jsonl').read_bytes().splitlines()))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='mode', required=True)
    s = sub.add_parser('stage')
    s.add_argument('output', type=Path)
    s.add_argument('--pilot', choices=PILOTS, required=True)
    s.add_argument('--corpora', type=Path, required=True)
    s.add_argument('--commit', required=True)
    s.add_argument('--owner', required=True)
    s.add_argument('--remedy', action='append', choices=REMEDIES, default=[], help='a preset remedy of design 8.2; repeat for more')
    r = sub.add_parser('rehearse')
    r.add_argument('stage', type=Path)
    r.add_argument('output', type=Path)
    a = p.parse_args()
    print(approval(stage(a.output, a.pilot, a.corpora, a.commit, a.owner, a.remedy)) if a.mode == 'stage' else json.dumps(rehearse(a.stage, a.output)))


if __name__ == '__main__':
    main()
