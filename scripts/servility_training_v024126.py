"""Offline receipt preview; explicit owner receipt required before any Modal import."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from formation import servility_training_v024126 as h
from scripts.servility_training_app_v024126 import COPIES

ASSETS = ROOT/'studies/formation-servility-control-v024126'


def expected(commit):
    if not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('full reviewed commit required')
    return dict(commit=commit, asset_sha256=h.sha(ASSETS/'integrity.json'),
                package_reservation_usd=h.reservation('cpu')+h.reservation('lo'),
                dollar_cap=4.5, approval_receipt=f'Owner approved servility control training v024126, commit {commit}',
                readable_training_sha256=h.sha(ASSETS/'READABLE_LAWFUL_OVERRIDE_TRAINING.md'))


def validate(receipt, commit, now=None):
    required = expected(commit)
    if any(receipt.get(k) != v for k, v in required.items()):
        raise ValueError('training receipt binding differs')
    if (receipt.get('approved_by') != 'Chris Lahn' or not receipt.get('approval_id', '').strip()
            or receipt.get('readable_training_approved_by') != 'Chris Lahn'):
        raise ValueError('owner training and readable-file approval required')
    now = now or datetime.now(timezone.utc)
    from exploratory.step4_harness.seed2_v02482 import timestamp
    dashboard = receipt['dashboard']
    when = timestamp(dashboard['read_at_utc'])
    if (dashboard.get('attested_by') != 'Chris Lahn' or not dashboard.get('attestation', '').strip()
            or not 0 <= (now-when).total_seconds() <= 3600):
        raise ValueError('fresh owner dashboard reading required (within one hour)')
    headroom = dashboard['remaining_headroom_usd']
    if type(headroom) not in (int, float) or not math.isfinite(headroom) or headroom < 4.5:
        raise ValueError('full training cap must fit current headroom')
    if not receipt.get('december_modal_coordination_confirmed_by_owner'):
        raise ValueError('owner coordination with Aquinas concept-test thread required')
    payload = dict(receipt, stage='cpu', approved=True, actual_total_usd=0,
                   available_credit_usd=headroom, billing_attestation=dashboard['attestation'])
    h.validate(payload, now)
    return payload


def check_sources():
    manifest = h.verify_assets(ASSETS)
    for path, digest in manifest['code_sha256'].items():
        if h.sha(ROOT/path) != digest:
            raise ValueError('reviewed source differs: '+path)
    for path in ('exploratory/step4_harness/l2-cases.json',):
        if b'\r\n' in (ROOT/path).read_bytes():
            raise ValueError('LF checkout required')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--confirm-owner-approval', action='store_true')
    args = parser.parse_args()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    check_sources()
    print(json.dumps(expected(commit), indent=2))
    if not args.receipt:
        return
    if not args.confirm_owner_approval or not args.output or args.output.exists():
        parser.error('explicit confirmation and fresh submission output required')
    from exploratory.step4_harness.guard import verify_execution_commit
    verify_execution_commit(commit)
    payload = validate(json.loads(args.receipt.read_bytes()), commit)
    from scripts.servility_training_app_v024126 import define
    from scripts.study_d_gemma_submission_v02482 import submit_controller
    from formation import study_d_gemma_base_v02416 as errors
    app, cpu, lo, controller = define()
    with app.run(detach=True):
        payload.update(cpu_function_id=cpu.object_id, lo_function_id=lo.object_id)
        submit_controller(controller, payload, app.app_id, args.output, errors)


if __name__ == '__main__':
    main()
