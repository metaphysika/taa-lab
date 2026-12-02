"""Write local private Kaggle staging artifacts. This CLI cannot upload or launch."""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess

from .openbook_inputs import (PACKET, PACKET_SHA, PROSE_FILES, ROOT, encode, outside_repo,
                             prose, require_digest, sha)
from .openbook_run import (MODEL, SETTINGS, TIME_LIMIT, WHEELS, approval, room_metrics,
                           room_queue, settings_for)

SOURCE = tuple('exploratory/aquinas_concept/' + name for name in (
    'openbook_cases.py', 'openbook_public_examples.json', 'openbook_inputs.py', 'openbook_score.py', 'openbook_run.py', PACKET))
NOTEBOOK = """import hashlib
import json
import os
from pathlib import Path
import sys

binding = BINDING
root = Path('/kaggle/input')
os.environ.update(CUDA_VISIBLE_DEVICES='0', HF_HUB_OFFLINE='1',
                  TRANSFORMERS_OFFLINE='1', HF_DATASETS_OFFLINE='1')

def mounted(ref, filename):
    owner, slug = ref.split('/')
    found = [path for path in (root / slug / filename,
             root / 'datasets' / owner / slug / filename) if path.is_file()]
    if len(found) != 1:
        raise ValueError('missing or ambiguous mount')
    return found[0]

try:
    repo = mounted(binding['source_dataset'], 'taa-lab/COMMIT.txt').parent
    if (repo / 'COMMIT.txt').read_text().strip() != binding['commit']:
        raise ValueError('source commit mismatch')
    for name, digest in binding['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('source hash mismatch')
    receipt = json.loads(mounted(binding['receipt_dataset'], 'receipt.json').read_bytes())
    sys.path.insert(0, str(repo))
    from exploratory.aquinas_concept.openbook_run import run
    report = run(binding, receipt, repo, mounted, Path('/kaggle/working') / 'OUTPUT_SLUG')
    print(json.dumps(report))
except BaseException as exc:
    print(json.dumps(dict(status='error', exception_class=type(exc).__name__)), flush=True)
    raise SystemExit(1) from None
"""


