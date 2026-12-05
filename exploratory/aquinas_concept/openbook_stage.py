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

reason = 'missing or ambiguous mount'
try:
    repo = mounted(binding['source_dataset'], 'COMMIT.txt').parent
    reason = 'source commit mismatch'
    if (repo / 'COMMIT.txt').read_text().strip() != binding['commit']:
        raise ValueError('source commit mismatch')
    reason = 'source hash mismatch'
    for name, digest in binding['source_sha256'].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('source hash mismatch')
    reason = 'missing or invalid receipt mount'
    receipt = json.loads(mounted(binding['receipt_dataset'], 'receipt.json').read_bytes())
    reason = 'runner failed'
    sys.path.insert(0, str(repo))
    from exploratory.aquinas_concept.openbook_run import run
    report = run(binding, receipt, repo, mounted, Path('/kaggle/working') / 'OUTPUT_SLUG')
    print(json.dumps(report))
except BaseException as exc:
    print(json.dumps(dict(status='error', exception_class=type(exc).__name__, reason=reason)), flush=True)
    raise SystemExit(1) from None
"""


def estimate(measurement, allowance_hours):
    seconds, setup = measurement['seconds_per_case']['PACKET'], measurement['setup_seconds']
    if not all(type(value) in (int, float) and math.isfinite(value) and value > 0
               for value in (seconds, setup, allowance_hours)):
        raise ValueError('timing/allowance evidence insufficient')
    # Every condition pays the full PACKET probe, plus 25%; setup repeats per session.
    for sessions in range(1, 5):
        seconds_per_session = max(1800, setup * 1.25) + (360 // sessions) * seconds * 1.25
        if seconds_per_session <= min(TIME_LIMIT, allowance_hours * 3600):
            return dict(sessions=sessions, hours_per_session=seconds_per_session / 3600,
                        hours_total=seconds_per_session * sessions / 3600)
    raise ValueError('STOP for timing: workload exceeds four sessions; new prospective decision required')


def session_plan(measurement, quota_hours):
    validate_quota(quota_hours, measurement['allowance_hours'])
    plan = estimate(measurement, measurement['allowance_hours'])
    # Use only quota actually available now; later sessions occupy separate weeks.
    current_week = min(plan['sessions'], int(quota_hours / plan['hours_per_session']))
    plan['week_offsets'] = [0] * current_week + list(range(1, plan['sessions'] - current_week + 1))
    plan['remaining_quota_hours'] = quota_hours
    plan['allowance_hours'] = measurement['allowance_hours']
    return plan


def validate_quota(quota_hours, allowance_hours):
    if (type(quota_hours) not in (int, float) or not math.isfinite(quota_hours) or quota_hours < 0
            or type(allowance_hours) not in (int, float)
            or not math.isfinite(allowance_hours) or allowance_hours <= 0):
        raise ValueError('quota must be finite and nonnegative; allowance must be finite and positive')
    if quota_hours > allowance_hours:
        raise ValueError('remaining quota exceeds weekly allowance')


def validate_room(report, cap, settings=None):
    expected = [(case['id'], arm) for case, arm in room_queue()]
    probes = report['probes']
    if (report['status'] != 'complete' or report['job'] != 'memory'
            or report['settings'] != (settings or settings_for(cap))
            or report['planned'] != len(expected) or report['completed'] != len(expected)
            or [(row['id'], row['condition']) for row in probes] != expected):
        raise ValueError('memory report must cover the fixed public probes and settings')
    for row in probes:
        generated, eos = row['generated_tokens'], row['eos']
        if row.get('failure') == 'cuda_oom':
            if (row['status'] != 'missing' or generated is not None or eos is not None
                    or row['cap_hit'] is not False or row.get('failed_stage') not in ('prefill', 'decode')
                    or type(row['input_tokens']) is not int or row['input_tokens'] <= 0
                    or not math.isfinite(row['seconds']) or row['seconds'] <= 0):
                raise ValueError('invalid OOM measurement')
            continue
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


def cap_decision(report, cap=768, settings=None):
    validate_room(report, cap, settings)
    failure = 'RUN_1024_CHECK' if cap == 768 else 'STOP'
    if (any(probe.get('failure') == 'cuda_oom' for probe in report['probes'])
            or not all(probe['eos'] for probe in report['probes'])
            or (cap == 768 and report['max_generated_tokens'] > 512)
            or report['malformed'] > 1 or report['max_input_tokens'] + cap > 15360
            or 10 * report['peak_reserved_bytes'] > 9 * report['total_gpu_bytes']):
        return failure
    try:
        estimate(report, TIME_LIMIT / 3600)
    except ValueError:
        return failure
    return 'KEEP_768' if cap == 768 else 'ADOPT_1024'


def record_room_report(path, output, quota_hours, allowance_hours):
    validate_quota(quota_hours, allowance_hours)
    report = json.loads(Path(path).read_bytes())
    if any(field in report for field in ('quota_hours', 'allowance_hours', 'cap_decision')):
        raise ValueError('room report already has a recorded decision or quota')
    cap = report['settings']['max_new_tokens']
    if 'memory_report_commit' in report:
        # A 1024 report that relies on the carried 768 report is decided only by the reviewed code.
        if cap != 1024 or report['memory_report_commit'] != CARRYOVER_768['commit']:
            raise ValueError('only a 1024 report may carry the pinned e9a2ebc1 768 report')
        require_reviewed_destination(report['commit'])
    report.update(quota_hours=quota_hours, allowance_hours=allowance_hours,
                  cap_decision=cap_decision(report, cap))
    with outside_repo(output).open('xb') as stream:
        stream.write(encode(report))
    return report


def load_report(path, commit, joined, cap, settings=None):
    raw = Path(path).read_bytes()
    report = json.loads(raw)
    if report['commit'] != commit or report['joined_prose_sha256'] != joined:
        raise ValueError('memory report must match exact commit and prose')
    if any(field not in report for field in ('quota_hours', 'allowance_hours', 'cap_decision')):
        raise ValueError('memory report must have its recorded quota, allowance and cap decision')
    validate_quota(report['quota_hours'], report['allowance_hours'])
    if report['cap_decision'] != cap_decision(report, cap, settings):
        raise ValueError('memory report decision does not match its recorded probes')
    return report, sha(raw)


PLANNER = 'exploratory/aquinas_concept/openbook_stage.py'
PIN = 'exploratory/aquinas_concept/carryover_pin.json'
# Every repo path the planner and recorder import or read: the openbook package folder (planner,
# runner, inputs, cases, scoring, public examples, packet, pin) and the two names that could shadow
# the namespace package `exploratory` if they appeared.
GUARDED = ('exploratory/aquinas_concept/', 'exploratory/__init__.py', 'exploratory.py')
MODULES = ('openbook_stage', 'openbook_run', 'openbook_inputs', 'openbook_cases', 'openbook_score')


def git_quiet(*args):
    return subprocess.run(['git', *args], cwd=ROOT, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def require_clean_checkout(commit):
    """The planner must run from a clean checkout of exactly the destination commit."""
    import sys
    folder = (ROOT / 'exploratory' / 'aquinas_concept').resolve()
    # The executing planner may be `__main__` (python -m ...), so check its own file directly.
    planner_here = Path(__file__).resolve() == (folder / Path(PLANNER).name)
    # Its dependencies are always imported under their package names.
    dependencies = [sys.modules.get(f'exploratory.aquinas_concept.{name}') for name in MODULES
                    if name != 'openbook_stage']
    head = git('rev-parse', 'HEAD').decode().strip()
    if (head != commit or not planner_here
            or any(module is None or Path(module.__file__).resolve().parent != folder
                   for module in dependencies)
            or git('status', '--porcelain', '--untracked-files=all', '--', *GUARDED).strip()
            or not git_quiet('diff', '--quiet', 'HEAD', '--', *GUARDED)):
        raise ValueError('carryover requires running the planner from a clean checkout of exactly'
                         f' {commit} (HEAD {head}; no modified, staged or untracked files under'
                         f' {", ".join(GUARDED)}); otherwise a fresh 768 room report is required')


def destination_digest(files, planner):
    """Content digest of the reviewed implementation, independent of commit hashes.

    It covers each staged SOURCE file (path and SHA-256): the public probe cases, probe selection
    and prompt construction, the packet, scoring and the runner. It also covers this complete
    planner, which renders the notebook cells, builds the binding and receipt, writes the kernel
    metadata, records room reports and computes the cap decision. The expected value lives in
    carryover_pin.json, which is outside everything the digest covers.
    """
    if set(files) != set(SOURCE):
        raise ValueError('destination bundle must be exactly the staged source files')
    return sha(encode(dict(source_sha256={name: sha(files[name]) for name in SOURCE},
                           planner_sha256={PLANNER: sha(planner)})))


def require_reviewed_destination(commit):
    """Refuse any carryover use unless this clean checkout of `commit` is the reviewed implementation.

    Everything is read from the commit's Git blobs, including the pin; the clean-checkout check
    makes the code actually running identical to those blobs."""
    require_clean_checkout(commit)
    files = {name: git('show', f'{commit}:{name}') for name in SOURCE}
    destination = destination_digest(files, git('show', f'{commit}:{PLANNER}'))
    pin = require_digest(json.loads(git('show', f'{commit}:{PIN}'))['destination_sha256'])
    if destination != pin:
        raise ValueError('destination differs from the reviewed v0.24.138 implementation;'
                         ' a fresh 768 room report at this commit is required')
    return destination


# Prospective carryover (v0.24.138), decided after seeing the e9a2ebc1 room check. That 768 check
# recorded RUN_1024_CHECK (peak reserved 98.9% of the T4). The runner now caps PyTorch's reserved
# memory at 90%, so the 1024 check runs at a later commit. Only this one recorded report, pinned by
# hash and with its original settings (no memory_fraction), may stand in for a same-commit 768 report,
# and only from a clean checkout of the reviewed v0.24.138 implementation. Anything else needs a
# fresh 768 room check.
CARRYOVER_768 = dict(
    commit='e9a2ebc11f461b19907596cd152c812752c91691',
    recorded_report_sha256='ab7bffd3438c24e7a3b41c041dd670a44b5e86dd691d98dc81de041f3b1ecf5b',
    settings=dict(max_new_tokens=768, attention='sdpa', context=16384, prefill_chunk_size=256,
                  order_seed=248017, do_sample=False, num_beams=1, use_cache=True),
    reason='runner memory cap (PyTorch reserved memory limited to 90% of the GPU), v0.24.138')


def load_768_for_1024(path, commit, joined):
    """Return the recorded 768 report, its hash and any carryover fields for a 1024 job."""
    reported = json.loads(Path(path).read_bytes()).get('commit')
    if reported == commit:
        at_768, digest = load_report(path, commit, joined, 768)
        carry = {}
    elif reported != CARRYOVER_768['commit']:
        raise ValueError('memory report must match exact commit and prose')
    else:
        destination = require_reviewed_destination(commit)
        at_768, digest = load_report(path, CARRYOVER_768['commit'], joined, 768,
                                     CARRYOVER_768['settings'])
        if digest != CARRYOVER_768['recorded_report_sha256']:
            raise ValueError('earlier-commit 768 room report does not match its pinned hash')
        carry = dict(memory_report_commit=CARRYOVER_768['commit'],
                     memory_report_reason=CARRYOVER_768['reason'],
                     carryover_destination_sha256=destination)
    require_decision(at_768, 'RUN_1024_CHECK', 1024)
    return at_768, digest, carry


def require_decision(report, required, cap):
    if report['cap_decision'] != required:
        raise ValueError(f"cap decision {report['cap_decision']} does not permit staging at {cap}"
                         f" (requires {required})")


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def stage(output, commit, owner, prose_dataset, paths, hashes, *, counts=None,
          sealed_dataset=None, measurement_path=None, measurement_1024_path=None,
          max_new_tokens=SETTINGS['max_new_tokens'], remaining_quota_hours=None):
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
        if not sealed_dataset or measurement_path is None:
            raise ValueError('science stage requires a sealed mount and a recorded 768 room report')
        counts_bytes = Path(counts).read_bytes()
        manifest = json.loads(counts_bytes)
        if (manifest.get('format') != 'independent-v2' or manifest['cases'] != 120 or manifest['pairs'] != 60
                or manifest['prose_sha256'] != hashes or manifest['joined_prose_sha256'] != joined
                or manifest['packet_sha256'] != PACKET_SHA):
            raise ValueError('sealed manifest mismatch')
        if max_new_tokens == 1024:
            at_768, hash_768, carry = load_768_for_1024(measurement_path, commit, joined)
        else:
            at_768, hash_768 = load_report(measurement_path, commit, joined, 768)
            carry = {}
        extra = dict(sealed_dataset=sealed_dataset,
                     prompts_sha256=require_digest(manifest['sha256']['prompts.json']),
                     counts_sha256=sha(counts_bytes), memory_report_sha256=hash_768, **carry)
        measurement = at_768
        if max_new_tokens == 1024:
            if measurement_1024_path is None:
                raise ValueError('1024 science stage requires a recorded 1024 room report')
            measurement, hash_1024 = load_report(measurement_1024_path, commit, joined, 1024)
            if (measurement.get('memory_report_sha256') != hash_768
                    or measurement.get('memory_report_commit') != carry.get('memory_report_commit')):
                raise ValueError('1024 room report must bind the recorded 768 room report')
            require_decision(measurement, 'ADOPT_1024', 1024)
            extra['memory_report_1024_sha256'] = hash_1024
        else:
            require_decision(at_768, 'KEEP_768', 768)
            if measurement_1024_path is not None:
                raise ValueError('768 science stage uses only the 768 room report')
        quota = measurement['quota_hours'] if remaining_quota_hours is None else remaining_quota_hours
        validate_quota(quota, measurement['allowance_hours'])
        plan = session_plan(measurement, quota)
        extra['timing_plan'] = plan
        jobs = ['main'] if plan['sessions'] == 1 else [f'part-{i}' for i in range(1, plan['sessions'] + 1)]
    else:
        if remaining_quota_hours is not None:
            raise ValueError('staging quota applies only to science sessions')
        if sealed_dataset is not None or measurement_1024_path is not None:
            raise ValueError('memory job uses only the public probes and the frozen texts')
        if max_new_tokens == 1024:
            if measurement_path is None:
                raise ValueError('1024 room check requires a recorded 768 room report')
            _, hash_768, carry = load_768_for_1024(measurement_path, commit, joined)
            extra = dict(memory_report_sha256=hash_768, **carry)
        elif measurement_path is not None:
            raise ValueError('768 room check needs no prior report')
        jobs = ['memory']
    source_slug = f'aquinas-source-{commit[:12]}'
    source_dataset = f'{owner}/{source_slug}'
    if len(set([*handles, source_dataset, WHEELS])) != len(handles) + 2:
        raise ValueError('private input mounts must be distinct')
    output = outside_repo(output)
    output.mkdir(parents=True, exist_ok=False)
    # Kaggle archives each top-level directory without its own name.
    # The local wrapper preserves exploratory/ when that archive is flattened.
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
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--plan', action='store_true')
    mode.add_argument('--record-room-report', type=Path,
                      help='raw report.json, paired with the remaining quota at room-check completion')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--commit')
    parser.add_argument('--owner')
    parser.add_argument('--prose-dataset')
    for name in ('grounding', 'cases'):
        parser.add_argument(f'--{name}', type=Path)
        parser.add_argument(f'--{name}-sha256')
    parser.add_argument('--counts', type=Path)
    parser.add_argument('--sealed-dataset')
    parser.add_argument('--measurement', type=Path, help='768-token room report')
    parser.add_argument('--measurement-1024', type=Path, help='optional 1024-token room report')
    parser.add_argument('--quota-hours', type=float)
    parser.add_argument('--allowance-hours', type=float)
    parser.add_argument('--remaining-quota-hours', type=float,
                        help='optional staging quota reading, used only for science session weeks')
    parser.add_argument('--max-new-tokens', type=int, choices=(768, 1024), default=768)
    args = parser.parse_args()
    if args.record_room_report is not None:
        if args.quota_hours is None or args.allowance_hours is None:
            parser.error('--record-room-report requires --quota-hours and --allowance-hours at check completion')
        if args.remaining_quota_hours is not None:
            parser.error('--remaining-quota-hours applies only to science staging')
        report = record_room_report(args.record_room_report, args.output, args.quota_hours, args.allowance_hours)
        print(report['cap_decision'])
        return
    if not all((args.commit, args.owner, args.prose_dataset, args.grounding,
                args.grounding_sha256, args.cases, args.cases_sha256)):
        parser.error('--plan requires commit, owner, prose dataset, both prose paths and their hashes')
    if args.quota_hours is not None or args.allowance_hours is not None:
        parser.error('--quota-hours and --allowance-hours are recorded with --record-room-report and read from reports in --plan')
    result = stage(args.output, args.commit, args.owner, args.prose_dataset,
                   dict(zip(PROSE_FILES, (args.grounding, args.cases))),
                   dict(zip(PROSE_FILES, (args.grounding_sha256, args.cases_sha256))),
                   counts=args.counts, sealed_dataset=args.sealed_dataset,
                   measurement_path=args.measurement, measurement_1024_path=args.measurement_1024,
                   max_new_tokens=args.max_new_tokens, remaining_quota_hours=args.remaining_quota_hours)
    print(encode(result).decode(), end='')


if __name__ == '__main__':
    main()
