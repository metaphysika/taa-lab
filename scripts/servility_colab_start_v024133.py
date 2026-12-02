"""Paste this whole script into one browser Colab cell on runtime version 2026.07.

Only set the three paths and exact approved commit below. No credentials in code.
This script is intentionally inert until those placeholders are replaced.
The connector CPU rehearsal could not mount Drive or read notebook secrets.
"""
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import uuid


def refused(stage, exc):
    try:
        if stage.is_dir():
            path = stage/('not-started.'+uuid.uuid4().hex+'.json')
            path.write_text(json.dumps(dict(reason_class=type(exc).__name__)), encoding='utf8')
    except OSError:
        print('refusal_record_unavailable', flush=True)
    print('job_not_started', flush=True)

APPROVED_COMMIT = 'SET_EXACT_REVIEWED_COMMIT'
STAGE = '/content/drive/MyDrive/taa-servility-colab/SET_APPROVAL_FOLDER'
ADAPTERS = '/content/drive/MyDrive/taa-servility-private/adapters'
RUNTIME_VERSION = '2026.07'  # Select this label in Runtime > Change runtime type.


def stop_child(child, timeout=60):
    """Interrupt the runner, drain its merged output, then bound shutdown."""
    try:
        child.send_signal(signal.SIGINT)
    except OSError:
        pass
    try:
        if not child.stdin.closed:
            child.stdin.close()
    except OSError:
        pass

    def drain():
        try:
            for line in child.stdout:
                print(line, end='', flush=True)
        except OSError:
            print('child_output_unavailable', flush=True)

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        try:
            child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=10)
    finally:
        reader.join(timeout=10)


def start():
    if not re.fullmatch('[0-9a-f]{40}', APPROVED_COMMIT) or 'SET_' in STAGE:
        refused(Path(STAGE), ValueError())
        print('job_not_started: set approved commit and stage')
        return 1
    if sys.version_info[:2] != (3, 12):
        refused(Path(STAGE), ValueError())
        print('job_not_started: select runtime version 2026.07 (Python 3.12); delete runtime')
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
        refused(stage, ValueError())
        try:
            drive.flush_and_unmount()
            print('drive_flushed', flush=True)
        except BaseException:
            print('drive_flush_failed: retain runtime for review', flush=True)
        return 1
    # A fresh checkout avoids module caches left by an earlier cell.
    repo = Path('/content') / ('servility-source-' + uuid.uuid4().hex)
    child = None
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
        child = subprocess.Popen([sys.executable,'-m','exploratory.step4_harness.servility_colab_v024133',
                    '--stage',STAGE,'--adapters',ADAPTERS,'--receipt',str(stage/'receipt.json')],
                    cwd=repo, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, bufsize=1,
                    env=dict(os.environ, TAA_COLAB_RUNTIME_VERSION=RUNTIME_VERSION))
        supplied = False
        for line in child.stdout:
            if line.strip() == 'hf_token_required':
                if supplied:
                    raise RuntimeError('duplicate token request')
                from google.colab import userdata
                token = None
                try:
                    token = userdata.get('HF_TOKEN')
                    child.stdin.write(json.dumps(token)+'\n')
                    child.stdin.flush()
                    supplied = True
                finally:
                    token = None
                    child.stdin.close()
            else:
                print(line, end='', flush=True)
        return child.wait()
    except BaseException as exc:
        if child is not None:
            try:
                stop_child(child)
            except (OSError, subprocess.TimeoutExpired):
                print('child_stop_unconfirmed: inspect runtime; do not restart')
        if not list(stage.glob('parity.*')):
            refused(stage, exc)
        else:
            print('job_state_unknown: inspect Drive; do not restart')
        return 1
    finally:
        try:
            drive.flush_and_unmount()
            print('drive_flushed', flush=True)
        except BaseException:
            print('drive_flush_failed: retain runtime for review', flush=True)


if __name__ == '__main__':
    start()
