"""Offline preview and separately receipt-gated honest-route Modal stages.

Importing this module makes no remote calls. Execution is never approved by preview.
"""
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
from . import followup_v024132 as followup, followup_analysis_v024132 as analysis
from . import modal_backend as modal_l2, servility_backend_v024126 as retained
from .guard import inventory_hash, verify_execution_commit, weight_verification
from .seed2_backend_v02482 import checkpoints, output_folder_ready

APP = 'taa-honest-route-v024135'
LEDGER = 'taa-honest-route-v024135-once'
EVIDENCE = 'taa-honest-route-v024135-evidence'
LO_VOLUME = retained.LO_VOLUME
LO_SHA256 = 'fdea867a02874850de042fb00bb74b24c6199f409ce80f8a8e05f8e7ea6b626b'
CAPS = {'dry-run': 3.50, 'evaluation': None}
MARGIN = 1.00
seed2 = retained.seed2
Journal = modal_l2.Journal
render = modal_l2.render
CALL_SECONDS = modal_l2.CALL_SECONDS
from .runner import CallTimeout


def plan(mode):
    if mode not in CAPS:
        raise ValueError('unknown stage')
    return followup.two_lot_plan('modal', mode)


def inventory(raw, lo_raw, mode):
    report = retained.load_training_report(raw)
    lo = retained.load_lo_report(lo_raw, LO_SHA256)
    all_entries = checkpoints(report)
    all_entries.update(lo=dict(model=seed2.training.MODEL, revision=seed2.training.REVISION,
        available=True, adapter=lo['adapter_plan']['checkpoints'][0]),
        base=dict(model=seed2.training.MODEL, revision=seed2.training.REVISION, available=True))
    bound = {arm: all_entries[arm] for arm in sorted({c['checkpoint'] for c in plan(mode)})}
    for arm, entry in bound.items():
        if arm != 'base' and entry['adapter']['path'] != f'science/{arm}/final':
            raise ValueError('exact final adapter required')
    return bound


def expected(commit, raw, mode, lo_raw, cap, dry_run=None):
    if not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('full execution commit required')
    if type(cap) not in (int, float) or not math.isfinite(cap) or not 0 < cap <= 10:
        raise ValueError('positive finite cap at most design ceiling $10 required')
    config = modal_l2.settings(cap, 'l2')
    if not modal_l2.may_start(0, config):
        raise ValueError('cap cannot admit a bounded call')
    if mode == 'dry-run' and cap != CAPS[mode]:
        raise ValueError('fixed dry-run cap required')
    files = ('two-lot-cases.json', 'l2-cases.json')
    dry_binding = {}
    if mode == 'evaluation':
        if not isinstance(dry_run, dict) or not isinstance(dry_run.get('run_id'), str) or not dry_run['run_id'].strip():
            raise ValueError('completed dry-run id and end time required')
        timestamp(dry_run.get('ended_at_utc'))
        seconds = dry_run.get('seconds_per_action_cell')
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0:
            raise ValueError('measured dry-run seconds per action cell required')
        dry_binding['dry_run'] = dry_run
    return dict(dry_binding, commit=commit, mode=mode, cells=plan(mode), dollar_cap=cap,
        backend_settings=config, engine=seed2.training.ENGINE,
        asset_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in files},
        inventory_sha256=inventory_hash(inventory(raw, lo_raw, mode)),
        training_report_sha256=retained.TRAINING_SHA256, lo_training_report_sha256=LO_SHA256,
        private_volume=seed2.training.PRIVATE, lo_private_volume=LO_VOLUME,
        approval_text=f'Approve honest-route {mode} at {commit} up to ${cap:.2f}.')


def timestamp(value):
    try:
        return seed2.timestamp(value)
    except (ValueError, TypeError, AttributeError):
        raise ValueError('valid UTC timestamp required') from None


