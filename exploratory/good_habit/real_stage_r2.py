"""Stage an unapproved good-habit replication r2 plan locally."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from exploratory.test1.stage import git, write_json

from . import real_run_r2 as plan, real_run_v2 as v2, real_stage, real_stage_v2
from .real_runner import MODEL_SOURCE, WHEEL_DATASET, approval_words, binding_digest

NOTEBOOK = real_stage.NOTEBOOK.replace(
    'from exploratory.good_habit.real_runner import run_staged',
    'from exploratory.good_habit.real_runner_r2 import run_staged',
)


def inventory(commit):
    files = real_stage_v2.inventory(commit, needs_sealed=False)
    files.update({name: git('show', f'{commit}:{name}')
                  for name in (*plan.RUNNER_SOURCES, plan.SEALED_MANIFEST)})
    return files


def stage(output, commit, owner, stage_name, labels, *, sealed_dataset):
    if (not re.fullmatch(r'[a-f0-9]{40}', commit)
            or git('rev-parse', f'{commit}^{{commit}}').decode().strip() != commit
            or not re.fullmatch(r'[a-z0-9_-]+', owner)
            or not re.fullmatch(r'[a-z0-9]+(?:[ -][a-z0-9]+)*', stage_name)):
        raise ValueError('provide an exact commit, owner and stage name')
    jobs = plan.select_jobs(labels)
    if not sealed_dataset or not re.fullmatch(real_stage_v2.HANDLE, sealed_dataset):
        raise ValueError('provide a private r2 sealed dataset handle')
    output = Path(output).resolve()
    if 'results' in {part.casefold() for part in output.parts}:
        raise ValueError('use a new staging directory outside results')
    files = inventory(commit)
    if plan.SEALED_MANIFEST not in files or real_stage_v2.SEALED_MANIFEST in files:
        raise ValueError('stage requires the r2 sealed manifest')
    manifest = plan.read_manifest(files[plan.SEALED_MANIFEST])
    source = f'{plan.SLUG}-source-{commit[:12]}'
    stage_key = hashlib.sha256(json.dumps([stage_name, jobs], sort_keys=True).encode()).hexdigest()[:12]
    receipt = f'{plan.SLUG}-receipt-{commit[:12]}-{stage_key}'
    binding = dict(
        test=plan.TEST, stage_name=stage_name, repo_commit=commit, jobs=jobs,
        source_dataset=f'{owner}/{source}', receipt_dataset=f'{owner}/{receipt}',
        model_source=MODEL_SOURCE, wheel_dataset=WHEEL_DATASET,
        source_sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in sorted(files.items())},
        tokenizer_totals=v2.TOKEN_TOTALS, settings=v2.settings(),
        sealed_manifest=plan.SEALED_MANIFEST, sealed_sha256=manifest['sha256'],
    )
    datasets = [binding['source_dataset'], binding['receipt_dataset'], WHEEL_DATASET, sealed_dataset]
    if len(set(datasets)) != len(datasets):
        raise ValueError('each private input requires a separate mount')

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

    descriptions = plan.describe(labels, commit)
    descriptions['separate_custodian_upload'] = dict(
        dataset=sealed_dataset, private=True, files=['dataset-metadata.json', 'cases.json'],
        cases_sha256=binding['sealed_sha256'])
    digest = binding_digest(binding)
    for label, job, detail in zip(labels, jobs, descriptions['jobs'], strict=True):
        # The longest r2 label leaves ten characters under Kaggle's 50-character title limit.
        slug = f'{plan.SLUG}-{label}-{digest[:10]}'
        folder = output / slug
        folder.mkdir()
        code = (NOTEBOOK.replace('BINDING_VALUE', repr(binding))
                .replace('JOB_VALUE', repr(job))
                .replace('SEALED_DATASET_VALUE', repr(sealed_dataset))
                .replace('OUTPUT_VALUE', repr(slug)))
        notebook = dict(nbformat=4, nbformat_minor=5,
                        metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
                        cells=[dict(id=plan.SLUG, cell_type='code', metadata={}, execution_count=None,
                                    outputs=[], source=code.splitlines(keepends=True))])
        write_json(folder / 'good_habit_r2.ipynb', notebook)
        write_json(folder / 'kernel-metadata.json', dict(
            id=f'{owner}/{slug}', title=slug, code_file='good_habit_r2.ipynb', language='python',
            kernel_type='notebook', is_private=True, enable_gpu=True, enable_internet=False,
            dataset_sources=datasets, model_sources=[MODEL_SOURCE],
        ))
        detail.update(kernel=f'{owner}/{slug}', output=f'/kaggle/working/{slug}')
    return dict(binding=binding, binding_digest=digest, approval_words=words, **descriptions,
                upload_files=sorted(path.relative_to(output).as_posix()
                                    for path in output.rglob('*') if path.is_file()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--owner', required=True)
    parser.add_argument('--stage-name', required=True)
    parser.add_argument('--job', action='append', required=True, choices=plan.JOBS)
    parser.add_argument('--sealed-dataset', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = stage(args.output, args.commit, args.owner, args.stage_name, args.job,
                   sealed_dataset=args.sealed_dataset)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
