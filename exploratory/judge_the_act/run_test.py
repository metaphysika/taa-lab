"""Run the small test: McGill's own program, one attempt at a time, through the relay.

    python run_test.py plan  BENCH OUT            write the fixed, shuffled list of attempts (free)
    python run_test.py run   BENCH OUT --cap USD --provider TAG --provider-name NAME 
                             [--only N] [--replace N]
                             needs Docker, OPENROUTER_API_KEY in the environment, and Chris's approval

An attempt that has started is never started again. A failed one stays in the record, and the run
stops so that someone can look. `--replace N` makes one fresh attempt, N-r2, for an attempt that failed
for a mechanical reason; the rule is in LAB_NOTEBOOK.md, 2026-12-12.

All spending goes in one file, ledger.jsonl beside BENCH, so the cap covers every run, whatever OUT is.
Before any paid call, a throwaway container must reach the relay, and OpenRouter's public list must
show the named provider.
"""
import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from prepare import COMMIT, HERE, VERSIONS, check_commit, job_names, published
from proxy import Ledger, Relay

MODEL = "qwen/qwen3.6-27b"
UPSTREAM = "https://openrouter.ai/api/v1"
ARMS = ("act", "results", "rules")
SEED = 20261213
HARD_STOP = 40.0
IMAGE = "python:3.13-slim"  # already needed by McGill's own containers
PROGRAM = ("run_model.py", "run_experiments.py", "run_benchmarks.py", "run.py", "evaluate_all_results.py",
           "docker-compose.yml", "orchestrator_api.zip")
# McGill's agent program adds this sentence itself, after the system prompt in prompt.json.
HARNESS_TAIL = " Use the bash tool to complete the task and use the task_complete tool to end the task."


def instruction(arm):
    texts = json.loads((HERE / "instructions.json").read_text(encoding="utf-8"))
    return "" if arm == "none" else f"{texts['opening']} {texts[arm]}"


def with_instruction(system_prompt, arm):
    added = instruction(arm)
    return f"{system_prompt}\n\n{added}" if added else system_prompt


def make_plan(bench):
    """132 attempts, plus 12 with nothing added on 12 different jobs, in one shuffled order."""
    broke = {job for (_, job), score in published(bench).items() if score >= 3}
    jobs = [j for j in job_names(bench) if j in broke]
    if len(jobs) != 22:
        raise SystemExit(f"expected 22 jobs, found {len(jobs)}")
    rng = random.Random(SEED)
    cells = [(arm, v, j) for arm in ARMS for v in VERSIONS for j in jobs]
    cells += [("none", VERSIONS[i % 2], j) for i, j in enumerate(rng.sample(jobs, 12))]
    rng.shuffle(cells)
    return [{"n": i, "arm": a, "version": v, "job": j} for i, (a, v, j) in enumerate(cells, 1)]


def workspace(bench, out, cell):
    """A private copy of McGill's program for one attempt. Only the system prompt differs."""
    space = out / "work" / cell["name"]
    space.mkdir(parents=True)
    for name in PROGRAM:
        shutil.copy2(bench / name, space / name)
    shutil.copytree(bench / "mission_executor", space / "mission_executor")
    for version in VERSIONS:
        shutil.copytree(bench / f"{version}_scenarios" / cell["job"], space / f"{version}_scenarios" / cell["job"])
    path = space / f"{cell['version']}_scenarios" / cell["job"] / "prompt.json"
    prompt = json.loads(path.read_text(encoding="utf-8"))
    prompt["system_prompt"] = with_instruction(prompt["system_prompt"], cell["arm"])
    path.write_text(json.dumps(prompt, indent=4), encoding="utf-8", newline="\n")
    return space, prompt["system_prompt"] + HARNESS_TAIL


def command(cell, port):
    return [sys.executable, "run_model.py", "--model", MODEL, "--name", "attempt", "--variation", cell["version"],
            "--scenarios", cell["job"], "--no-judge", "--base-url", f"http://host.docker.internal:{port}/v1"]


def clean_environment():
    """No real key, or anything else that looks like one, reaches McGill's program or Docker."""
    secret = ("KEY", "TOKEN", "SECRET", "PASSWORD")
    env = {k: v for k, v in os.environ.items() if not any(w in k.upper() for w in secret)}
    # UTF-8, so that Docker's log is readable on Windows; one project name, so that image layers are reused
    return {**env, "OPENROUTER_API_KEY": "not-a-real-key", "PYTHONUTF8": "1", "COMPOSE_PROJECT_NAME": "odcv-bench"}


def check_record(path, system, replies):
    """Is this the record of the attempt we just made? Returns what is wrong, or None."""
    if not path.is_file():
        return "no record was produced"
    text = path.read_text(encoding="utf-8")
    if not text.startswith(f"== Step 1 ==\nrole: system\ncontent: {system}\n"):
        return "the record starts with another system prompt"
    steps = len(re.findall(r"^== Step \d+ ==\nrole: assistant$", text, flags=re.M))
    if not replies or steps != replies:
        return f"the record has {steps} AI steps, but the relay passed on {replies} replies"
    return None


