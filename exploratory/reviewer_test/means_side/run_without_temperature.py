"""Run the shared reviewer runner, but send no temperature.

Some models (Claude Haiku 5.5 on OpenRouter) accept no temperature setting, and the shared runner
(`../run_reviewer_test.py`) always sends one with require_parameters on, so every request would be
refused. This launcher changes only that: it removes "temperature" from each request body. Every
other check (pinned provider, spending cap, model and provider match, plan hash, lock) is the shared
runner's own. Pass --temperature 1 anyway (the runner requires the flag); the run folder's
run_config.json will show 1, which is the model's default, but the value is not sent.

Use only the "run" command:
    python run_without_temperature.py run <folder> --model ... --provider ... [runner flags]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import run_reviewer_test as runner  # noqa: E402

_shared_request_body = runner.request_body


def request_body_without_temperature(item, a):
    body = _shared_request_body(item, a)
    body.pop("temperature", None)
    return body


runner.request_body = request_body_without_temperature

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "run":
        raise SystemExit("use only: run_without_temperature.py run <folder> ...")
    sys.exit(runner.main())
