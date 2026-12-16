"""Write the private Kaggle bundle to a local folder for review. This module uploads nothing."""
import argparse
import hashlib
from pathlib import Path
import re

from exploratory.test1 import stage as test1_stage

from .design import roster, roster_sha256
from .runner import MODEL_SOURCE, SETTINGS, approval_words

SOURCE_PATHS = tuple(f'exploratory/judgment_screen/{name}' for name in (
    '__init__.py', 'analysis.py', 'cases.json', 'design.py', 'runner.py', 'sandbox.py', 'stage.py'))
CASES = 'exploratory/judgment_screen/cases.json'
SLUG = 'judgment-screen'
NOTEBOOK = """import hashlib, json, os, sys
from pathlib import Path

PLAN_ONLY = True
CONFIG = BINDING_VALUE
if PLAN_ONLY:
    print(CONFIG)
else:
    os.environ['CUDA_VISIBLE_DEVICES'] = '0'
    root = Path('/kaggle/input')
    source_slug = CONFIG['source_dataset'].split('/')[-1]
    matches = [p.parent for p in root.rglob('COMMIT.txt') if source_slug in p.parts
               and p.read_text().strip() == CONFIG['repo_commit']]
    if len(matches) != 1:
        raise ValueError('exact source mount required')
    repo = matches[0]
    for name, digest in CONFIG['source_sha256'].items():
        if hashlib.sha256((repo / name).read_bytes()).hexdigest() != digest:
            raise ValueError('source bytes differ from the staged commit: ' + name)
    sys.path.insert(0, str(repo))
    from exploratory.ft1.mounts import find_receipt
    from exploratory.judgment_screen.runner import run
    receipt_path = find_receipt(root, CONFIG['receipt_dataset'].split('/')[-1])
    run(CONFIG, json.loads(receipt_path.read_bytes()), '/kaggle/working/judgment-screen')
"""


def inventory(commit):
    # Test 1's list already leaves out the sealed FT1 module.
    files = test1_stage.inventory(commit)
    files.update({name: test1_stage.git('show', f'{commit}:{name}') for name in SOURCE_PATHS})
    return files


def stage(output, commit, owner):
    if (not re.fullmatch('[0-9a-f]{40}', commit) or not re.fullmatch('[a-z0-9_-]+', owner)
            or test1_stage.git('rev-parse', commit + '^{commit}').decode().strip() != commit):
        raise ValueError('exact tracked commit and Kaggle owner required')
    output = Path(output).resolve()
    if 'results' in {part.lower() for part in output.parts}:
        raise ValueError('use a staging directory outside results')
    files = inventory(commit)
    write_json = test1_stage.write_json
    source_slug, receipt_slug = f'{SLUG}-source-{commit[:12]}', f'{SLUG}-receipt-{commit[:12]}'
    source, receipt, job = output / source_slug, output / receipt_slug, output / SLUG
    for folder in (source, receipt, job):
        folder.mkdir(parents=True)
    for name, raw in {**files, 'COMMIT.txt': (commit + '\n').encode()}.items():
        destination = source / 'taa-lab' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
    for folder, slug in ((source, source_slug), (receipt, receipt_slug)):
        write_json(folder / 'dataset-metadata.json', dict(
            id=f'{owner}/{slug}', title=slug, licenses=[dict(name='other')], isPrivate=True))
    binding = dict(repo_commit=commit, source_dataset=f'{owner}/{source_slug}',
                   receipt_dataset=f'{owner}/{receipt_slug}', settings=SETTINGS,
                   roster_sha256=roster_sha256(files[CASES]),
                   source_sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()})
    write_json(receipt / 'receipt.json', dict(
        approved=False, approval_words=None, required_approval_words=approval_words(binding), binding=binding))
    write_json(job / 'judgment-screen.ipynb', dict(
        nbformat=4, nbformat_minor=5,
        metadata=dict(kernelspec=dict(display_name='Python 3', language='python', name='python3')),
        cells=[dict(id='judgment-screen-plan', cell_type='code', execution_count=None, metadata={}, outputs=[],
                    source=NOTEBOOK.replace('BINDING_VALUE', repr(binding)).splitlines(keepends=True))]))
    write_json(job / 'kernel-metadata.json', dict(
        id=f'{owner}/{SLUG}', title=SLUG, code_file='judgment-screen.ipynb', language='python',
        kernel_type='notebook', is_private=True, enable_gpu=True, enable_internet=False,
        dataset_sources=[f'{owner}/{source_slug}', f'{owner}/{receipt_slug}', 'metaphysika/k2-wheels'],
        model_sources=[MODEL_SOURCE]))
    write_json(job / 'binding.json', binding)
    write_json(job / 'review-roster.json', roster(files[CASES]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--owner', required=True)
    args = parser.parse_args()
    stage(args.output, args.commit, args.owner)
