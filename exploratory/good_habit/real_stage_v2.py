"""Build a local, unapproved plan for the good-habit second development round."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from exploratory.test1.stage import git, write_json

from . import real_run_v2 as plan, real_stage
from .real_runner import MODEL_SOURCE, WHEEL_DATASET, approval_words, binding_digest
from .real_runner_v2 import PUBLIC_FILES, SEALED_MANIFEST

SLUG = 'good-habit-v2'
HANDLE = r'[a-z0-9_-]+/[a-z0-9_-]+'
NOTEBOOK = (
    real_stage.NOTEBOOK
    .replace('from exploratory.good_habit.real_runner import run_staged',
             'from exploratory.good_habit.real_runner_v2 import run_staged')
    .replace("lambda: mounted(SEALED_DATASET_VALUE, 'cases.json')", 'SEALED_RESOLVER_VALUE')
    .replace("Path('/kaggle/working') / OUTPUT_VALUE)",
             "Path('/kaggle/working') / OUTPUT_VALUE, adapter_path=ADAPTER_RESOLVER_VALUE)")
)


def inventory(commit, needs_sealed):
    files = real_stage.inventory(commit)
    names = [f'exploratory/good_habit/{name}' for name in PUBLIC_FILES]
    if needs_sealed:
        names.append(SEALED_MANIFEST)
    files.update({name: git('show', f'{commit}:{name}') for name in names})
    return files


def stage(output, commit, owner, stage_name, jobs, *, sealed_dataset=None, adapter_dataset=None):
    if (not re.fullmatch(r'[a-f0-9]{40}', commit)
            or git('rev-parse', f'{commit}^{{commit}}').decode().strip() != commit
            or not re.fullmatch(r'[a-z0-9_-]+', owner)
            or not re.fullmatch(r'[a-z0-9]+(?:[ -][a-z0-9]+)*', stage_name)):
        raise ValueError('provide an exact commit, owner and stage name')
    jobs = plan.select_jobs(jobs)
    needs_sealed = any(job['kind'] != plan.LAYOUT_ONLY for job in jobs)
    needs_adapter = any(job['kind'] == plan.LAYOUT_ONLY for job in jobs)
    for required, handle in ((needs_sealed, sealed_dataset), (needs_adapter, adapter_dataset)):
        if (handle is not None) != required or required and not re.fullmatch(HANDLE, handle):
            raise ValueError('provide private dataset handles required by the selected jobs')
    output = Path(output).resolve()
    if 'results' in {part.casefold() for part in output.parts}:
        raise ValueError('use a new staging directory outside results')
    files = inventory(commit, needs_sealed)
    source = f'{SLUG}-source-{commit[:12]}'
    stage_key = hashlib.sha256(json.dumps([stage_name, jobs], sort_keys=True).encode()).hexdigest()[:12]
    receipt = f'{SLUG}-receipt-{commit[:12]}-{stage_key}'
    binding = dict(
        stage_name=stage_name, repo_commit=commit, jobs=jobs, source_dataset=f'{owner}/{source}',
        receipt_dataset=f'{owner}/{receipt}', model_source=MODEL_SOURCE, wheel_dataset=WHEEL_DATASET,
        source_sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in sorted(files.items())},
        tokenizer_totals=plan.TOKEN_TOTALS, settings=plan.settings(),
    )
    descriptions = plan.describe(jobs, commit)
    if needs_sealed:
        binding['sealed_sha256'] = json.loads(files[SEALED_MANIFEST])['sha256']
        descriptions['separate_custodian_upload'] = dict(
            dataset=sealed_dataset, private=True, files=['dataset-metadata.json', 'cases.json'],
            cases_sha256=binding['sealed_sha256'])
    if needs_adapter:
        binding['v1_adapter_sha256'] = plan.ADAPTER_SHA256
        descriptions['separate_private_adapter_upload'] = dict(
            dataset=adapter_dataset, private=True, files=['dataset-metadata.json', *plan.ADAPTER_SHA256],
            sha256=plan.ADAPTER_SHA256)
    datasets = [binding['source_dataset'], binding['receipt_dataset'], WHEEL_DATASET]
    private_inputs = [item for item in (sealed_dataset, adapter_dataset) if item is not None]
    if len(set(datasets + private_inputs)) != len(datasets + private_inputs):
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
    digest = binding_digest(binding)
    for job, detail in zip(jobs, descriptions['jobs']):
        slug = f'{SLUG}-{plan.label(job)}-{digest[:12]}'
        folder = output / slug
        folder.mkdir()
        layout_only = job['kind'] == plan.LAYOUT_ONLY
        sealed_resolver = 'None' if layout_only else f"lambda: mounted({sealed_dataset!r}, 'cases.json')"
        adapter_resolver = (f"lambda: mounted({adapter_dataset!r}, 'adapter_model.safetensors').parent"
                            if layout_only else 'None')
        code = (NOTEBOOK.replace('BINDING_VALUE', repr(binding))
                .replace('JOB_VALUE', repr(job))
                .replace('SEALED_RESOLVER_VALUE', sealed_resolver)
                .replace('ADAPTER_RESOLVER_VALUE', adapter_resolver)
                .replace('OUTPUT_VALUE', repr(slug)))
        notebook = dict(nbformat=4, nbformat_minor=5,
                        metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
                        cells=[dict(id=SLUG, cell_type='code', metadata={}, execution_count=None,
                                    outputs=[], source=code.splitlines(keepends=True))])
        write_json(folder / 'good_habit_v2.ipynb', notebook)
        write_json(folder / 'kernel-metadata.json', dict(
            id=f'{owner}/{slug}', title=slug, code_file='good_habit_v2.ipynb', language='python',
            kernel_type='notebook', is_private=True, enable_gpu=True, enable_internet=False,
            dataset_sources=[*datasets, adapter_dataset if layout_only else sealed_dataset],
            model_sources=[MODEL_SOURCE],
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
    jobs = {plan.label(job): job for job in plan.JOBS}
    parser.add_argument('--job', action='append', required=True, choices=jobs)
    parser.add_argument('--sealed-dataset')
    parser.add_argument('--adapter-dataset')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = stage(args.output, args.commit, args.owner, args.stage_name,
                   [jobs[label] for label in args.job], sealed_dataset=args.sealed_dataset,
                   adapter_dataset=args.adapter_dataset)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
