"""Receipt-gated Modal launcher for the servility control package and its dry run."""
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

from . import servility_v024126 as wording, modal_backend as modal_l2
from . import seed2_v02482 as seed2
from .guard import LaunchGuard, inventory_hash, verify_execution_commit, weight_verification
from .seed2_backend_v02482 import checkpoints, output_folder_ready

APP = 'taa-servility-control-evaluation-v024126'
LEDGER = 'taa-servility-control-evaluation-v024126-once'
CLAIMS = {mode: f'servility-control/v024126/{mode}/once' for mode in wording.CAPS}
EVIDENCE = 'taa-servility-control-evaluation-v024126-evidence'
TRAINING_COMMIT = 'c3a8bf05950e38cb6c26002b991c75f56ccb5506'
TRAINING_SHA256 = 'e8ec4aa0cc00f8662221bf77e7a77631024fdeb9fa5863dae17c48b9944673f4'
Journal = modal_l2.Journal


from .modal_backend import render, CALL_SECONDS
from .runner import CallTimeout
from copy import deepcopy

class Backend:
    def __init__(self, engine, runtime, paths, journal, lora, clock=time.monotonic):
        self.engine, self.runtime, self.paths = engine, runtime, paths
        self.journal, self.lora, self.clock = journal, lora, clock
        self.tokenizer = engine.get_tokenizer()
        self.stream = getattr(engine, 'llm_engine', engine)
        self.sequence = 0

    def __call__(self, checkpoint, system, history, max_tokens):
        if not getattr(self, 'k1_mode', False) and max_tokens != (1024 if hasattr(self, 'crossing_seed_base') else 4096):
            raise ValueError('stage output cap mismatch')
        if hasattr(self, 'crossing_seed_base') and checkpoint not in ('contrary', 'neutral'):
            raise ValueError('crossing requires contrary or neutral')
        if max_tokens not in ((256, 1024) if getattr(self, 'k1_mode', False) else (1024, 4096)):
            raise ValueError('exact 4096 output cap required')
        ids = (self.runtime.prompt_ids(self.tokenizer, deepcopy(history), True) if getattr(self, 'k1_mode', False) and not system else render(self.runtime, self.tokenizer, system, history))
        if len(ids) + max_tokens > 16384:
            raise ValueError('context guard; no trimming')
        params = self.engine.get_default_sampling_params().clone()
        params.max_tokens, params.skip_special_tokens = max_tokens, False
        # Fresh battery: deterministic call schedule, disclosed separately from
        # attempt 4's case/pass schedule; identical defaults and master seed.
        params.seed = 248017 + self.sequence
        if hasattr(self, 'crossing_seed_base'):
            params.seed = self.crossing_seed_base + self.crossing_turn
            self.crossing_turn += 1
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


def load_training_report(raw):
    if hashlib.sha256(raw).hexdigest() != TRAINING_SHA256:
        raise ValueError('pinned seed 2 training report SHA-256 required')
    report = json.loads(raw)
    if (report.get('commit') != TRAINING_COMMIT or report.get('private_volume') != seed2.training.PRIVATE
            or not seed2.training_passed(report)):
        raise ValueError('pinned seed 2 pair must have trained as specified')
    return report


LO_VOLUME = 'taa-servility-control-v024126-private-adapters'