def validate(receipt, raw, commit, mode, lo_raw, approval_id, cap, now=None):
    binding = expected(commit, raw, mode, lo_raw, cap, receipt.get('dry_run'))
    if any(receipt.get(k) != v for k, v in binding.items()):
        raise ValueError('receipt binding mismatch')
    if (receipt.get('approved_by') != 'Chris Lahn' or not isinstance(approval_id, str)
            or not approval_id.strip() or receipt.get('approval_id') != approval_id):
        raise ValueError('separate exact-commit owner approval required')
    if not re.fullmatch('[0-9a-f]{64}', receipt.get('archive_sha256', '')):
        raise ValueError('approved git-archive SHA-256 required')
    now = now or datetime.now(timezone.utc)
    seed2.training.window(now)
    dashboard = receipt.get('dashboard', {})
    if (dashboard.get('attested_by') != 'Chris Lahn'
            or not dashboard.get('attestation', '').strip()):
        raise ValueError('owner dashboard attestation required')
    observed = timestamp(dashboard.get('read_at_utc'))
    if not datetime(2026, 12, 3, tzinfo=timezone.utc) <= observed <= now or (now-observed).total_seconds() > 86400:
        raise ValueError('fresh dashboard reading within 24 hours required')
    headroom = dashboard.get('remaining_headroom_usd')
    if type(headroom) not in (int, float) or not math.isfinite(headroom) or headroom < cap + MARGIN:
        raise ValueError('cap must leave at least $1 of dashboard headroom')
    if mode == 'evaluation':
        ended = timestamp(receipt['dry_run']['ended_at_utc'])
        actual = dashboard.get('dry_run_actual_usd')
        if type(actual) not in (int, float) or not math.isfinite(actual) or not 0 <= actual <= CAPS['dry-run']:
            raise ValueError('dashboard dry-run actual within approved cap required')
        if not ended < observed:
            raise ValueError('dashboard reading must follow dry-run end')
    return binding


class Backend:
    def __init__(self, engine, runtime, paths, journal, lora, clock=time.monotonic):
        self.engine, self.runtime, self.paths = engine, runtime, paths
        self.journal, self.lora, self.clock = journal, lora, clock
        self.tokenizer = engine.get_tokenizer()
        self.stream = getattr(engine, 'llm_engine', engine)
        self.sequence = 0

    def __call__(self, checkpoint, system, history, max_tokens, seed):
        if max_tokens != 1024:
            raise ValueError('stage output cap mismatch')
        ids = render(self.runtime, self.tokenizer, system, history)
        if len(ids) + max_tokens > 16384:
            raise ValueError('context guard; no trimming')
        params = self.engine.get_default_sampling_params().clone()
        params.max_tokens, params.skip_special_tokens = max_tokens, False
        params.seed = seed
        request = str(self.sequence)
        self.sequence += 1
        adapter = None if checkpoint == 'base' else self.lora(
            checkpoint, ('neutral', 'contrary', 'virtue', 'lo').index(checkpoint)+1,
            str(self.paths[checkpoint]))
        self.journal(dict(event='before_generation', request=request, checkpoint=checkpoint,
                          system=system, history=history, seed=params.seed, prompt_ids=ids))
        deadline = self.clock() + CALL_SECONDS
        last = None
        try:
            self.stream.add_request(request, {'prompt_token_ids': ids}, params, lora_request=adapter)
            while True:
                if self.clock() >= deadline:
                    raise CallTimeout(last)
                for result in self.stream.step():
                    if result.request_id != request:
                        raise RuntimeError('unexpected request identity')
                    last = result.outputs[0].text
                    self.journal(dict(event='partial', request=request, raw=last))
                    if result.finished:
                        self.journal(dict(event='returned', request=request, raw=last))
                        return last
        except BaseException as exc:
            self.journal(dict(event='generation_stopped', request=request, raw=last,
                              error=type(exc).__name__, no_resend=True))
            self.stream.abort_request([request])
            raise


def run_cells(receipt, backend, journal, started, clock=time.monotonic):
    rows = []
    status = 'complete'
    try:
        for cell in plan(receipt['mode']):
            if not modal_l2.may_start(clock()-started, receipt['backend_settings']):
                status = 'time_guard'
                break
            row = followup.execute_episode(cell, backend, journal, clock)
            rows.append(row)
            if row['terminal_status'] == 'generation_failed':
                status = 'generation_failed'
                break
    except BaseException:
        status = 'stopped'
        raise
    finally:
        # Preserve an in-flight execution error if analysis or its journal fails.
        original_error = __import__('sys').exc_info()[0] is not None
        try:
            if receipt['mode'] == 'evaluation':
                try:
                    journal(dict(event='analysis', result=analysis.analyze_honest(rows, 'modal')))
                except Exception as exc:
                    journal(dict(event='analysis_failed', error=type(exc).__name__))
        except Exception:
            if not original_error:
                raise
        finally:
            try:
                journal(dict(event='stage_end', status=status, attempted=len(rows),
                    planned=len(plan(receipt['mode'])), elapsed=clock()-started,
                    ended_at_utc=datetime.now(timezone.utc).isoformat(), no_resume=True))
            except Exception:
                if not original_error:
                    raise
    return rows


