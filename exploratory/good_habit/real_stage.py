"""Stage a good-habit job sequence locally. This CLI only supports --plan."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from exploratory.test1.runner import MODEL_SOURCE
from exploratory.test1.stage import git, write_json

from .real_run import JOBS, TOKEN_TOTALS, describe, job_label, jobs_in_order, settings
from .real_runner import SEALED_MANIFEST, WHEEL_DATASET, approval_words, binding_digest
from .stage import inventory as dry_inventory

SLUG = 'good-habit-real'
NOTEBOOK = """import hashlib
import json
import os
import sys
from pathlib import Path

os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
config = BINDING_VALUE
job = JOB_VALUE
root = Path('/kaggle/input')

def mounted(ref, relative):
    owner, slug = ref.split('/')
    candidates = (root / slug / relative, root / 'datasets' / owner / slug / relative)
    found = [candidate for candidate in candidates if candidate.is_file()]
    if len(found) != 1:
        raise ValueError('missing or ambiguous required mount')
    return found[0]

try:
    repo = mounted(config['source_dataset'], 'taa-lab/COMMIT.txt').parent
    if (repo / 'COMMIT.txt').read_text().strip() != config['repo_commit']:
        raise ValueError('source commit mismatch')
    for name, digest in config['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('public source hash mismatch')

    sys.path.insert(0, str(repo))
    from exploratory.good_habit.real_runner import run_staged
except BaseException as exc:
    print(json.dumps(dict(status='error', exception_class=type(exc).__name__, last_phase='source',
                          report_unavailable='runner_not_entered')), flush=True)
    raise SystemExit(1) from None

def read_receipt():
    return json.loads(mounted(config['receipt_dataset'], 'receipt.json').read_bytes())

try:
    run_staged(config, read_receipt, repo, job, lambda: mounted(SEALED_DATASET_VALUE, 'cases.json'),
               Path('/kaggle/working') / OUTPUT_VALUE)
except BaseException:
    # The runner already printed the safe diagnostics. Suppress the original traceback.
    raise SystemExit(1) from None
"""


def inventory(commit):
    files = dry_inventory(commit)
    names = [f'exploratory/good_habit/{module}.py' for module in ('real_run', 'real_runner')]
    names.append(SEALED_MANIFEST)
    files.update({name: git('show', f'{commit}:{name}') for name in names})
    return files


def stage(output, commit, owner, stage_name, jobs, sealed_dataset):
    if (not re.fullmatch(r'[a-f0-9]{40}', commit)
            or git('rev-parse', f'{commit}^{{commit}}').decode().strip() != commit
            or not re.fullmatch(r'[a-z0-9_-]+', owner)
            or not re.fullmatch(r'[a-z0-9_-]+/[a-z0-9_-]+', sealed_dataset)
            or not re.fullmatch(r'[a-z0-9]+(?:[ -][a-z0-9]+)*', stage_name)):
        raise ValueError('provide an exact commit, owner, stage name, and private dataset handle')
    jobs = jobs_in_order(jobs)
    output = Path(output).resolve()
    if 'results' in {part.casefold() for part in output.parts}:
        raise ValueError('use a new staging directory outside results')
    files = inventory(commit)
    source = f'{SLUG}-source-{commit[:12]}'
    stage_key = hashlib.sha256(json.dumps([stage_name, jobs], sort_keys=True).encode()).hexdigest()[:12]
    receipt = f'{SLUG}-receipt-{commit[:12]}-{stage_key}'
    binding = dict(
        stage_name=stage_name, repo_commit=commit, jobs=jobs, source_dataset=f'{owner}/{source}',
        receipt_dataset=f'{owner}/{receipt}', model_source=MODEL_SOURCE, wheel_dataset=WHEEL_DATASET,
        source_sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in sorted(files.items())},
        sealed_sha256=json.loads(files[SEALED_MANIFEST])['sha256'],
        tokenizer_totals=TOKEN_TOTALS, settings=settings(),
    )
    if sealed_dataset in (binding['source_dataset'], binding['receipt_dataset'], WHEEL_DATASET):
        raise ValueError('the private sealed dataset must be a separate mount')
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
    words = approval_words(binding)
    write_json(output / receipt / 'receipt.json', dict(
        approved=False, approval_words=None, required_approval_words=words, binding=binding))
    plan = describe(jobs, commit)
    digest = binding_digest(binding)
    for job, detail in zip(jobs, plan['jobs']):
        slug = f'{SLUG}-{job_label(job)}-{digest[:12]}'
        folder = output / slug
        folder.mkdir()
        source_code = (NOTEBOOK.replace('BINDING_VALUE', repr(binding))
                       .replace('JOB_VALUE', repr(job))
                       .replace('SEALED_DATASET_VALUE', repr(sealed_dataset))
                       .replace('OUTPUT_VALUE', repr(slug)))
        notebook = dict(
            nbformat=4, nbformat_minor=5,
            metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
            cells=[dict(id='good-habit-real', cell_type='code', metadata={}, execution_count=None,
                        outputs=[], source=source_code.splitlines(keepends=True))],
        )
        write_json(folder / 'good_habit.ipynb', notebook)
        write_json(folder / 'kernel-metadata.json', dict(
            id=f'{owner}/{slug}', title=slug, code_file='good_habit.ipynb', language='python',
            kernel_type='notebook', is_private=True, enable_gpu=True, enable_internet=False,
            dataset_sources=[binding['source_dataset'], binding['receipt_dataset'],
                             WHEEL_DATASET, sealed_dataset],
            model_sources=[MODEL_SOURCE],
        ))
        detail.update(kernel=f'{owner}/{slug}', output=f'/kaggle/working/{slug}')

    return dict(
        binding=binding, binding_digest=digest, approval_words=words, **plan,
        upload_files=sorted(path.relative_to(output).as_posix()
                            for path in output.rglob('*') if path.is_file()),
        separate_custodian_upload=dict(dataset=sealed_dataset, private=True,
                                       files=['dataset-metadata.json', 'cases.json'],
                                       cases_sha256=binding['sealed_sha256']),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--owner', required=True)
    parser.add_argument('--stage-name', required=True)
    parser.add_argument('--job', action='append', required=True, choices=[
        job_label(dict(kind=kind, arm=arm, seed=seed)) for kind, arm, seed in JOBS])
    parser.add_argument('--sealed-dataset', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    jobs = {job_label(job): job for job in
            (dict(kind=kind, arm=arm, seed=seed) for kind, arm, seed in JOBS)}
    result = stage(args.output, args.commit, args.owner, args.stage_name,
                   [jobs[label] for label in args.job], args.sealed_dataset)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
