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
from .colab_runner import (approval_words, binding_digest, check_model_hashes, file_sha256,
                           plain_files)

MODULES = ('colab_run', 'colab_runner')
# Runs in the new Python process. Before anything from the bundle is imported, every
# top-level package folder of the bundle must resolve to the verified folder and nowhere
# else, so an installed package of the same name cannot run in its place.
CHILD = '''import importlib.util, json, os, sys
repo = os.path.realpath(sys.argv[1])
sys.path.insert(0, repo)
for name in sorted(os.listdir(repo)):
    if not os.path.isdir(os.path.join(repo, name)):
        continue
    spec = importlib.util.find_spec(name)
    places = list(spec.submodule_search_locations or []) if spec else []
    if [os.path.realpath(place) for place in places] != [os.path.join(repo, name)]:
        print(json.dumps(dict(status='error', exception_class='ImportError', last_phase='source',
                              report_unavailable='another_package_shadows_the_verified_source')),
              flush=True)
        raise SystemExit(1)
from exploratory.good_habit.colab_runner import main
main(sys.argv[2])
'''
NOTEBOOK = """import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
config = BINDING_VALUE
job = JOB_VALUE
DRIVE = Path('/content/drive/MyDrive')
CHILD = CHILD_VALUE

# The GPU is checked before Drive is touched, so a runtime Colab gave out in place of the
# approved one (a T4 when no L4 was free, 2026-12-01) makes no job folder and uses up nothing.
try:
    query = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                           capture_output=True, text=True, check=False)
    gpus = [line.strip() for line in query.stdout.splitlines() if line.strip()] if query.returncode == 0 else []
except OSError:
    gpus = []
if len(gpus) != 1 or gpus[0] not in config['settings']['gpu_names']:
    print(json.dumps(dict(status='refused', reason='wrong_gpu', gpus=gpus,
                          approved=config['settings']['gpu_names'])), flush=True)
    print('Nothing was started. Disconnect and delete this runtime, then connect to an approved GPU.')
    raise SystemExit(1)

try:
    from google.colab import drive
    drive.mount('/content/drive')
    stage = DRIVE / DRIVE_FOLDER_VALUE / STAGE_VALUE
    receipt = json.loads((stage / 'receipt.json').read_bytes())
    if receipt.get('approved') is not True or receipt.get('binding') != config:
        raise ValueError('an approved receipt for this exact binding is required')
    wanted = dict(config['source_sha256'])
    wanted['COMMIT.txt'] = hashlib.sha256((config['repo_commit'] + chr(10)).encode('ascii')).hexdigest()
    files = {}
    with zipfile.ZipFile(stage / 'source.zip') as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)) or set(names) != set(wanted):
            raise ValueError('source archive file list mismatch')
        for entry in entries:
            name = entry.filename
            kind = (entry.external_attr >> 16) & 0o170000
            if (entry.is_dir() or name.startswith('/') or chr(92) in name or ':' in name
                    or '..' in name.split('/') or kind not in (0, 0o100000)):
                raise ValueError('source archive entry is not a plain file')
            raw = archive.read(entry)
            if hashlib.sha256(raw).hexdigest() != wanted[name]:
                raise ValueError('public source hash mismatch')
            files[name] = raw
    # A new folder every time, holding only verified bytes, run by a new Python process:
    # nothing from an earlier bundle or from this notebook's memory can be imported.
    fresh = Path(tempfile.mkdtemp(prefix='taa-lab-'))
    repo = fresh / 'repo'
    for name, raw in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    launch = fresh / 'launch.json'
    launch.write_text(json.dumps(dict(binding=config, job=job, repo=str(repo), stage_dir=str(stage))))
    child = subprocess.Popen([sys.executable, '-I', '-B', '-c', CHILD, str(repo), str(launch)],
                             cwd=str(fresh), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
except KeyboardInterrupt:
    # An interrupt here may land just as the child is created, so nothing can be said about
    # whether it is running. The person deletes the runtime before anything else.
    print(json.dumps(dict(status='error', exception_class='KeyboardInterrupt', last_phase='launch',
                          report_unavailable='interrupted_during_launch_child_state_unknown')), flush=True)
    raise SystemExit(1) from None
except BaseException as exc:
    print(json.dumps(dict(status='error', exception_class=type(exc).__name__, last_phase='source',
                          report_unavailable='runner_not_entered')), flush=True)
    raise SystemExit(1) from None

# This job is public, so the child's output is shown as it is.
# From here on, an interrupt of this cell is passed on to the child.
while True:
    try:
        for line in child.stdout:
            print(line, end='', flush=True)
        code = child.wait()
        break
    except KeyboardInterrupt:
        child.send_signal(signal.SIGINT)
if code != 0:
    raise SystemExit(code)   # 3: complete, but a final write failed; see report.json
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
    return {name: file_sha256(folder / name) for name in sorted(plain_files(folder))}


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
                .replace('CHILD_VALUE', repr(CHILD))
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
        job_folder = f'{plan.DRIVE_FOLDER}/{digest[:12]}/{plan.label(job)}.<session id>'
        detail.update(notebook=name, drive_job_folder=job_folder,
                      status_file=f'{job_folder}/status.json')
    return dict(
        binding=binding, binding_digest=digest, approval_words=words, **descriptions,
        place_in_drive=f'My Drive/{plan.DRIVE_FOLDER}/{digest[:12]}/',
        base_model_in_drive=f'My Drive/{plan.DRIVE_FOLDER}/{plan.MODEL_FOLDER}/',
        # Only the files this call wrote. Anything else in the output folder is not ours to list.
        upload_files=sorted(path.relative_to(output).as_posix()
                            for path in folder.iterdir() if path.is_file()),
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
    parser.add_argument('--accelerator', choices=sorted(plan.ACCELERATORS), default='L4')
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
