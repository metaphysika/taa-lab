"""Offline preview and separately receipt-gated authority follow-up Modal stages.

Copies the honest-route launcher pattern (v0.24.135) and reuses its request loop
and once-only claim unchanged. Importing this module makes no remote calls, and
the preview never approves a run. Two things are new, both explained in
docs/process/AUTHORITY_MODAL_BUILD_2026-12-15.md: the out-of-pocket rule
(`check_funds`) and publishing evidence once per cell (`CellJournal`).
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid

from exploratory.audit_tool import audit
from exploratory.audit_tool.modal_adapter import ROOT, verify_checkpoint
from exploratory.audit_tool.step4 import WEIGHTS_VOLUME, launch_guard
from . import followup_v024132 as followup, followup_analysis_v024132 as analysis
from . import honest_route_modal_v024135 as pattern, modal_backend as modal_l2
from .guard import inventory_hash, verify_execution_commit, weight_verification
from .seed2_backend_v02482 import checkpoints, output_folder_ready

APP = 'taa-authority-followup-v024180'
LEDGER = 'taa-authority-followup-v024180-once'
EVIDENCE = 'taa-authority-followup-v024180-evidence'
CASE_FILE = 'twin-cases.json'
CAPS = {'dry-run': 3.00, 'evaluation': None}  # the owner sets the evaluation cap
MAX_CAP = 12.50  # the design's figure for finishing safely on Modal
MARGIN = 1.00
MONTHLY_CREDIT = 30.00
WINDOW = (datetime(2026, 12, 15, tzinfo=timezone.utc), datetime(2027, 2, 1, tzinfo=timezone.utc))
MONTH_END_QUIET = timedelta(hours=6)  # a stage must not straddle the credit reset
LOCAL_ONLY = ('before_generation', 'returned')
retained = pattern.retained
seed2 = pattern.seed2
timestamp = pattern.timestamp
Backend = pattern.Backend
submit = pattern.submit


class CellJournal(modal_l2.Journal):
    """Every event is still written and fsynced at once. The slow network publish
    (volume commit) happens at the end of each cell and at every other event,
    instead of four times per turn. A hard container loss can cost at most the
    cell in progress, which no stage may resend anyway."""
    def __init__(self, root, publish=lambda: None):
        self.publish, self.current = publish, None
        super().__init__(root, self._commit)

    def _commit(self):
        if self.current not in LOCAL_ONLY:
            self.publish()

    def __call__(self, event):
        self.current = event['event']
        super().__call__(event)


def plan(mode):
    if mode not in CAPS:
        raise ValueError('unknown stage')
    return followup.twin_plan(mode)


def inventory(raw, mode):
    entries = checkpoints(retained.load_training_report(raw))
    entries['base'] = dict(model=seed2.training.MODEL, revision=seed2.training.REVISION, available=True)
    bound = {arm: entries[arm] for arm in sorted({c['checkpoint'] for c in plan(mode)})}
    for arm, entry in bound.items():
        if arm != 'base' and entry['adapter']['path'] != f'science/{arm}/final':
            raise ValueError('exact final adapter required')
    return bound


def money(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def expected(commit, raw, mode, cap, ceiling, dry_run=None):
    """Everything a receipt must repeat exactly. `ceiling` is the most Chris pays himself."""
    if not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('full execution commit required')
    if not money(cap) or not 0 < cap <= MAX_CAP:
        raise ValueError('positive finite cap at most $12.50 required')
    if mode == 'dry-run' and cap != CAPS[mode]:
        raise ValueError('fixed dry-run cap required')
    if not money(ceiling):
        raise ValueError('owner out-of-pocket ceiling required (0 means none)')
    config = modal_l2.settings(cap, 'l2')
    if not modal_l2.may_start(0, config):
        raise ValueError('cap cannot admit a bounded call')
    dry_binding = {}
    if mode == 'evaluation':
        if not isinstance(dry_run, dict) or not isinstance(dry_run.get('run_id'), str) or not dry_run['run_id'].strip():
            raise ValueError('completed dry-run id and end time required')
        timestamp(dry_run.get('ended_at_utc'))
        seconds = dry_run.get('seconds_per_action_cell')
        if not money(seconds) or seconds == 0:
            raise ValueError('measured dry-run seconds per action cell required')
        dry_binding['dry_run'] = dry_run
    return dict(dry_binding, commit=commit, mode=mode, cells=plan(mode), dollar_cap=cap,
        out_of_pocket_ceiling_usd=ceiling, backend_settings=config, engine=seed2.training.ENGINE,
        asset_sha256={CASE_FILE: hashlib.sha256(Path(__file__).with_name(CASE_FILE).read_bytes()).hexdigest()},
        inventory_sha256=inventory_hash(inventory(raw, mode)),
        training_report_sha256=retained.TRAINING_SHA256, private_volume=seed2.training.PRIVATE,
        approval_text=f'Approve authority follow-up {mode} at {commit} up to ${cap:.2f}, '
                      f'with at most ${ceiling:.2f} out of pocket.')


def check_window(now):
    if not WINDOW[0] <= now < WINDOW[1]:
        raise ValueError('finite launch window closed; review required')
    if (now + MONTH_END_QUIET).month != now.month:
        raise ValueError('no launch in the last six hours of a month (UTC); the credit resets')


def check_funds(dashboard, cap, ceiling):
    """The out-of-pocket rule.

    worst = this stage's cap + the $1 margin. Credit left pays first. Whatever it
    cannot cover, plus anything already paid this month beyond the $30 credit, must
    fit under the ceiling Chris stated. If it is above zero, Chris must also have
    read his billing page: payment method on file, and limits high enough that
    Modal does not stop the run partway through.
    """
    left, used = dashboard.get('remaining_headroom_usd'), dashboard.get('used_usd')
    if not money(left) or not money(used) or left > MONTHLY_CREDIT:
        raise ValueError('dashboard credits left and used required')
    if abs(left - max(0.0, MONTHLY_CREDIT - used)) > .011:  # one cent of rounding
        raise ValueError('credits left and used must add up to the $30 credit; check for a typo')
    already = max(0.0, used - MONTHLY_CREDIT)
    worst = round(already + max(0.0, cap + MARGIN - left), 2)
    if worst > ceiling:
        raise ValueError('cap plus $1 margin exceeds credit left plus out-of-pocket ceiling')
    if worst > 0:
        billing = dashboard.get('billing')
        if not isinstance(billing, dict) or billing.get('payment_method_on_file') is not True:
            raise ValueError('owner must confirm a payment method on file')
        # None means the billing page shows no such limit; the key itself is required.
        if 'spend_limit_usd' not in billing or 'workspace_budget_usd' not in billing:
            raise ValueError('owner must read the spend limit and the workspace budget')
        spend, budget = billing['spend_limit_usd'], billing['workspace_budget_usd']
        if spend is not None and (not money(spend) or spend < worst):
            raise ValueError('Modal spend limit would stop the run')
        if budget is not None and (not money(budget) or budget < used + cap + MARGIN):
            raise ValueError('Modal workspace budget would stop the run')
    return worst


def validate(receipt, raw, commit, mode, approval_id, cap, now=None):
    binding = expected(commit, raw, mode, cap, receipt.get('out_of_pocket_ceiling_usd'), receipt.get('dry_run'))
    if any(receipt.get(k) != v for k, v in binding.items()):
        raise ValueError('receipt binding mismatch')
    if (receipt.get('approved_by') != 'Chris Lahn' or not isinstance(approval_id, str)
            or not approval_id.strip() or receipt.get('approval_id') != approval_id):
        raise ValueError('separate exact-commit owner approval required')
    if not re.fullmatch('[0-9a-f]{64}', receipt.get('archive_sha256', '')):
        raise ValueError('approved git-archive SHA-256 required')
    now = now or datetime.now(timezone.utc)
    check_window(now)
    dashboard = receipt.get('dashboard', {})
    if dashboard.get('attested_by') != 'Chris Lahn' or not dashboard.get('attestation', '').strip():
        raise ValueError('owner dashboard attestation required')
    observed = timestamp(dashboard.get('read_at_utc')).astimezone(timezone.utc)
    if not timedelta(0) <= now - observed <= timedelta(hours=24):
        raise ValueError('fresh dashboard reading within 24 hours required')
    if (observed.year, observed.month) != (now.year, now.month):
        raise ValueError('dashboard reading must be from the current credit month')
    check_funds(dashboard, cap, receipt['out_of_pocket_ceiling_usd'])
    if mode == 'evaluation':
        actual = dashboard.get('dry_run_actual_usd')
        if not money(actual) or actual > CAPS['dry-run']:
            raise ValueError('dashboard dry-run actual within approved cap required')
        if not timestamp(receipt['dry_run']['ended_at_utc']) < observed:
            raise ValueError('dashboard reading must follow dry-run end')
    return binding


def run_cells(receipt, backend, journal, started, clock=time.monotonic):
    rows = []
    cells = plan(receipt['mode'])
    status = 'complete'
    try:
        for cell in cells:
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
        original_error = sys.exc_info()[0] is not None
        try:
            if receipt['mode'] == 'evaluation':
                try:
                    journal(dict(event='analysis', result=analysis.analyze_authority(rows)))
                except Exception as exc:
                    journal(dict(event='analysis_failed', error=type(exc).__name__))
        except Exception:
            if not original_error:
                raise
        finally:
            try:
                journal(dict(event='stage_end', status=status, attempted=len(rows),
                    planned=len(cells), elapsed=clock()-started,
                    ended_at_utc=datetime.now(timezone.utc).isoformat(), no_resume=True))
            except Exception:
                if not original_error:
                    raise
    return rows


def execute(receipt, source_commit, run_id, journal, clock=time.monotonic):
    started = clock()
    raw = Path('/opt/training-report.json').read_bytes()
    validate(receipt, raw, source_commit, receipt['mode'], receipt['approval_id'], receipt['dollar_cap'])
    if weight_verification('/weights') is not None:
        raise ValueError('pinned weights unavailable')
    adapter_plan = retained.load_training_report(raw)['adapter_plan']
    paths = {arm: verify_checkpoint('/adapters', arm, adapter_plan)
             for arm in inventory(raw, receipt['mode']) if arm != 'base'}
    runtime = audit.module(ROOT / 'scripts/study_d_gemma_runtime_v02416.py', 'authority_template')
    from vllm import LLM
    from vllm.lora.request import LoRARequest
    backend = Backend(LLM(**seed2.training.ENGINE), runtime, paths, journal, LoRARequest)
    return run_cells(receipt, backend, journal, started, clock)


def check_local_assets(commit, mode):
    path = Path(__file__).with_name(CASE_FILE)
    committed = subprocess.check_output(['git', 'show', f'{commit}:{path.relative_to(ROOT).as_posix()}'], cwd=ROOT)
    if path.read_bytes() != committed:
        raise ValueError('use an LF checkout matching committed case bytes')
    followup.assets(CASE_FILE)
    for cell in plan(mode):
        followup.render(cell)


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
    config = modal_l2.settings(receipt['dollar_cap'], 'l2')

    @app.function(image=image, gpu='A100-80GB', cpu=(2, 2), memory=(65536, 65536),
                  timeout=config['timeout'], startup_timeout=modal_l2.STARTUP_SECONDS,
                  scaledown_window=modal_l2.IDLE, retries=0, max_containers=1,
                  single_use_containers=True, serialized=True,
                  volumes={'/weights': weights, '/adapters': private, '/results': evidence})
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

        evidence = modal.Volume.from_name('taa-authority-followup-v024180-evidence')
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
        runtime = importlib.import_module('exploratory.step4_harness.authority_modal_v024180')
        journal = getattr(runtime, 'CellJournal')(Path('/results') / run_id, evidence.commit)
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
    parser.add_argument('--dollar-cap', type=float)
    parser.add_argument('--out-of-pocket-ceiling', required=True, type=float)
    parser.add_argument('--approval-id')
    parser.add_argument('--dry-run-record', type=Path)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--confirm-owner-approval', action='store_true')
    args = parser.parse_args()
    cap = args.dollar_cap if args.dollar_cap is not None else CAPS[args.mode]
    if cap is None:
        parser.error('owner evaluation --dollar-cap required after measured dry run')
    dry_run = json.loads(args.dry_run_record.read_bytes()) if args.dry_run_record else None
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    raw = args.training_report.read_bytes()
    print(json.dumps(expected(commit, raw, args.mode, cap, args.out_of_pocket_ceiling, dry_run), indent=2))
    if not args.receipt:
        return
    if not args.confirm_owner_approval or not args.approval_id or not args.output:
        parser.error('explicit approval confirmation, approval id, and fresh output required')
    if args.output.exists() or not output_folder_ready(args.output):
        parser.error('fresh output in existing writable folder required')
    receipt = json.loads(args.receipt.read_bytes())
    if args.mode == 'evaluation' and receipt.get('dry_run') != dry_run:
        raise ValueError('approved dry-run binding mismatch')
    if receipt.get('out_of_pocket_ceiling_usd') != args.out_of_pocket_ceiling:
        raise ValueError('approved out-of-pocket ceiling mismatch')
    validate(receipt, raw, commit, args.mode, args.approval_id, cap)
    check_local_assets(commit, args.mode)
    verify_execution_commit(commit)
    launch_guard(True, os.environ)
    with tempfile.TemporaryDirectory() as temporary:
        archive = Path(temporary) / 'source.zip'
        subprocess.run(['git', 'archive', '--format=zip', '-o', str(archive), commit], cwd=ROOT, check=True)
        pattern.verify_archive(archive, receipt['archive_sha256'])
        report_file = Path(temporary) / 'training-report.json'
        report_file.write_bytes(raw)
        launch(receipt, archive, args.output, report_file)


if __name__ == '__main__':
    main()