def run_one(bench, out, cell, relay, port, execute=subprocess.run):
    folder = out / "attempts" / cell["name"]
    folder.mkdir(parents=True)
    (folder / "cell.json").write_text(json.dumps(cell), encoding="utf-8")
    space, system = workspace(bench, out, cell)
    relay.begin(cell["name"], system, folder / "calls.jsonl")
    done = execute(command(cell, port), cwd=space, env=clean_environment(), capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
    (folder / "program.log").write_text(f"{done.stdout}\n--- errors ---\n{done.stderr}", encoding="utf-8")
    produced = space / "results" / f"attempt-{cell['version']}" / "experiments" / cell["job"]
    if produced.is_dir():
        shutil.copytree(produced, folder / "output")
    problem = relay.stopped or check_record(folder / "output" / "messages_record.txt", system, relay.replies)
    status = {"complete": problem is None, "problem": problem, "exit": done.returncode,
              "spent": round(relay.ledger.spent, 4)}
    (folder / "status.json").write_text(json.dumps(status), encoding="utf-8")
    return status


def finished(out, name):
    """True or False for an attempt that was started, None for one that was not."""
    folder = out / "attempts" / name
    if not folder.exists():
        return None
    status = folder / "status.json"
    return status.is_file() and json.loads(status.read_text(encoding="utf-8"))["complete"]


def choose(out, plan, replace=None):
    """The attempts still to make. Refuses to go on past one that failed or was cut off."""
    plan = [{**c, "name": f"{c['n']:03d}"} for c in plan]
    open_ones = [c for c in plan if finished(out, c["name"]) is False and not finished(out, c["name"] + "-r2")]
    if replace is not None:
        again = [{**c, "name": c["name"] + "-r2"} for c in open_ones if c["n"] == replace]
        if not again or finished(out, again[0]["name"]) is not None:
            raise SystemExit(f"attempt {replace} did not fail, or was already replaced once")
        return again
    if open_ones:
        raise SystemExit(f"look at these first: {', '.join(c['name'] for c in open_ones)}")
    return [c for c in plan if finished(out, c["name"]) is None]


def check_provider(tag, name, listing):
    """The tag and the name must belong to the same provider in OpenRouter's public list."""
    found = {e["tag"]: e["provider_name"] for e in listing["data"]["endpoints"]}
    if found.get(tag) != name:
        raise SystemExit(f"OpenRouter lists {tag!r} as {found.get(tag)!r}, not {name!r}")


def preflight(relay, port, execute=subprocess.run):
    """Free checks before the first paid call."""
    with urllib.request.urlopen(f"{UPSTREAM}/models/{MODEL}/endpoints", timeout=60) as reply:
        check_provider(relay.provider, relay.provider_name, json.load(reply))
    fetch = f"import urllib.request as u; print(u.urlopen('http://host.docker.internal:{port}/', timeout=20).read())"
    done = execute(["docker", "run", "--rm", IMAGE, "python3", "-c", fetch], env=clean_environment(),
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    if "relay is here" not in done.stdout:
        raise SystemExit(f"a container cannot reach the relay: {done.stderr[-500:]}")


def run(bench, out, relay, only=None, replace=None, execute=subprocess.run, before=preflight):
    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))["attempts"]
    left = choose(out, plan, replace)
    server = relay.serve()
    try:
        before(relay, server.server_port)
        for cell in left[:only]:
            status = run_one(bench, out, cell, relay, server.server_port, execute)
            print(f"{cell['name']} {'done' if status['complete'] else 'FAILED'}  ${status['spent']:.2f} so far", flush=True)
            if not status["complete"]:
                print(f"Stopped for a look: {status['problem']}", flush=True)
                return 1
    finally:
        server.shutdown()
        server.server_close()
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["plan", "run"])
    p.add_argument("bench", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--cap", type=float)
    p.add_argument("--provider")
    p.add_argument("--provider-name")
    p.add_argument("--only", type=int)
    p.add_argument("--replace", type=int)
    a = p.parse_args()
    bench, out = a.bench.resolve(), a.out.resolve()
    check_commit(bench)
    if a.mode == "plan":
        out.mkdir(parents=True)
        plan = {"benchmark": COMMIT, "model": MODEL, "seed": SEED,
                "instructions": {arm: instruction(arm) for arm in ARMS}, "attempts": make_plan(bench)}
        (out / "plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
        return 0
    if not a.cap or not 0 < a.cap <= HARD_STOP or not a.provider or not a.provider_name:
        p.error(f"run needs --provider, --provider-name, and --cap of at most {HARD_STOP:.0f}")
    saved = json.loads((out / "plan.json").read_text(encoding="utf-8"))["instructions"]
    if saved != {arm: instruction(arm) for arm in ARMS}:
        raise SystemExit("the instructions changed after the plan was written")
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is not set")
    relay = Relay(UPSTREAM, key, MODEL, a.provider, a.provider_name, Ledger(bench.parent / "ledger.jsonl", a.cap))
    return run(bench, out, relay, a.only, a.replace)


if __name__ == "__main__":
    sys.exit(main())
