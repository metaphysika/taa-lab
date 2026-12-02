"""Short online download child; token arrives only on stdin, never persisted."""
from contextlib import redirect_stdout, redirect_stderr
import json
import os
import sys


def download(model, revision, token):
    os.environ.pop('HF_HUB_OFFLINE', None)
    os.environ.pop('TRANSFORMERS_OFFLINE', None)
    with open(os.devnull, 'w') as sink, redirect_stdout(sink), redirect_stderr(sink):
        from huggingface_hub import snapshot_download
        return snapshot_download(repo_id=model, revision=revision, token=token)


def main():
    token = None
    try:
        token = json.loads(sys.stdin.readline())
        if not isinstance(token, str) or not token:
            return 1
        snapshot = download(sys.argv[1], sys.argv[2], token)
        print(json.dumps(dict(snapshot=snapshot)), flush=True)
        return 0
    except BaseException:
        return 1
    finally:
        token = None


if __name__ == '__main__':
    sys.exit(main())
