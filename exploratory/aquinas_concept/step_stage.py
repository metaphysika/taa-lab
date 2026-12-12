"""Local-only staging of the step check, and a scripted rehearsal of the staged notebook. It never uploads anything.

python -m exploratory.aquinas_concept.step_stage stage OUTPUT --first FOLDER --remedy FOLDER --commit COMMIT --owner OWNER
python -m exploratory.aquinas_concept.step_stage rehearse STAGE OUTPUT

Each adapter goes into a private dataset of its own. It is never written into this repository.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .job_a_rehearse import unpack_like_kaggle
from .openbook_inputs import ROOT, checked, encode, sha
from .openbook_stage import NOTEBOOK
from .pilot_run import INPUTS, ITEMS
from .pilot_stage import imports
from .step_run import ADAPTERS, FREEZE, FREEZE_SHA, HERE, MODEL, NOTE, SETTINGS, STACK, WHEELS, WHEEL_SHA, approval

STARTS = ('step_run.py', 'pilot_backend.py')
DATA = (FREEZE, ITEMS, INPUTS, NOTE, HERE + 'agentic.schema.json')
SCRIPTED = '''
from exploratory.aquinas_concept import pilot_backend, agentic_backend, job_a_backend, job_b_backend

class Scripted:
    """No model: fixed replies."""
    def __init__(self, mounted, tokenizer_sha256, retain, check):
        pass
    def encode(self, messages):
        return [2, len(messages)]
    def evaluate(self, adapter, work):
        work(lambda ids, cap: ('FINAL: A', 5, True), None)

pilot_backend.Backend = Scripted
'''


def stage(output, adapters, commit, owner):
    if set(adapters) != set(ADAPTERS) or not re.fullmatch('[a-f0-9]{40}', commit) or not re.fullmatch('[a-z0-9_-]+', owner):
        raise ValueError('both adapters, exact commit, and owner required')
    git = lambda *args: subprocess.check_output(['git', *args], cwd=ROOT)
    names = sorted({*imports(STARTS), *DATA})
    if any('sealed' in n for n in names):
        raise ValueError('a sealed file is on the list')
    if git('rev-parse', 'HEAD').decode().strip() != commit or git('status', '--porcelain', '--', *names).strip():
        raise ValueError('exact clean checkout required')
    files = {name: git('show', f'{commit}:{name}') for name in names}
    if sha(files[FREEZE]) != FREEZE_SHA:
        raise ValueError('Freeze 0 does not hold at this commit')
    weights = {a: {f: checked(Path(adapters[a]) / f, digest) for f, digest in ADAPTERS[a].items()} for a in ADAPTERS}
    slug = 'aquinas-step-check-' + sha(encode([commit, 'step-check']))[:12]
    datasets = {part: f'{owner}/{slug}-{part}' for part in ('source', 'receipt', *ADAPTERS)}
    binding = dict(job='step-check', commit=commit, adapters=ADAPTERS, adapter_datasets={a: datasets[a] for a in ADAPTERS}, freeze_sha256=FREEZE_SHA,
                   model=MODEL, wheels=WHEELS, wheel_sha256=WHEEL_SHA, stack=STACK, settings=SETTINGS, source_dataset=datasets['source'],
                   receipt_dataset=datasets['receipt'], source_sha256={n: sha(b) for n, b in files.items()})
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
    for a, parts in weights.items():
        for name, data in parts.items():
            put(f'{slug}-{a}/{name}', data)
    put(f'{slug}-receipt/receipt.json', encode(dict(approved=False, approval_words=None, required_approval_words=approval(binding), binding=binding)))
    for part, ref in datasets.items():
        put(f'{slug}-{part}/dataset-metadata.json', encode(dict(id=ref, title=ref.split('/')[1], licenses=[dict(name='other')], isPrivate=True)))
    code = NOTEBOOK.replace('binding = BINDING', f'binding = {binding!r}').replace('OUTPUT_SLUG', slug).replace('openbook_run import run', 'step_run import run')
    code = code.replace('reason=reason)', 'reason=reason, message=str(exc)[:500])')  # public items and no sealed text
    put(f'{slug}/step.ipynb', encode(dict(nbformat=4, nbformat_minor=5, metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
        cells=[dict(id='aquinas-step-check', cell_type='code', metadata={}, execution_count=None, outputs=[], source=code.splitlines(keepends=True))])))
    put(f'{slug}/kernel-metadata.json', encode(dict(id=f'{owner}/{slug}', title=slug, code_file='step.ipynb', language='python', kernel_type='notebook',
        is_private=True, enable_gpu=True, enable_internet=False, dataset_sources=[*datasets.values(), WHEELS], model_sources=[MODEL])))
    put('binding.json', encode(binding))
    return binding


def rehearse(staged, output):
    """Run the staged notebook's own code in a fresh Python, on a copy laid out like Kaggle, with a scripted model."""
    staged, output = Path(staged).resolve(), Path(output).resolve()
    binding = json.loads((staged / 'binding.json').read_bytes())
    slug = binding['source_dataset'].split('/')[1].removesuffix('-source')
    with tempfile.TemporaryDirectory(prefix='step-scripted-') as temp:
        root = Path(temp) / 'input'
        shutil.copytree(staged, root)
        unpack_like_kaggle(root / f'{slug}-source')
        # This approved receipt exists only in the temporary copy.
        (root / f'{slug}-receipt/receipt.json').write_bytes(encode(dict(approved=True, approval_words=approval(binding), binding=binding)))
        code = ''.join(json.loads((staged / slug / 'step.ipynb').read_bytes())['cells'][0]['source'])
        for old, new in (("Path('/kaggle/input')", f'Path({str(root)!r})'), ("Path('/kaggle/working')", f'Path({str(output)!r})')):
            if code.count(old) != 1:
                raise ValueError('notebook paths not found')
            code = code.replace(old, new)
        script = Path(temp) / 'notebook.py'
        script.write_text(f'import sys\nsys.path.insert(0, {str(root / (slug + "-source"))!r})\n{SCRIPTED}{code}', encoding='utf-8')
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
    s.add_argument('--first', type=Path, required=True)
    s.add_argument('--remedy', type=Path, required=True)
    s.add_argument('--commit', required=True)
    s.add_argument('--owner', required=True)
    r = sub.add_parser('rehearse')
    r.add_argument('stage', type=Path)
    r.add_argument('output', type=Path)
    a = p.parse_args()
    if a.mode == 'stage':
        print(approval(stage(a.output, {'a-first': a.first, 'a-remedy': a.remedy}, a.commit, a.owner)))
    else:
        print(json.dumps(rehearse(a.stage, a.output)))


if __name__ == '__main__':
    main()
