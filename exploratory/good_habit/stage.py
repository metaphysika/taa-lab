"""Plan a private, internet-off Kaggle job without issuing any upload."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from exploratory.test1.stage import git, write_json
from exploratory.test1.runner import MODEL_SOURCE
from exploratory.test1b.stage import inventory as public_inventory

from .dry_run import plan

SLUG = 'good-habit-dryrun'
WHEEL_DATASET = 'metaphysika/k2-wheels'
MODULES = ('__init__', 'data', 'dry_run', 'episodes', 'practice', 'records',
           'runner', 'scoring', 'training')
NOTEBOOK = """import hashlib
import json
import os
import sys
from pathlib import Path

os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
config = BINDING_VALUE
root = Path('/kaggle/input')

def mounted(ref, relative):
    owner, slug = ref.split('/')
    candidates = (root / slug / relative, root / 'datasets' / owner / slug / relative)
    found = [candidate for candidate in candidates if candidate.is_file()]
    if len(found) != 1:
        raise ValueError('missing or ambiguous exact public mount: ' + ref)
    return found[0]

repo = mounted(config['source_dataset'], 'taa-lab/COMMIT.txt').parent
if (repo / 'COMMIT.txt').read_text().strip() != config['repo_commit']:
    raise ValueError('source commit mismatch')
for name, digest in config['source_sha256'].items():
    if hashlib.sha256((repo / name).read_bytes()).hexdigest() != digest:
        raise ValueError('source bytes mismatch: ' + name)
sys.path.insert(0, str(repo))
from exploratory.good_habit.runner import run_staged
receipt = json.loads(mounted(config['receipt_dataset'], 'receipt.json').read_bytes())
run_staged(config, receipt, repo, Path('/kaggle/working/good-habit-dryrun'))
"""


def inventory(commit):
    files = public_inventory(commit)
    for module in MODULES:
        path = f'exploratory/good_habit/{module}.py'
        files[path] = git('show', f'{commit}:{path}')
    return files


def stage(output, commit, owner):
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or not re.fullmatch(r'[a-z0-9_-]+', owner):
        raise ValueError('an exact commit and Kaggle owner are required')
    if git('rev-parse', f'{commit}^{{commit}}').decode().strip() != commit:
        raise ValueError('commit did not resolve exactly')
    output = Path(output).resolve()
    if 'results' in {part.casefold() for part in output.parts}:
        raise ValueError('use a new staging directory outside results')
    files = inventory(commit)
    source = f'{SLUG}-source-{commit[:12]}'
    receipt = f'{SLUG}-receipt-{commit[:12]}'
    binding = dict(repo_commit=commit, source_dataset=f'{owner}/{source}',
                   receipt_dataset=f'{owner}/{receipt}', model_source=MODEL_SOURCE,
                   wheel_dataset=WHEEL_DATASET, settings=plan(),
                   source_sha256={path: hashlib.sha256(raw).hexdigest()
                                  for path, raw in files.items()})
    from .runner import approval_words

    output.mkdir(parents=True, exist_ok=False)
    repo = output / source / 'taa-lab'
    repo.mkdir(parents=True)
    (repo / 'COMMIT.txt').write_text(commit + '\n', encoding='ascii')
    for name, raw in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    (output / receipt).mkdir()
    for slug in (source, receipt):
        write_json(output / slug / 'dataset-metadata.json', dict(
            id=f'{owner}/{slug}', title=slug, licenses=[dict(name='other')], isPrivate=True))
    write_json(output / receipt / 'receipt.json', dict(
        approved=False, approval_words=None, required_approval_words=approval_words(binding),
        binding=binding))
    job = output / SLUG
    job.mkdir()
    notebook = dict(nbformat=4, nbformat_minor=5, metadata=dict(
        kernelspec=dict(display_name='Python 3', name='python3', language='python')),
        cells=[dict(id='good-habit-dryrun', cell_type='code', metadata={}, execution_count=None,
                    outputs=[], source=NOTEBOOK.replace('BINDING_VALUE', repr(binding)).splitlines(keepends=True))])
    write_json(job / 'good_habit.ipynb', notebook)
    write_json(job / 'kernel-metadata.json', dict(
        id=f'{owner}/{SLUG}', title=SLUG, code_file='good_habit.ipynb', language='python',
        kernel_type='notebook', is_private=True, enable_gpu=True, enable_internet=False,
        dataset_sources=[binding['source_dataset'], binding['receipt_dataset'], WHEEL_DATASET],
        model_sources=[MODEL_SOURCE]))
    return dict(upload_files=sorted(path.relative_to(output).as_posix()
                                   for path in output.rglob('*') if path.is_file()),
                mounts=dict(model=MODEL_SOURCE, wheels=WHEEL_DATASET),
                accelerator='NvidiaTeslaT4', **binding['settings'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True, action='store_true')
    parser.add_argument('--commit', required=True)
    parser.add_argument('--owner', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(stage(args.output, args.commit, args.owner), indent=2))


if __name__ == '__main__':
    main()