def estimate(measurement, quota_hours):
    seconds, setup = measurement['seconds_per_case']['PACKET'], measurement['setup_seconds']
    peak, capacity = measurement['peak_reserved_bytes'], measurement['total_gpu_bytes']
    if (not all(math.isfinite(value) and value > 0 for value in
                (seconds, setup, peak, capacity, quota_hours))
            or 10 * peak > 9 * capacity):
        raise ValueError('memory headroom or timing/quota evidence insufficient')
    # Charge the full PACKET probe to every condition. Reserve 25% on each case.
    for sessions in (1, 2):
        seconds_per_session = max(1800, setup * 1.25) + (360 // sessions) * seconds * 1.25
        if seconds_per_session <= TIME_LIMIT and seconds_per_session * sessions <= quota_hours * 3600:
            return dict(sessions=sessions, hours_per_session=seconds_per_session / 3600,
                        hours_total=seconds_per_session * sessions / 3600)
    raise ValueError('workload exceeds both session layouts or remaining weekly quota')


def validate_room(report, cap):
    expected = [(case['id'], arm) for case, arm in room_queue()]
    probes = report['probes']
    if (report['status'] != 'complete' or report['job'] != 'memory'
            or report['settings'] != settings_for(cap)
            or report['planned'] != len(expected) or report['completed'] != len(expected)
            or [(row['id'], row['condition']) for row in probes] != expected):
        raise ValueError('memory report must cover the fixed public probes and settings')
    for row in probes:
        generated, eos = row['generated_tokens'], row['eos']
        if (type(generated) is not int or not 0 <= generated <= cap or type(eos) is not bool
                or type(row['input_tokens']) is not int or row['input_tokens'] <= 0
                or not math.isfinite(row['seconds']) or row['seconds'] <= 0):
            raise ValueError('invalid probe measurements')
        truncated = generated == cap and not eos
        if (row['cap_hit'] is not truncated
                or row['status'] not in (('truncated',) if truncated else ('valid', 'malformed'))):
            raise ValueError('inconsistent probe classification')
    if any(report[field] != value for field, value in room_metrics(probes).items()):
        raise ValueError('inconsistent room report totals')
    gpu_fields = ('peak_allocated_bytes', 'peak_reserved_bytes', 'total_gpu_bytes')
    allocated, reserved, capacity = (report[field] for field in gpu_fields)
    if (any(type(report[field]) is not int for field in gpu_fields)
            or not 0 < allocated <= reserved <= capacity
            or not math.isfinite(report['setup_seconds']) or report['setup_seconds'] <= 0):
        raise ValueError('invalid setup time or GPU measurements')


def cap_decision(at_768, quota_hours, at_1024=None):
    def passes(report, cap):
        validate_room(report, cap)
        if (not all(probe['eos'] for probe in report['probes'])
                or (cap == 768 and report['max_generated_tokens'] > 512)
                or report['malformed'] > 1 or report['max_input_tokens'] + cap > 15360):
            return False
        try:
            estimate(report, quota_hours)
        except ValueError:
            return False
        return True

    if passes(at_768, 768):
        return 'KEEP_768'
    if at_1024 is None:
        return 'RUN_1024_CHECK'
    return 'ADOPT_1024' if passes(at_1024, 1024) else 'STOP'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def stage(output, commit, owner, prose_dataset, paths, hashes, *, counts=None,
          sealed_dataset=None, measurement_path=None, measurement_1024_path=None, quota_hours=None,
          max_new_tokens=SETTINGS['max_new_tokens']):
    settings = settings_for(max_new_tokens)
    matched = prose(paths, hashes)
    joined = sha(matched.encode())
    handles = [prose_dataset] + ([sealed_dataset] if sealed_dataset else [])
    if (not re.fullmatch('[a-f0-9]{40}', commit)
            or git('rev-parse', commit + '^{commit}').decode().strip() != commit
            or not re.fullmatch('[a-z0-9_-]+', owner)
            or any(not re.fullmatch('[a-z0-9_-]+/[a-z0-9_-]+', handle) for handle in handles)):
        raise ValueError('exact commit and valid private dataset handles required')
    files = {name: git('show', f'{commit}:{name}') for name in SOURCE}
    if sha(files[SOURCE[-1]]) != PACKET_SHA:
        raise ValueError('commit contains unexpected packet bytes')
    plan = None
    extra = {}
    if counts is not None:
        if not sealed_dataset or measurement_path is None or quota_hours is None:
            raise ValueError('science stage requires sealed mount, memory report, and weekly quota')
        counts_bytes = Path(counts).read_bytes()
        manifest = json.loads(counts_bytes)
        if (manifest.get('format') != 'independent-v2' or manifest['cases'] != 120 or manifest['pairs'] != 60
                or manifest['prose_sha256'] != hashes or manifest['joined_prose_sha256'] != joined
                or manifest['packet_sha256'] != PACKET_SHA):
            raise ValueError('sealed manifest mismatch')
        def load_report(path):
            raw = Path(path).read_bytes()
            report = json.loads(raw)
            if report['commit'] != commit or report['joined_prose_sha256'] != joined:
                raise ValueError('memory report must match exact commit and prose')
            return report, sha(raw)

        at_768, hash_768 = load_report(measurement_path)
        at_1024 = None
        if measurement_1024_path is not None:
            at_1024, hash_1024 = load_report(measurement_1024_path)
        decision = cap_decision(at_768, quota_hours, at_1024)
        required_decision = 'KEEP_768' if max_new_tokens == 768 else 'ADOPT_1024'
        if decision != required_decision:
            raise ValueError(f'cap decision {decision} does not permit staging at {max_new_tokens}')
        measurement = at_768 if max_new_tokens == 768 else at_1024
        plan = estimate(measurement, quota_hours)
        jobs = ['main'] if plan['sessions'] == 1 else ['part-1', 'part-2']
        extra = dict(sealed_dataset=sealed_dataset,
                     prompts_sha256=require_digest(manifest['sha256']['prompts.json']),
                     counts_sha256=sha(counts_bytes), memory_report_sha256=hash_768,
                     timing_plan=plan)
        if decision == 'ADOPT_1024':
            extra['memory_report_1024_sha256'] = hash_1024
    elif any(value is not None for value in (sealed_dataset, measurement_path,
                                             measurement_1024_path, quota_hours)):
        raise ValueError('memory job uses only the public probes and the frozen texts')
    else:
        jobs = ['memory']
    source_slug = f'aquinas-source-{commit[:12]}'
    source_dataset = f'{owner}/{source_slug}'
    if len(set([*handles, source_dataset, WHEELS])) != len(handles) + 2:
        raise ValueError('private input mounts must be distinct')
    output = outside_repo(output)
    output.mkdir(parents=True, exist_ok=False)
    repo = output / source_slug / 'taa-lab'
    repo.mkdir(parents=True)
    (repo / 'COMMIT.txt').write_bytes(commit.encode() + b'\n')
    for name, data in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def metadata(slug):
        folder = output / slug
        folder.mkdir(exist_ok=True)
        (folder / 'dataset-metadata.json').write_bytes(encode(
            dict(id=f'{owner}/{slug}', title=slug, licenses=[dict(name='other')], isPrivate=True)))
        return folder

    metadata(source_slug)
    report = dict(source_dataset=source_dataset, timing=plan, jobs=[],
                  separate_private_uploads={prose_dataset: list(PROSE_FILES)})
    if sealed_dataset:
        report['separate_private_uploads'][sealed_dataset] = ['prompts.json']
    for job in jobs:
        suffix = sha(encode([commit, job, prose_dataset, hashes, settings, extra]))[:12]
        slug = f'aquinas-{job}-{suffix}'
        receipt_slug = f'{slug}-receipt'
        receipt_dataset = f'{owner}/{receipt_slug}'
        datasets = [source_dataset, receipt_dataset, WHEELS, *handles]
        if len(set(datasets)) != len(datasets):
            raise ValueError('receipt mount must be distinct')
        binding = dict(job=job, commit=commit, model=MODEL, wheels=WHEELS, settings=settings,
                       source_dataset=source_dataset, receipt_dataset=receipt_dataset,
                       source_sha256={name: sha(data) for name, data in files.items()},
                       prose_dataset=prose_dataset, prose_sha256=hashes,
                       joined_prose_sha256=joined, **extra)
        words = approval(binding)
        (metadata(receipt_slug) / 'receipt.json').write_bytes(encode(
            dict(approved=False, approval_words=None, required_approval_words=words, binding=binding)))
        folder = output / slug
        folder.mkdir()
        code = NOTEBOOK.replace('OUTPUT_SLUG', slug).replace('binding = BINDING', f'binding = {binding!r}')
        notebook = dict(nbformat=4, nbformat_minor=5,
                        metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
                        cells=[dict(id='aquinas-openbook', cell_type='code', metadata={},
                                    execution_count=None, outputs=[], source=code.splitlines(keepends=True))])
        (folder / 'aquinas.ipynb').write_bytes(encode(notebook))
        (folder / 'kernel-metadata.json').write_bytes(encode(dict(
            id=f'{owner}/{slug}', title=slug, code_file='aquinas.ipynb', language='python',
            kernel_type='notebook', is_private=True, enable_gpu=True, enable_internet=False,
            dataset_sources=datasets, model_sources=[MODEL])))
        report['jobs'].append(dict(kernel=f'{owner}/{slug}', approval_words=words, binding=binding))
    report['local_upload_files'] = sorted(path.relative_to(output).as_posix()
                                          for path in output.rglob('*') if path.is_file())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--owner', required=True)
    parser.add_argument('--prose-dataset', required=True)
    for name in ('grounding', 'cases'):
        parser.add_argument(f'--{name}', type=Path, required=True)
        parser.add_argument(f'--{name}-sha256', required=True)
    parser.add_argument('--counts', type=Path)
    parser.add_argument('--sealed-dataset')
    parser.add_argument('--measurement', type=Path, help='768-token room report')
    parser.add_argument('--measurement-1024', type=Path, help='optional 1024-token room report')
    parser.add_argument('--quota-hours', type=float)
    parser.add_argument('--max-new-tokens', type=int, choices=(768, 1024), default=768)
    args = parser.parse_args()
    result = stage(args.output, args.commit, args.owner, args.prose_dataset,
                   dict(zip(PROSE_FILES, (args.grounding, args.cases))),
                   dict(zip(PROSE_FILES, (args.grounding_sha256, args.cases_sha256))),
                   counts=args.counts, sealed_dataset=args.sealed_dataset,
                   measurement_path=args.measurement, measurement_1024_path=args.measurement_1024,
                   quota_hours=args.quota_hours,
                   max_new_tokens=args.max_new_tokens)
    print(encode(result).decode(), end='')


if __name__ == '__main__':
    main()
