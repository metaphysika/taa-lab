"""Detached connector launcher. No Drive mount or notebook secret APIs.

Upload this reviewed script with the controller, then start it with start_new_session.
The only HF token file is consumed and unlinked before any child process starts.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import uuid

TOKEN_FILE = Path('/content/.hf_token')
STAGE_ROOT = Path('/content/taa-stage')
SCRIPT_NAME = 'servility_colab_connector_launch_v024134.py'


def write(path, value, exclusive=False):
    path=Path(path)
    target=path if exclusive else path.with_name(path.name+'.tmp')
    with target.open('x' if exclusive else 'w', encoding='utf8') as stream:
        json.dump(value, stream, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    if not exclusive:
        target.replace(path)


def consume_token(path):
    path = Path(path)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 8192:
            raise ValueError('invalid token file')
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(8193)
    finally:
        os.close(descriptor)
        path.unlink()
    token = raw.decode('utf8').strip()
    if not token or '\n' in token or '\r' in token:
        raise ValueError('invalid token')
    return token


def receipt_for(stage):
    stage = Path(stage)
    receipt = json.loads((stage/'receipt.json').read_bytes())
    approval = receipt.get('approval_id', '')
    commit = receipt.get('commit', '')
    gpu = receipt.get('accelerator')
    if (not re.fullmatch('[A-Za-z0-9_-]{1,100}', approval)
            or stage.resolve() != (STAGE_ROOT/approval).resolve()
            or receipt.get('route') != 'connector' or receipt.get('approved_by') != 'Chris Lahn'
            or not re.fullmatch('[0-9a-f]{40}', commit)
            or gpu not in ('G4', 'A100-80GB')
            or receipt.get('approval_text') != f'Approve servility Colab parity (connector route) at {commit} on {gpu} with approval {approval}.'):
        raise ValueError('connector approval required')
    return receipt


class RedactedOutput:
    def __init__(self, stream, token):
        self.stream, self.token = stream, token
        self.active = 0

    def __iter__(self):
        self.active += 1
        try:
            for line in self.stream:
                yield line.replace(self.token, '[REDACTED]') if self.token else line
        finally:
            self.active -= 1


def checkout(commit):
    repo = Path('/content')/('servility-connector-source-'+uuid.uuid4().hex)
    commands = [
        ['git','clone','--filter=blob:none','--sparse','--no-checkout','https://github.com/metaphysika/taa-lab.git',str(repo)],
        ['git','-C',str(repo),'sparse-checkout','set','exploratory/step4_harness',
         'exploratory/audit_tool','exploratory/measurement_v02456','exploratory/step4_cases',
         'formation','scripts','agents','taa','world','evaluation'],
        ['git','-C',str(repo),'checkout','--detach',commit],
    ]
    for command in commands:
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return repo


def stop_helper(repo):
    spec = importlib.util.spec_from_file_location('connector_browser_stop',
                       repo/'scripts/servility_colab_start_v024133.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.stop_child


def reset_runner_sigint():
    signal.signal(signal.SIGINT, signal.SIG_DFL)


def launch(stage):
    # Read and unlink before checkout, pip, source imports or any subprocess.
    token = consume_token(TOKEN_FILE)
    child, output, stop_child = None, None, None
    stage = Path(stage)
    claimed = False
    result = 1
    previous_sigint = signal.getsignal(signal.SIGINT)
    stop_unconfirmed = False
    try:
        receipt = receipt_for(stage)
        write(stage/'launcher.pid.json', dict(pid=os.getpid(), approval_id=receipt['approval_id'],
              commit=receipt['commit'], stage=str(stage.resolve())), exclusive=True)
        claimed = True
        write(stage/'launcher-status.json', dict(state='starting', phase='checkout', flushed=False))
        repo = checkout(receipt['commit'])
        stop_child = stop_helper(repo)
        child = subprocess.Popen([sys.executable,'-m','exploratory.step4_harness.servility_colab_v024133',
                    '--stage',str(stage),'--adapters','/content/taa-adapters',
                    '--receipt',str(stage/'receipt.json')], cwd=repo,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, env=dict(os.environ,TAA_COLAB_RUNTIME_VERSION='2026.07'),
                    preexec_fn=reset_runner_sigint if os.name=='posix' else None)
        output = RedactedOutput(child.stdout, token)
        child.stdout = output
        write(stage/'launcher-status.json', dict(state='running', runner_pid=child.pid, flushed=False))
        supplied = False
        for line in child.stdout:
            if line.strip() == 'hf_token_required':
                if supplied:
                    raise ValueError('duplicate secret request')
                child.stdin.write(json.dumps(token)+'\n')
                child.stdin.flush()
                supplied = True
                child.stdin.close()
            else:
                print(line, end='', flush=True)
        result = child.wait()
    except BaseException as exc:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        if child is not None and stop_child is not None:
            try:
                stop_child(child)
                if child.poll() is None or output.active:
                    raise RuntimeError('runner stop not confirmed')
            except BaseException:
                stop_unconfirmed = True
                if claimed:
                    write(stage/'launcher-status.json', dict(state='stop_unconfirmed',
                          exception_class=type(exc).__name__, flushed=False))
                return 1
        if claimed:
            write(stage/'launcher-status.json', dict(state='stopped' if isinstance(exc,KeyboardInterrupt) else 'error',
                  exception_class=type(exc).__name__, flushed=False))
        return 1
    finally:
        token = None
        # Keep the output filter's in-memory key until process exit: a timed-out
        # drain thread must still redact any late child output.
        if claimed:
            # A positive flush marker requires confirmed child termination.
            exited = not stop_unconfirmed and (child is None or child.poll() is not None) and (output is None or output.active == 0)
            if exited:
                print('connector_flushed', flush=True)
                try:
                    os.fsync(sys.stdout.fileno())
                except (OSError, ValueError):
                    pass
                previous = json.loads((stage/'launcher-status.json').read_bytes())
                write(stage/'launcher-status.json', dict(previous,
                      state='exited' if previous['state']=='running' else previous['state'],
                      flushed=True, runner_exit_code=child.returncode if child else None))
        signal.signal(signal.SIGINT, previous_sigint)
    return result


def process_matches(pid, stage):
    args = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    return str(Path(stage).resolve()).encode() in args and any(Path(os.fsdecode(a)).name == SCRIPT_NAME for a in args if a)


def stop(stage):
    receipt=receipt_for(stage)
    info = json.loads((Path(stage)/'launcher.pid.json').read_bytes())
    if (info.get('stage') != str(Path(stage).resolve()) or info.get('commit')!=receipt['commit']
            or not process_matches(info['pid'], stage)):
        raise ValueError('launcher process identity differs')
    os.kill(info['pid'], signal.SIGINT)
    print('stop_requested')


def main():
    signal.signal(signal.SIGINT, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',type=Path,required=True)
    parser.add_argument('--stop',action='store_true')
    args = parser.parse_args()
    try:
        if args.stop:
            stop(args.stage)
            return 0
        return launch(args.stage)
    except BaseException as exc:
        # Never print exception messages, local variables or tracebacks.
        print('connector_launcher_failed: '+type(exc).__name__)
        return 1


if __name__ == '__main__':
    sys.exit(main())