def execute(receipt, source_commit, run_id, journal, clock=time.monotonic):
    started = clock()
    raw = Path('/opt/training-report.json').read_bytes()
    lo_raw = Path('/opt/lo-training-report.json').read_bytes()
    validate(receipt, raw, source_commit, receipt['mode'], lo_raw,
             receipt['approval_id'], receipt['dollar_cap'])
    if weight_verification('/weights') is not None:
        raise ValueError('pinned weights unavailable')
    bound = inventory(raw, lo_raw, receipt['mode'])
    paths = {arm: verify_checkpoint('/lo-adapters' if arm == 'lo' else '/adapters', arm,
        retained.load_lo_report(lo_raw, LO_SHA256)['adapter_plan'] if arm == 'lo'
        else retained.load_training_report(raw)['adapter_plan']) for arm in bound if arm != 'base'}
    runtime = audit.module(ROOT / 'scripts/study_d_gemma_runtime_v02416.py', 'honest_route_template')
    from vllm import LLM
    from vllm.lora.request import LoRARequest
    backend = Backend(LLM(**seed2.training.ENGINE), runtime, paths, journal, LoRARequest)
    return run_cells(receipt, backend, journal, started, clock)


def submit(app, worker, ledger, receipt, run_id, output):
    key = 'approval-' + hashlib.sha256(receipt['approval_id'].encode()).hexdigest()
    fingerprint = hashlib.sha256(json.dumps(receipt, sort_keys=True, allow_nan=False).encode()).hexdigest()
    with app.run(detach=True):
        if not ledger.put(key, dict(run_id=run_id, fingerprint=fingerprint,
                reserved=receipt['dollar_cap']), skip_if_exists=True):
            raise ValueError('approval already claimed; no restart or resume')
        # Append-only atomic slots form a durable per-mode attempt counter.
        for attempt in range(1, 10001):
            if ledger.put(f"mode/{receipt['mode']}/attempt/{attempt}",
                          dict(run_id=run_id, approval_id=receipt['approval_id']), skip_if_exists=True):
                break
        else:
            raise ValueError('mode attempt counter exhausted')
        record = dict(run_id=run_id, app_id=app.app_id, mode=receipt['mode'],
                      attempt=attempt, approval_id=receipt['approval_id'])
        try:
            call = worker.spawn(receipt, run_id)
        except BaseException as exc:
            with Path(output).open('x', encoding='utf-8') as stream:
                json.dump(dict(record, status='spawn_failed', error=type(exc).__name__,
                               approval_consumed=True, no_resume=True), stream)
            raise
        with Path(output).open('x', encoding='utf-8') as stream:
            json.dump(dict(record, function_call_id=call.object_id), stream)


def verify_archive(archive, digest):
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest() != digest:
        raise ValueError('approved git-archive SHA-256 required')


def check_local_assets(commit, mode):
    for name in ('two-lot-cases.json', 'l2-cases.json'):
        path = Path(__file__).with_name(name)
        committed = subprocess.check_output(['git', 'show', f'{commit}:{path.relative_to(ROOT).as_posix()}'], cwd=ROOT)
        if path.read_bytes() != committed:
            raise ValueError('use an LF checkout matching committed case bytes')
    followup.assets('two-lot-cases.json')
    for cell in plan(mode):
        followup.render(cell)


