"""Paste this whole script into one Colab cell, or send it through execute_code.

Only set the three paths and exact approved commit below. No credentials in code.
This script is intentionally inert until those placeholders are replaced.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

APPROVED_COMMIT = 'SET_EXACT_REVIEWED_COMMIT'
STAGE = '/content/drive/MyDrive/taa-servility-colab/SET_APPROVAL_FOLDER'
ADAPTERS = '/content/drive/MyDrive/taa-servility-private/adapters'


def start():
    if not re.fullmatch('[0-9a-f]{40}', APPROVED_COMMIT) or 'SET_' in STAGE:
        print('job_not_started: set approved commit and stage')
        return 1
    if sys.version_info[:2] != (3, 12):
        print('job_not_started: Python 3.12 required; delete runtime')
        return 1
    try:
        from google.colab import drive
        drive.mount('/content/drive')
    except BaseException:
        print('drive_unavailable: interactive consent may be required; delete runtime; do not retry')
        return 1
    stage = Path(STAGE)
    if not stage.is_dir() or not (stage/'receipt.json').is_file():
        print('job_not_started: approved Drive stage unavailable; delete runtime')
        return 1
    # A fresh checkout avoids module caches left by an earlier cell.
    repo = Path('/content') / ('servility-source-' + uuid.uuid4().hex)
    try:
        subprocess.run(['git','clone','--filter=blob:none','--sparse','--no-checkout','https://github.com/metaphysika/taa-lab.git',str(repo)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # Sparse material excludes private/sealed and unrelated experiment trees.
        subprocess.run(['git','-C',str(repo),'sparse-checkout','set','exploratory/step4_harness',
                        'exploratory/audit_tool','exploratory/measurement_v02456',
                        'exploratory/step4_cases','formation','scripts','agents','taa','world',
                        'evaluation'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(['git','-C',str(repo),'checkout','--detach',APPROVED_COMMIT],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return subprocess.run([sys.executable,'-m','exploratory.step4_harness.servility_colab_v024133',
                    '--stage',STAGE,'--adapters',ADAPTERS,'--receipt',str(stage/'receipt.json')], cwd=repo).returncode
    except BaseException:
        print('job_state_unknown: inspect Drive; delete runtime; do not restart')
        return 1


if __name__ == '__main__':
    start()
