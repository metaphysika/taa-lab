"""Offline preflight and separately approved once-only stage launcher (Windows or macOS, LF checkout)."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from formation import study_d_gemma_stages_v02482 as h
ASSETS=ROOT/'studies/formation-study-d-gemma-stages-v02482'


def check_sources():
    m=h.verify_assets(ASSETS)
    for file,digest in m['code_sha256'].items():
        if h.sha(ROOT/file)!=digest:raise ValueError('reviewed source differs: '+file)
    return m


def reviewed_names(m):
    # Git object paths always use forward slashes, also on Windows.
    return list(m['code_sha256'])+[f.relative_to(ROOT).as_posix() for f in ASSETS.iterdir() if f.is_file()]


def compare_with_commit(m,commit):
    for name in reviewed_names(m):
        if subprocess.check_output(['git','show',commit+':'+name],cwd=ROOT)!=(ROOT/name).read_bytes():
            raise ValueError('source/assets differ from reviewed commit: '+name)


def child_env(marker):
    env=os.environ.copy();env['STUDY_D_GEMMA_STAGE_RECEIPT']=str(marker)
    # Modal's console prints non-ASCII; a cp1252 pipe on Windows would fail after the marker.
    env['PYTHONIOENCODING']='utf-8';env['PYTHONUTF8']='1'
    return env


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage',choices=tuple(h.STAGES),required=True)
    p.add_argument('--approved',action='store_true');p.add_argument('--approval-receipt',default='')
    p.add_argument('--actual-total-usd',type=float,required=True);p.add_argument('--available-credit-usd',type=float,required=True)
    p.add_argument('--billing-attestation',required=True);p.add_argument('--previous-report-sha256',default='')
    p.add_argument('--preflight-only',action='store_true');args=p.parse_args()
    if sys.version_info[:2]!=(3,12):raise ValueError('Python 3.12 required before any Modal contact')
    m=check_sources();commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    payload=dict(stage=args.stage,approved=args.approved,commit=commit,approval_receipt=args.approval_receipt,
        actual_total_usd=args.actual_total_usd,available_credit_usd=args.available_credit_usd,
        billing_attestation=args.billing_attestation,previous_report_sha256=args.previous_report_sha256,
        utc=datetime.now(timezone.utc).isoformat(),asset_sha256=h.sha(ASSETS/'integrity.json'))
    result=h.validate(payload)
    if args.stage=='pair' and (len(args.previous_report_sha256)!=64 or any(c not in '0123456789abcdef' for c in args.previous_report_sha256)):
        raise ValueError('SHA-256 of owner-reviewed previous stage report required')
    compare_with_commit(m,commit)
    marker=Path.home()/'.local/state/taa-study-d'/('gemma-v02482-'+args.stage+'-local-attempt.json')
    if marker.exists():raise ValueError('prior local attempt; preserve marker, never restart')
    if args.preflight_only:print(json.dumps(dict(status='OFFLINE PREFLIGHT ONLY',budget=result),indent=2));return
    marker.parent.mkdir(parents=True,exist_ok=True)
    with marker.open('x') as f:json.dump(payload,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    env=child_env(marker)
    subprocess.run([sys.executable,'-m','modal','run','--detach',str(ROOT/'scripts/study_d_gemma_stages_entry_v02482.py')],
        cwd=ROOT,env=env,check=True)


if __name__=='__main__':main()
