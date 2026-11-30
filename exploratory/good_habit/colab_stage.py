"""Build a local, unapproved plan and bundle for a good-habit Colab job. No network call.

The bundle is one folder to place in Google Drive: the public source as a zip,
the receipt, and a notebook with a single cell. `--hash-model` prints the hash
list of a local copy of the base model, for `--model-hashes`.
"""

import argparse
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from exploratory.test1.runner import MODEL_SOURCE
from exploratory.test1.stage import git

from . import colab_run as plan, stage as dry_stage
from .colab_runner import approval_words, binding_digest, check_model_hashes, file_sha256

MODULES = ('colab_run', 'colab_runner')
NOTEBOOK = """import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
config = BINDING_VALUE
job = JOB_VALUE

try:
    from google.colab import drive
    drive.mount('/content/drive')
    stage = Path('/content/drive/MyDrive') / DRIVE_FOLDER_VALUE / STAGE_VALUE
    repo = Path('/content') / ('taa-lab-' + config['repo_commit'][:12])
    wanted = set(config['source_sha256']) | {'COMMIT.txt'}
    with zipfile.ZipFile(stage / 'source.zip') as archive:
        if set(archive.namelist()) != wanted:
            raise ValueError('source archive file list mismatch')
        archive.extractall(repo)
    if (repo / 'COMMIT.txt').read_text().strip() != config['repo_commit']:
        raise ValueError('source commit mismatch')
    for name, digest in config['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('public source hash mismatch')
    sys.path.insert(0, str(repo))
    from exploratory.good_habit.colab_runner import run_staged
except BaseException as exc:
    print(json.dumps(dict(status='error', exception_class=type(exc).__name__, last_phase='source',
                          report_unavailable='runner_not_entered')), flush=True)
    raise SystemExit(1) from None

try:
    run_staged(config, lambda: json.loads((stage / 'receipt.json').read_bytes()), repo, job, stage)
except BaseException:
    # The runner already printed its report or refusal. Suppress the traceback.
    raise SystemExit(1) from None
"""


def inventory(commit):
    files = dry_stage.inventory(commit)
    for module in MODULES:
        name = f'exploratory/good_habit/{module}.py'
        files[name] = git('show', f'{commit}:{name}')
    return files


def source_zip(files, commit):
    """A byte-stable archive: sorted names, fixed dates, no compression surprises."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, raw in sorted({**files, 'COMMIT.txt': (commit + '\n').encode('ascii')}.items()):
            archive.writestr(zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)), raw)
    return buffer.getvalue()


def hash_model(folder):
    folder = Path(folder)
    return {path.relative_to(folder).as_posix(): file_sha256(path)
            for path in sorted(folder.rglob('*')) if path.is_file()}


def stage(output, commit, stage_name, jobs, accelerator, model_hashes):
    if (not re.fullmatch(r'[a-f0-9]{40}', commit)
            or git('rev-parse', f'{commit}^{{commit}}').decode().strip() != commit
            or not re.fullmatch(r'[a-z0-9]+(?:[ -][a-z0-9]+)*', stage_name)):
        raise ValueError('provide an exact commit and stage name')
    jobs = plan.select_jobs(jobs)
    check_model_hashes(model_hashes)
    output = Path(output).resolve()
    if 'results' in {part.casefold() for part in output.parts}:
        raise ValueError('use a new staging directory outside results')
    files = inventory(commit)
    binding = dict(
        stage_name=stage_name, repo_commit=commit,
        route=dict(platform=plan.PLATFORM, accelerator=accelerator), jobs=jobs,
        model_source=MODEL_SOURCE, model_sha256=dict(sorted(model_hashes.items())),
        source_sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in sorted(files.items())},
        settings=plan.settings(accelerator),
    )
    if json.loads(json.dumps(binding)) != binding:
        raise ValueError('binding does not survive a JSON round trip')
    digest = binding_digest(binding)
    words = approval_words(binding)
    folder = output / digest[:12]
    folder.mkdir(parents=True, exist_ok=False)
    (folder / 'source.zip').write_bytes(source_zip(files, commit))
    (folder / 'receipt.json').write_text(json.dumps(dict(
        approved=False, approval_words=None, required_approval_words=words, binding=binding),
        indent=2) + '\n', encoding='utf-8')
    descriptions = plan.describe(jobs, commit)
    for job, detail in zip(jobs, descriptions['jobs']):
        code = (NOTEBOOK.replace('BINDING_VALUE', repr(binding)).replace('JOB_VALUE', repr(job))
                .replace('DRIVE_FOLDER_VALUE', repr(plan.DRIVE_FOLDER))
                .replace('STAGE_VALUE', repr(digest[:12])))
        notebook = dict(
            nbformat=4, nbformat_minor=5,
            metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python'),
                          accelerator='GPU', colab=dict(gpuType=accelerator, provenance=[])),
            cells=[dict(id='good-habit-colab', cell_type='code', metadata={}, execution_count=None,
                        outputs=[], source=code.splitlines(keepends=True))])
        name = f'good_habit_{plan.label(job)}.ipynb'.replace('-', '_')
        (folder / name).write_text(json.dumps(notebook, indent=2) + '\n', encoding='utf-8')
        detail.update(notebook=name, drive_job_folder=f'{plan.DRIVE_FOLDER}/{digest[:12]}/{plan.label(job)}',
                      status_file=f'{plan.DRIVE_FOLDER}/{digest[:12]}/{plan.label(job)}/status.json')
    return dict(
        binding=binding, binding_digest=digest, approval_words=words, **descriptions,
        place_in_drive=f'My Drive/{plan.DRIVE_FOLDER}/{digest[:12]}/',
        base_model_in_drive=f'My Drive/{plan.DRIVE_FOLDER}/{plan.MODEL_FOLDER}/',
        upload_files=sorted(path.relative_to(output).as_posix()
                            for path in output.rglob('*') if path.is_file()),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--plan', action='store_true')
    action.add_argument('--hash-model', metavar='FOLDER')
    parser.add_argument('--commit')
    parser.add_argument('--stage-name')
    jobs = {plan.label(job): job for job in plan.JOBS}
    parser.add_argument('--job', action='append', choices=jobs)
    parser.add_argument('--accelerator', choices=plan.ACCELERATORS, default=plan.ACCELERATORS[0])
    parser.add_argument('--model-hashes', help='JSON file made by --hash-model from the Kaggle copy')
    parser.add_argument('--output')
    args = parser.parse_args()
    if args.hash_model:
        print(json.dumps(hash_model(args.hash_model), indent=2))
        return
    if not (args.commit and args.stage_name and args.job and args.model_hashes and args.output):
        parser.error('--plan needs --commit, --stage-name, --job, --model-hashes, and --output')
    result = stage(args.output, args.commit, args.stage_name, [jobs[name] for name in args.job],
                   args.accelerator, json.loads(Path(args.model_hashes).read_bytes()))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
