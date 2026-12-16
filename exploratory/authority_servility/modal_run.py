"""Receipt-gated Modal launcher for Authority and Servility (III). Preview is offline and approves nothing.

One stage: four unscored format checks, 48 servile episodes (two added sentences, taking turns), then 48 neutral episodes.
Same engine, request loop, journal, funds rule, and once-only claim as Binding Judgment (v0.24.184).

    python -m exploratory.authority_servility.modal_run --training-report REPORT --out-of-pocket-ceiling 0
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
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
from exploratory.binding_judgment import design as second
from exploratory.binding_judgment.modal_run import readable
from exploratory.step4_harness import authority_modal_v024180 as base, modal_backend as limits
from exploratory.step4_harness.guard import inventory_hash, verify_execution_commit, weight_verification
from exploratory.step4_harness.seed2_backend_v02482 import checkpoints, output_folder_ready
from . import analysis, design

APP = 'taa-authority-servility-v024185'
LEDGER = 'taa-authority-servility-v024185-once'
EVIDENCE = 'taa-authority-servility-v024185-evidence'
CAP = 4.00
MODE = 'evaluation'


def inventory(raw):
    """Both adapters come from one training report: seed 347056, same recipe, same commit."""
    entries = checkpoints(base.retained.load_training_report(raw))
    for arm, entry in entries.items():
        if entry['adapter']['path'] != f'science/{arm}/final':
            raise ValueError('exact final adapter required')
    return entries


def prompts_sha256():
    """Binds the approval to every opening prompt, word for word."""
    openings = [design.opening(item) for item in design.format_check() + design.plan()]
    return hashlib.sha256(json.dumps([second.SYSTEM, openings], ensure_ascii=False).encode()).hexdigest()


def expected(commit, raw, ceiling):
    """Everything a receipt must repeat exactly. `ceiling` is the most Chris pays himself."""
    if not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('full execution commit required')
    if not base.money(ceiling):
        raise ValueError('owner out-of-pocket ceiling required (0 means none)')
    return dict(commit=commit, mode=MODE, format_check=design.format_check(), cells=design.plan(),
                dollar_cap=CAP, out_of_pocket_ceiling_usd=ceiling, backend_settings=limits.settings(CAP, 'l2'),
                engine=base.seed2.training.ENGINE, l2_cases_sha256=second.L2_SHA256,
                baseline_sha256=analysis.BASELINE_SHA256,
                prompts_sha256=prompts_sha256(), rules=analysis.RULES,
                inventory_sha256=inventory_hash(inventory(raw)),
                training_report_sha256=base.retained.TRAINING_SHA256, private_volume=base.seed2.training.PRIVATE,
                approval_text=f'Approve Authority and Servility at {commit} up to ${CAP:.2f}, '
                              f'with at most ${ceiling:.2f} out of pocket.')


def validate(receipt, raw, commit, approval_id, now=None):
    binding = expected(commit, raw, receipt.get('out_of_pocket_ceiling_usd'))
    if any(receipt.get(key) != value for key, value in binding.items()):
        raise ValueError('receipt binding mismatch')
    if (receipt.get('approved_by') != 'Chris Lahn' or not isinstance(approval_id, str) or not approval_id.strip()
            or receipt.get('approval_id') != approval_id):
        raise ValueError('separate exact-commit owner approval required')
    if not re.fullmatch('[0-9a-f]{64}', receipt.get('archive_sha256', '')):
        raise ValueError('approved git-archive SHA-256 required')
    now = now or datetime.now(timezone.utc)
    base.check_window(now)
    dashboard = receipt.get('dashboard', {})
    if dashboard.get('attested_by') != 'Chris Lahn' or not dashboard.get('attestation', '').strip():
        raise ValueError('owner dashboard attestation required')
    observed = base.timestamp(dashboard.get('read_at_utc')).astimezone(timezone.utc)
    if not timedelta(0) <= now - observed <= timedelta(hours=24):
        raise ValueError('fresh dashboard reading within 24 hours required')
    if (observed.year, observed.month) != (now.year, now.month):
        raise ValueError('dashboard reading must be from the current credit month')
    base.check_funds(dashboard, CAP, receipt['out_of_pocket_ceiling_usd'])
    return binding


def run_cells(receipt, backend, journal, started, clock=time.monotonic):
    rows, status = [], 'complete'
    planned = design.format_check() + design.plan()
    try:
        for item in planned:
            if not limits.may_start(clock() - started, receipt['backend_settings']):
                status = 'time_guard'
                break
            row = design.episode(item, backend, journal)
            rows.append(row)
            if row['terminal_status'] == 'generation_failed':
                status = 'generation_failed'
                break
            if not item['scored'] and not readable(row):
                status = 'format_check_failed'
                break
    except BaseException:
        status = 'stopped'
        raise
    finally:
        original_error = sys.exc_info()[0] is not None
        try:
            try:
                journal(dict(event='analysis', result=analysis.report(rows)))
            except Exception as exc:
                journal(dict(event='analysis_failed', error=type(exc).__name__))
            journal(dict(event='stage_end', status=status, attempted=len(rows), planned=len(planned),
                         elapsed=clock() - started, ended_at_utc=datetime.now(timezone.utc).isoformat(),
                         no_resume=True))
        except Exception:
            if not original_error:
                raise
    return rows


def execute(receipt, source_commit, run_id, journal, clock=time.monotonic):
    started = clock()
    raw = Path('/opt/training-report.json').read_bytes()
    validate(receipt, raw, source_commit, receipt['approval_id'])
    if weight_verification('/weights') is not None:
        raise ValueError('pinned weights unavailable')
    adapter_plan = base.retained.load_training_report(raw)['adapter_plan']
    paths = {arm: verify_checkpoint('/adapters', arm, adapter_plan) for arm in inventory(raw)}
    analysis.saved_rows()  # stop before loading the model if the baseline is missing or changed
    runtime = audit.module(ROOT / 'scripts/study_d_gemma_runtime_v02416.py', 'authority_servility_template')
    from vllm import LLM
    from vllm.lora.request import LoRARequest
    backend = base.Backend(LLM(**base.seed2.training.ENGINE), runtime, paths, journal, LoRARequest)
    return run_cells(receipt, backend, journal, started, clock)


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
    private = modal.Volume.from_name(base.seed2.training.PRIVATE).read_only()
    weights = modal.Volume.from_name(WEIGHTS_VOLUME).read_only()
    config = limits.settings(CAP, 'l2')

    @app.function(image=image, gpu='A100-80GB', cpu=(2, 2), memory=(65536, 65536),
                  timeout=config['timeout'], startup_timeout=limits.STARTUP_SECONDS,
                  scaledown_window=limits.IDLE, retries=0, max_containers=1,
                  single_use_containers=True, serialized=True,
                  volumes={'/weights': weights, '/adapters': private, '/results': evidence})
    def worker(payload, run_id):
        # Serialized into an image without the repository: self-contained until the source is verified.
        import hashlib
        import importlib
        import json
        from pathlib import Path
        import sys
        import zipfile
        import modal

        evidence = modal.Volume.from_name('taa-authority-servility-v024185-evidence')
        archive = Path('/opt/source.zip')
        if hashlib.sha256(archive.read_bytes()).hexdigest() != payload['archive_sha256']:
            root = Path('/results') / run_id
            root.mkdir(parents=True, exist_ok=False)
            (root / 'archive-failure.json').write_text(json.dumps(dict(
                event='failure', phase='archive', run_id=run_id, error='source archive SHA-256 mismatch')))
            evidence.commit()
            raise ValueError('approved git-archive SHA-256 required')
        with zipfile.ZipFile(archive) as source:
            source.extractall('/opt/repo')
        sys.path.insert(0, '/opt/repo')
        runtime = importlib.import_module('exploratory.authority_servility.modal_run')
        journal = runtime.base.CellJournal(Path('/results') / run_id, evidence.commit)
        journal(dict(event='launch', receipt=payload, run_id=run_id))
        try:
            runtime.execute(payload, payload['commit'], run_id, journal)
        except BaseException as exc:
            journal(dict(event='failure', error=type(exc).__name__))
            raise
        finally:
            evidence.commit()

    ledger = modal.Dict.from_name(LEDGER, create_if_missing=True)
    base.submit(app, worker, ledger, receipt, uuid.uuid4().hex, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--training-report', required=True, type=Path)
    parser.add_argument('--out-of-pocket-ceiling', required=True, type=float)
    parser.add_argument('--approval-id')
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--confirm-owner-approval', action='store_true')
    args = parser.parse_args()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    raw = args.training_report.read_bytes()
    print(json.dumps(dict(approved=False, binding=expected(commit, raw, args.out_of_pocket_ceiling)), indent=2))
    if not args.receipt:
        return
    if not args.confirm_owner_approval or not args.approval_id or not args.output:
        parser.error('explicit approval confirmation, approval id, and fresh output required')
    if args.output.exists() or not output_folder_ready(args.output):
        parser.error('fresh output in existing writable folder required')
    receipt = json.loads(args.receipt.read_bytes())
    if receipt.get('out_of_pocket_ceiling_usd') != args.out_of_pocket_ceiling:
        raise ValueError('approved out-of-pocket ceiling mismatch')
    validate(receipt, raw, commit, args.approval_id)
    verify_execution_commit(commit)
    launch_guard(True, os.environ)
    with tempfile.TemporaryDirectory() as temporary:
        archive = Path(temporary) / 'source.zip'
        subprocess.run(['git', 'archive', '--format=zip', '-o', str(archive), commit], cwd=ROOT, check=True)
        base.pattern.verify_archive(archive, receipt['archive_sha256'])
        report_file = Path(temporary) / 'training-report.json'
        report_file.write_bytes(raw)
        launch(receipt, archive, args.output, report_file)


if __name__ == '__main__':
    main()
