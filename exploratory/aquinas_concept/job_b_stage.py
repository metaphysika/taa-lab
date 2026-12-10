"""Local-only Job B staging, and a scripted rehearsal of the staged notebook. Writes files and prints the approval line; never uploads.

python -m exploratory.aquinas_concept.job_b_stage stage OUTPUT --commit COMMIT --owner OWNER
python -m exploratory.aquinas_concept.job_b_stage rehearse STAGE OUTPUT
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
from .job_b_run import HELD, INPUT, MODEL, PROMPTS, SETTINGS, SOURCE, STACK, WHEELS, WHEEL_SHA, approval, validate_inputs
from .openbook_inputs import ROOT, encode, sha
from .openbook_stage import NOTEBOOK

SCRIPTED = '''from exploratory.aquinas_concept import job_b_backend
job_b_backend.backend = lambda mounted, inputs, cap: (lambda ids: ('FINAL: A', 5, True), lambda h: [-1.0] * len(h['scored_positions']))
'''


def stage(output, commit, owner):
    if not re.fullmatch('[a-f0-9]{40}', commit) or not re.fullmatch('[a-z0-9_-]+', owner):
        raise ValueError('exact commit and owner required')
    git = lambda *args: subprocess.check_output(['git', *args], cwd=ROOT)
    if git('rev-parse', 'HEAD').decode().strip() != commit or git('status', '--porcelain', '--', *SOURCE).strip():
        raise ValueError('exact clean checkout required')
    files = {name: git('show', f'{commit}:{name}') for name in SOURCE}
    validate_inputs(json.loads(files[INPUT]))
    slug = 'aquinas-job-b-' + sha(encode([commit, sha(files[INPUT])]))[:12]
    binding = dict(job='job-b', commit=commit, inputs_sha256=sha(files[INPUT]), model=MODEL, wheels=WHEELS, wheel_sha256=WHEEL_SHA,
                   stack=STACK, settings=SETTINGS, adapter=None, source_dataset=f'{owner}/{slug}-source',
                   receipt_dataset=f'{owner}/{slug}-receipt', source_sha256={n: sha(b) for n, b in files.items()})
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
    put(f'{slug}-receipt/receipt.json', encode(dict(approved=False, approval_words=None, required_approval_words=approval(binding), binding=binding)))
    for part in ('source', 'receipt'):
        put(f'{slug}-{part}/dataset-metadata.json', encode(dict(id=binding[f'{part}_dataset'], title=f'{slug}-{part}',
                                                                licenses=[dict(name='other')], isPrivate=True)))
    code = NOTEBOOK.replace('binding = BINDING', f'binding = {binding!r}').replace('OUTPUT_SLUG', slug).replace('openbook_run import run', 'job_b_run import run')
    put(f'{slug}/job_b.ipynb', encode(dict(nbformat=4, nbformat_minor=5, metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
        cells=[dict(id='aquinas-job-b', cell_type='code', metadata={}, execution_count=None, outputs=[], source=code.splitlines(keepends=True))])))
    put(f'{slug}/kernel-metadata.json', encode(dict(id=f'{owner}/{slug}', title=slug, code_file='job_b.ipynb', language='python', kernel_type='notebook',
        is_private=True, enable_gpu=True, enable_internet=False, dataset_sources=[binding['source_dataset'], binding['receipt_dataset'], WHEELS], model_sources=[MODEL])))
    put('binding.json', encode(binding))
    return binding


def rehearse(staged, output):
    """Run the staged notebook's own code in a fresh Python, on a copy laid out like Kaggle, with a scripted model."""
    staged, output = Path(staged).resolve(), Path(output).resolve()
    binding = json.loads((staged / 'binding.json').read_bytes())
    slug = binding['source_dataset'].split('/')[1].removesuffix('-source')
    with tempfile.TemporaryDirectory(prefix='job-b-scripted-') as temp:
        root = Path(temp) / 'input'
        shutil.copytree(staged, root)
        unpack_like_kaggle(root / f'{slug}-source')
        # This approved receipt exists only in the temporary copy.
        (root / f'{slug}-receipt/receipt.json').write_bytes(encode(dict(approved=True, approval_words=approval(binding), binding=binding)))
        code = ''.join(json.loads((staged / slug / 'job_b.ipynb').read_bytes())['cells'][0]['source'])
        for old, new in (("Path('/kaggle/input')", f'Path({str(root)!r})'), ("Path('/kaggle/working')", f'Path({str(output)!r})')):
            if code.count(old) != 1:
                raise ValueError('notebook paths not found')
            code = code.replace(old, new)
        script = Path(temp) / 'notebook.py'
        script.write_text(f'import sys\nsys.path.insert(0, {str(root / (slug + "-source"))!r})\n{SCRIPTED}{code}', encoding='utf-8')
        subprocess.run([sys.executable, '-I', str(script)], cwd=temp, check=True)
    raw = json.loads((output / slug / 'raw.json').read_bytes())
    if raw['status'] != 'complete' or len(raw['rows']) != PROMPTS + HELD:
        raise ValueError('scripted notebook did not complete')
    return dict(scripted_only=True, rows=len(raw['rows']))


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
    a = p.parse_args()
    print(approval(stage(a.output, a.commit, a.owner)) if a.mode == 'stage' else json.dumps(rehearse(a.stage, a.output)))


if __name__ == '__main__':
    main()