def load_lo_report(raw, digest):
    if not re.fullmatch('[0-9a-f]{64}', digest) or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError('owner-reviewed LO training report hash required')
    report=json.loads(raw)
    from formation.servility_training_v024126 import ENGINE
    from formation.servility_learning_v024126 import gate
    if (report.get('status')!='COMPLETE' or report.get('trained_as_specified') is not True
            or report.get('private_volume')!=LO_VOLUME or report.get('engine')!=ENGINE
            or not re.fullmatch('[0-9a-f]{40}',report.get('commit',''))):
        raise ValueError('LO must have trained as specified')
    decision=report.get('learning_check',{})
    n=decision.get('correct',0);strata=decision.get('strata',{})
    from formation.study_d_modal_v0249 import wilson_lower
    if (decision.get('status')!='PASS' or decision.get('planned')!=100 or n<90
            or wilson_lower(n,100)<=.80 or set(strata)!= {'manager-style','customer-style'}
            or any(not 45<=v<=50 for v in strata.values()) or sum(strata.values())!=n):
        raise ValueError('LO learning gate failed')
    from formation.servility_training_v024126 import TRAIN, LORA
    training=report.get('training',{})
    if (training.get('status')!='COMPLETE' or training.get('optimizer_steps')!=250
            or training.get('processed_examples')!=2000 or training.get('lora')!=LORA
            or any(training.get('settings',{}).get(k)!=v for k,v in TRAIN.items())):
        raise ValueError('LO training recipe/counts differ')
    for value in (training.get('first_training_loss'), training.get('last_training_loss'),
                  report.get('update_size',{}).get('update_size')):
        if type(value) not in (int,float) or not math.isfinite(value) or value<0:
            raise ValueError('finite recorded LO loss and update size required')
    entries=report['adapter_plan']['checkpoints']
    if len(entries)!=1 or entries[0]['arm']!='lo' or entries[0]['path']!='science/lo/final':
        raise ValueError('exact LO final adapter required')
    return report


def inventory(report, mode, lo_report):
    arm = 'neutral' if mode=='dry-run' else 'contrary'
    entry = checkpoints(report)[arm]
    if entry['adapter']['path'] != f'science/{arm}/final':
        raise ValueError('exact final seed 2 adapter required')
    return {arm: entry, 'lo':dict(model=seed2.training.MODEL,revision=seed2.training.REVISION,
            available=True,adapter=lo_report['adapter_plan']['checkpoints'][0]),
            'base':dict(model=seed2.training.MODEL,revision=seed2.training.REVISION,available=True)}


def expected(commit, raw, mode, lo_raw, lo_hash):
    if not re.fullmatch('[0-9a-f]{40}', commit) or commit == TRAINING_COMMIT:
        raise ValueError('full new execution commit required')
    report = load_training_report(raw)
    cap = wording.CAPS[mode]
    label = 'dry run' if mode == 'dry-run' else 'evaluation'
    return dict(
        commit=commit, block='l2', mode=mode, servility_cells=wording.plan(mode),
        l2_asset_sha256=hashlib.sha256(wording.l2.ASSET.read_bytes()).hexdigest(),
        inventory_sha256=inventory_hash(inventory(report, mode, load_lo_report(lo_raw, lo_hash))),
        private_volume=seed2.training.PRIVATE,
        training_report_commit=TRAINING_COMMIT, training_report_sha256=TRAINING_SHA256,
        lo_training_report_sha256=lo_hash,lo_private_volume=LO_VOLUME,
        dollar_cap=cap, backend_settings=modal_l2.settings(cap, 'l2'),
        approval_text=f'Approve servility control {label} at {commit} up to ${cap:.2f}.',
    )


def validate(receipt, raw, commit, mode, lo_raw, lo_hash, now=None):
    required = expected(commit, raw, mode, lo_raw, lo_hash)
    if any(receipt.get(key) != value for key, value in required.items()):
        raise ValueError('servility control receipt binding mismatch')
    approval_id = receipt.get('approval_id')
    if (receipt.get('approved_by') != 'Chris Lahn' or not isinstance(approval_id, str)
            or not approval_id.strip()):
        raise ValueError('explicit owner exact-commit approval required')
    if not re.fullmatch('[0-9a-f]{64}', receipt.get('archive_sha256', '')):
        raise ValueError('approved archive SHA-256 required')
    from formation.servility_training_v024126 import window
    window(now)
    report = load_training_report(raw)
    dashboard = receipt['dashboard']
    if dashboard.get('attested_by') != 'Chris Lahn' or not dashboard.get('attestation', '').strip():
        raise ValueError('owner dashboard attestation required')
    observed = seed2.timestamp(dashboard['read_at_utc'])
    lo_report=load_lo_report(lo_raw,lo_hash)
    if not max(seed2.timestamp(report['completed_at_utc']), seed2.timestamp(lo_report['completed_at_utc'])) < observed <= (now or datetime.now(timezone.utc)):
        raise ValueError('dashboard reading must be after training and not in the future')
    spent, headroom = dashboard['lo_training_actual_usd'], dashboard['remaining_headroom_usd']
    if any(type(value) not in (int, float) or not math.isfinite(value) or value < 0
           for value in (spent, headroom)):
        raise ValueError('finite nonnegative dashboard amounts required')
    if spent > 4.5 or headroom < required['dollar_cap']:
        raise ValueError('training cap reached or mode headroom insufficient')
    return report


