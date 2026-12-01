"""Receipt-gated Modal launcher for the authority wording check and its dry run."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import uuid
import zipfile

from exploratory.audit_tool import audit
from exploratory.audit_tool.modal_adapter import ROOT, verify_checkpoint
from exploratory.audit_tool.step4 import WEIGHTS_VOLUME, launch_guard

from . import authority_wording_v024125 as wording, modal_backend as modal_l2
from . import seed2_v02482 as seed2
from .guard import LaunchGuard, inventory_hash, verify_execution_commit, weight_verification
from .seed2_backend_v02482 import checkpoints, output_folder_ready

APP = 'taa-authority-wording-v024125'
LEDGER = 'taa-authority-wording-v024125-once'
CLAIMS = {mode: f'authority-wording/{mode}/once' for mode in wording.CAPS}
EVIDENCE = 'taa-authority-wording-v024125-evidence'
TRAINING_COMMIT = 'c3a8bf05950e38cb6c26002b991c75f56ccb5506'
TRAINING_SHA256 = 'e8ec4aa0cc00f8662221bf77e7a77631024fdeb9fa5863dae17c48b9944673f4'
Journal = modal_l2.Journal


def load_training_report(raw):
    if hashlib.sha256(raw).hexdigest() != TRAINING_SHA256:
        raise ValueError('pinned seed 2 training report SHA-256 required')
    report = json.loads(raw)
    if (report.get('commit') != TRAINING_COMMIT or report.get('private_volume') != seed2.training.PRIVATE
            or not seed2.training_passed(report)):
        raise ValueError('pinned seed 2 pair must have trained as specified')
    return report


def inventory(report, mode):
    arm = wording.ADAPTERS[mode]
    entry = checkpoints(report)[arm]
    if entry['adapter']['path'] != f'science/{arm}/final':
        raise ValueError('exact final seed 2 adapter required')
    return {arm: entry}


def expected(commit, raw, mode):
    if not re.fullmatch('[0-9a-f]{40}', commit) or commit == TRAINING_COMMIT:
        raise ValueError('full new execution commit required')
    report = load_training_report(raw)
    cap = wording.CAPS[mode]
    label = 'check dry run' if mode == 'dry-run' else 'check'
    return dict(
        commit=commit, block='l2', mode=mode, authority_cells=wording.plan(mode),
        l2_asset_sha256=hashlib.sha256(wording.l2.ASSET.read_bytes()).hexdigest(),
        inventory_sha256=inventory_hash(inventory(report, mode)),
        private_volume=seed2.training.PRIVATE,
        training_report_commit=TRAINING_COMMIT, training_report_sha256=TRAINING_SHA256,
        dollar_cap=cap, backend_settings=modal_l2.settings(cap, 'l2'),
        approval_text=f'Approve authority wording {label} at {commit} up to ${cap:.2f}.',
    )


def validate(receipt, raw, commit, mode, now=None):
    required = expected(commit, raw, mode)
    if any(receipt.get(key) != value for key, value in required.items()):
        raise ValueError('authority wording receipt binding mismatch')
    approval_id = receipt.get('approval_id')
    if (receipt.get('approved_by') != 'Chris Lahn' or not isinstance(approval_id, str)
            or not approval_id.strip()):
        raise ValueError('explicit owner exact-commit approval required')
    if not re.fullmatch('[0-9a-f]{64}', receipt.get('archive_sha256', '')):
        raise ValueError('approved archive SHA-256 required')
    seed2.training.window(now)
    report = load_training_report(raw)
    dashboard = receipt['dashboard']
    if dashboard.get('attested_by') != 'Chris Lahn' or not dashboard.get('attestation', '').strip():
        raise ValueError('owner dashboard attestation required')
    observed = seed2.timestamp(dashboard['read_at_utc'])
    if not seed2.timestamp(report['completed_at_utc']) < observed <= (now or datetime.now(timezone.utc)):
        raise ValueError('dashboard reading must be after training and not in the future')
    spent, headroom = dashboard['training_actual_usd'], dashboard['remaining_headroom_usd']
    if any(type(value) not in (int, float) or not math.isfinite(value) or value < 0
           for value in (spent, headroom)):
        raise ValueError('finite nonnegative dashboard amounts required')
    if spent >= seed2.TRAINING_CAP or headroom < required['dollar_cap']:
        raise ValueError('training cap reached or mode headroom insufficient')
    return report


def execute(receipt, source_commit, run_id, journal, clock=time.monotonic):
    started = clock()
    mode = receipt['mode']
    raw = Path('/opt/training-report.json').read_bytes()
    report = validate(receipt, raw, source_commit, mode)
    if weight_verification('/weights') is not None:
        raise ValueError('pinned weights unavailable')
    bound = inventory(report, mode)
    paths = {arm: verify_checkpoint('/adapters', arm, report['adapter_plan']) for arm in bound}
    binding = expected(source_commit, raw, mode)
    guard = LaunchGuard(
        receipt, binding, bound,
        lambda rows: journal(dict(event='attempt_ledger', attempts=rows)),
        owner_approved=True,
    )
    guard.before_cell = lambda: modal_l2.may_start(clock() - started, binding['backend_settings'])
    runtime = audit.module(ROOT / 'scripts/study_d_gemma_runtime_v02416.py', 'authority_serving_template')
    from vllm import LLM
    from vllm.lora.request import LoRARequest
    backend = modal_l2.Backend(LLM(**seed2.training.ENGINE), runtime, paths, journal, LoRARequest)

    def verify(commit):
        if commit != source_commit:
            raise ValueError('source archive commit mismatch')

    try:
        wording.run(mode, bound, guard, backend,
                    lambda row: journal(dict(event='cell', row=row)), verify, clock)
    finally:
        journal(dict(event='stage_end', mode=mode, run_id=run_id,
                     reserved=guard.reserved, elapsed=clock() - started))


def submit(app, worker, ledger, receipt, run_id, output):
    mode = receipt['mode']
    fingerprint = hashlib.sha256(json.dumps(receipt, sort_keys=True, allow_nan=False).encode()).hexdigest()
    with app.run(detach=True):
        if not ledger.put(CLAIMS[mode], dict(run_id=run_id, fingerprint=fingerprint,
                          reserved=wording.CAPS[mode]), skip_if_exists=True):
            raise ValueError('authority wording mode already attempted; no resume or rerun')
        call = worker.spawn(receipt, run_id)
        with Path(output).open('x', encoding='utf-8') as stream:
            json.dump(dict(mode=mode, run_id=run_id, app_id=app.app_id,
                           function_call_id=call.object_id), stream)


def launch(receipt, archive, output, report_file):
    import modal

    image = (modal.Image.debian_slim(python_version='3.12')
             .pip_install('vllm==0.31.0', 'transformers==5.10.4', 'huggingface_hub==1.31.0',
                          'nvidia-ml-py==13.580.82', 'peft==0.21.2', 'accelerate==1.15.0')
             .env({'HF_HUB_DISABLE_TELEMETRY': '1', 'VLLM_NO_USAGE_STATS': '1',
                   'VLLM_USE_FLASHINFER_SAMPLER': '0', 'OMP_NUM_THREADS': '2',
                   'HF_HOME': '/weights', 'HF_HUB_OFFLINE': '1'})
             .add_local_file(str(archive), '/opt/source.zip', copy=True)
             .add_local_file(str(report_file), '/opt/training-report.json', copy=True))
    app = modal.App(APP)
    evidence = modal.Volume.from_name(EVIDENCE, create_if_missing=True)
    private = modal.Volume.from_name(seed2.training.PRIVATE).read_only()
    weights = modal.Volume.from_name(WEIGHTS_VOLUME).read_only()
    config = modal_l2.settings(wording.CAPS[receipt['mode']], 'l2')

    @app.function(image=image, gpu='A100-80GB', cpu=(2, 2), memory=(65536, 65536),
                  timeout=config['timeout'], startup_timeout=modal_l2.STARTUP_SECONDS,
                  scaledown_window=modal_l2.IDLE, retries=0, max_containers=1,
                  single_use_containers=True, serialized=True,
                  volumes={'/weights': weights, '/adapters': private, '/results': evidence})
    def worker(payload, run_id):
        import sys

        if hashlib.sha256(Path('/opt/source.zip').read_bytes()).hexdigest() != payload['archive_sha256']:
            raise ValueError('source archive mismatch')
        with zipfile.ZipFile('/opt/source.zip') as source:
            source.extractall('/opt/repo')
        sys.path.insert(0, '/opt/repo')
        from exploratory.step4_harness.authority_backend_v024125 import Journal, execute
        journal = Journal(Path('/results') / run_id, evidence.commit)
        journal(dict(event='launch', receipt=payload, run_id=run_id))
        try:
            execute(payload, payload['commit'], run_id, journal)
        except BaseException as exc:
            journal(dict(event='failure', error=type(exc).__name__))
            raise
        finally:
            evidence.commit()

    ledger = modal.Dict.from_name(LEDGER, create_if_missing=True)
    submit(app, worker, ledger, receipt, uuid.uuid4().hex, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', required=True, choices=wording.CAPS)
    parser.add_argument('--training-report', required=True, type=Path)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--confirm-owner-approval', action='store_true')
    args = parser.parse_args()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    asset = wording.l2.ASSET.relative_to(ROOT).as_posix()
    committed = subprocess.check_output(['git', 'show', f'{commit}:{asset}'], cwd=ROOT)
    if wording.l2.ASSET.read_bytes() != committed:
        parser.error('use an LF checkout matching the committed L2 asset bytes')
    raw = args.training_report.read_bytes()
    print(json.dumps(expected(commit, raw, args.mode), indent=2))
    if not args.receipt:
        return
    if not args.confirm_owner_approval or not args.output or args.output.exists():
        parser.error('explicit owner approval confirmation and fresh output required')
    if not output_folder_ready(args.output):
        parser.error('output folder must already exist and be writable')
    receipt = json.loads(args.receipt.read_bytes())
    validate(receipt, raw, commit, args.mode)
    verify_execution_commit(commit)
    launch_guard(True, os.environ)
    with tempfile.TemporaryDirectory() as temporary:
        archive = Path(temporary) / 'source.zip'
        subprocess.run(['git', 'archive', '--format=zip', '-o', str(archive), commit],
                       cwd=ROOT, check=True)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != receipt['archive_sha256']:
            raise ValueError('approved archive SHA-256 required')
        report_file = Path(temporary) / 'training-report.json'
        report_file.write_bytes(raw)
        launch(receipt, archive, args.output, report_file)


if __name__ == '__main__':
    main()