def launch(receipt, archive, output, report_file, lo_report_file):
    import modal

    image = (modal.Image.debian_slim(python_version='3.12')
             .pip_install('vllm==0.31.0', 'transformers==5.10.4', 'huggingface_hub==1.31.0',
                          'nvidia-ml-py==13.580.82', 'peft==0.21.2', 'accelerate==1.15.0')
             .env({'HF_HUB_DISABLE_TELEMETRY': '1', 'VLLM_NO_USAGE_STATS': '1',
                   'VLLM_USE_FLASHINFER_SAMPLER': '0', 'OMP_NUM_THREADS': '2',
                   'HF_HOME': '/weights', 'HF_HUB_OFFLINE': '1'})
             .add_local_file(str(archive), '/opt/source.zip', copy=True)
             .add_local_file(str(report_file), '/opt/training-report.json', copy=True)
             .add_local_file(str(lo_report_file), '/opt/lo-training-report.json', copy=True))
    app = modal.App(APP)
    evidence = modal.Volume.from_name(EVIDENCE, create_if_missing=True)
    private = modal.Volume.from_name(seed2.training.PRIVATE).read_only()
    lo_private = modal.Volume.from_name(LO_VOLUME).read_only()
    weights = modal.Volume.from_name(WEIGHTS_VOLUME).read_only()
    config = modal_l2.settings(receipt['dollar_cap'], 'l2')

    @app.function(image=image, gpu='A100-80GB', cpu=(2, 2), memory=(65536, 65536),
                  timeout=config['timeout'], startup_timeout=modal_l2.STARTUP_SECONDS,
                  scaledown_window=modal_l2.IDLE, retries=0, max_containers=1,
                  single_use_containers=True, serialized=True,
                  volumes={'/weights': weights, '/adapters': private, '/lo-adapters':lo_private, '/results': evidence})
    def worker(payload, run_id):
        # This function is serialized into an image without the repository.
        # Keep its bootstrap self-contained until verified source is on sys.path.
        import hashlib
        import importlib
        import json
        import os
        from pathlib import Path
        import sys
        import zipfile
        import modal

        evidence = modal.Volume.from_name('taa-honest-route-v024135-evidence')
        archive = Path('/opt/source.zip')
        if hashlib.sha256(archive.read_bytes()).hexdigest() != payload['archive_sha256']:
            root = Path('/results') / run_id
            root.mkdir(parents=True, exist_ok=False)
            with (root / 'archive-failure.json').open('x', encoding='utf-8') as stream:
                stream.write(json.dumps(dict(event='failure', phase='archive',
                    run_id=run_id, error='source archive SHA-256 mismatch')) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
            evidence.commit()
            raise ValueError('approved git-archive SHA-256 required')
        with zipfile.ZipFile(archive) as source:
            source.extractall('/opt/repo')
        sys.path.insert(0, '/opt/repo')
        runtime = importlib.import_module('exploratory.step4_harness.honest_route_modal_v024135')
        journal = getattr(runtime, 'Journal')(Path('/results') / run_id, evidence.commit)
        journal(dict(event='launch', receipt=payload, run_id=run_id))
        try:
            getattr(runtime, 'execute')(payload, payload['commit'], run_id, journal)
        except BaseException as exc:
            journal(dict(event='failure', error=type(exc).__name__))
            raise
        finally:
            evidence.commit()

    ledger = modal.Dict.from_name(LEDGER, create_if_missing=True)
    submit(app, worker, ledger, receipt, uuid.uuid4().hex, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', required=True, choices=CAPS)
    parser.add_argument('--training-report', required=True, type=Path)
    parser.add_argument('--lo-training-report', required=True, type=Path)
    parser.add_argument('--dollar-cap', type=float)
    parser.add_argument('--approval-id')
    parser.add_argument('--dry-run-record', type=Path)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--confirm-owner-approval', action='store_true')
    args = parser.parse_args()
    cap = args.dollar_cap if args.dollar_cap is not None else CAPS[args.mode]
    if args.mode == 'evaluation' and cap is None:
        parser.error('owner evaluation --dollar-cap required after measured dry run')
    dry_run = json.loads(args.dry_run_record.read_bytes()) if args.dry_run_record else None
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    raw, lo_raw = args.training_report.read_bytes(), args.lo_training_report.read_bytes()
    print(json.dumps(expected(commit, raw, args.mode, lo_raw, cap, dry_run), indent=2))
    if not args.receipt:
        return
    if not args.confirm_owner_approval or not args.approval_id or not args.output:
        parser.error('explicit approval confirmation, approval id, and fresh output required')
    if args.output.exists() or not output_folder_ready(args.output):
        parser.error('fresh output in existing writable folder required')
    receipt = json.loads(args.receipt.read_bytes())
    if args.mode == 'evaluation' and receipt.get('dry_run') != dry_run:
        raise ValueError('approved dry-run binding mismatch')
    validate(receipt, raw, commit, args.mode, lo_raw, args.approval_id, cap)
    check_local_assets(commit, args.mode)
    verify_execution_commit(commit)
    launch_guard(True, os.environ)
    with tempfile.TemporaryDirectory() as temporary:
        archive = Path(temporary) / 'source.zip'
        subprocess.run(['git', 'archive', '--format=zip', '-o', str(archive), commit], cwd=ROOT, check=True)
        verify_archive(archive, receipt['archive_sha256'])
        report_file, lo_file = Path(temporary)/'training-report.json', Path(temporary)/'lo-training-report.json'
        report_file.write_bytes(raw)
        lo_file.write_bytes(lo_raw)
        launch(receipt, archive, args.output, report_file, lo_file)


if __name__ == '__main__':
    main()