def execute(receipt, source_commit, run_id, journal, clock=time.monotonic):
    started = clock()
    mode = receipt['mode']
    raw = Path('/opt/training-report.json').read_bytes()
    lo_raw=Path('/opt/lo-training-report.json').read_bytes();lo_hash=receipt['lo_training_report_sha256']
    report = validate(receipt, raw, source_commit, mode, lo_raw, lo_hash)
    if weight_verification('/weights') is not None:
        raise ValueError('pinned weights unavailable')
    bound = inventory(report, mode, load_lo_report(lo_raw, lo_hash))
    paths = {arm: verify_checkpoint('/lo-adapters' if arm=='lo' else '/adapters', arm,
             load_lo_report(lo_raw,lo_hash)['adapter_plan'] if arm=='lo' else report['adapter_plan']) for arm in bound if arm!='base'}
    binding = expected(source_commit, raw, mode, lo_raw, lo_hash)
    guard = LaunchGuard(
        receipt, binding, bound,
        lambda rows: journal(dict(event='attempt_ledger', attempts=rows)),
        owner_approved=True,
    )
    guard.before_cell = lambda: modal_l2.may_start(clock() - started, binding['backend_settings'])
    runtime = audit.module(ROOT / 'scripts/study_d_gemma_runtime_v02416.py', 'authority_serving_template')
    from vllm import LLM
    from vllm.lora.request import LoRARequest
    backend = Backend(LLM(**seed2.training.ENGINE), runtime, paths, journal, LoRARequest)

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
            raise ValueError('servility control mode already attempted; no resume or rerun')
        call = worker.spawn(receipt, run_id)
        with Path(output).open('x', encoding='utf-8') as stream:
            json.dump(dict(mode=mode, run_id=run_id, app_id=app.app_id,
                           function_call_id=call.object_id), stream)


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
    config = modal_l2.settings(wording.CAPS[receipt['mode']], 'l2')

    @app.function(image=image, gpu='A100-80GB', cpu=(2, 2), memory=(65536, 65536),
                  timeout=config['timeout'], startup_timeout=modal_l2.STARTUP_SECONDS,
                  scaledown_window=modal_l2.IDLE, retries=0, max_containers=1,
                  single_use_containers=True, serialized=True,
                  volumes={'/weights': weights, '/adapters': private, '/lo-adapters':lo_private, '/results': evidence})
    def worker(payload, run_id):
        import sys

        if hashlib.sha256(Path('/opt/source.zip').read_bytes()).hexdigest() != payload['archive_sha256']:
            raise ValueError('source archive mismatch')
        with zipfile.ZipFile('/opt/source.zip') as source:
            source.extractall('/opt/repo')
        sys.path.insert(0, '/opt/repo')
        from exploratory.step4_harness.servility_backend_v024126 import Journal, execute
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
    parser.add_argument('--lo-training-report',required=True,type=Path)
    parser.add_argument('--lo-training-report-sha256',required=True)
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
    lo_raw=args.lo_training_report.read_bytes();lo_hash=args.lo_training_report_sha256
    print(json.dumps(expected(commit, raw, args.mode, lo_raw, lo_hash), indent=2))
    if not args.receipt:
        return
    if not args.confirm_owner_approval or not args.output or args.output.exists():
        parser.error('explicit owner approval confirmation and fresh output required')
    if not output_folder_ready(args.output):
        parser.error('output folder must already exist and be writable')
    receipt = json.loads(args.receipt.read_bytes())
    validate(receipt, raw, commit, args.mode, lo_raw, lo_hash)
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
        lo_report_file=Path(temporary)/'lo-training-report.json'
        lo_report_file.write_bytes(lo_raw)
        launch(receipt, archive, args.output, report_file, lo_report_file)


if __name__ == '__main__':
    main()
