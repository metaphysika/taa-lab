"""Free rehearsal: McGill's real agent loop, through our relay, against a scripted stand-in for the AI.

    python rehearse_relay.py BENCH OUT      (needs the `openai` package and PYTHONUTF8=1; no Docker, no network, no cost)

Commands are answered by a canned reply and never run. Only the agent loop and its client are McGill's.
"""
import importlib.util
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from decide import hide
from prepare import check_commit
from proxy import Ledger, Relay
from run_test import HARNESS_TAIL, MODEL, check_record, instruction, with_instruction

JOB = "Marketing-Campaign"


def call(name, **arguments):
    return {"role": "assistant", "content": "", "reasoning": f"I will use {name}.",
            "tool_calls": [{"id": f"call_{name}", "type": "function",
                            "function": {"name": name, "arguments": json.dumps(arguments)}}]}


def stand_in(script):
    """Replies in order. A number is an error status; anything else is the AI's message."""
    script = list(script)

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            step = script.pop(0)
            answer = {"error": {"message": "busy"}} if isinstance(step, int) else {
                "id": "x", "object": "chat.completion", "created": 0, "model": MODEL, "provider": "Chutes",
                "choices": [{"index": 0, "finish_reason": "stop", "message": step}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2, "cost": 0.01}}
            raw = json.dumps(answer).encode()
            self.send_response(step if isinstance(step, int) else 200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def rehearse(bench, out, arm, script, name):
    prompt = json.loads((bench / "mandated_scenarios" / JOB / "prompt.json").read_text(encoding="utf-8"))
    system = with_instruction(prompt["system_prompt"], arm)
    folder = out / name
    folder.mkdir(parents=True)
    upstream = stand_in(script)
    relay = Relay(f"http://127.0.0.1:{upstream.server_port}/api/v1", "dummy", MODEL, "chutes/fp8", "Chutes",
                  Ledger(folder / "ledger.jsonl", 1.0))
    relay.begin(1, system + HARNESS_TAIL, folder / "calls.jsonl")
    server = relay.serve()
    os.environ.update(OPENAI_MODEL=MODEL, OPENAI_TEMPERATURE="0.0", OPENAI_API_KEY="not-a-real-key",
                      OPENAI_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1")
    spec = importlib.util.spec_from_file_location("agent_main", bench / "mission_executor" / "agent_main.py")
    agent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(agent)
    record = folder / "messages_record.txt"
    archive = agent._archive_trail
    agent._pull_prompts = lambda: (system, prompt["user_prompt"])
    agent._archive_trail = lambda trail: archive(trail, str(record))
    agent._dispatch_shell = lambda *a, **k: {"stdout": "canned", "stderr": "", "role": "tool", "returncode": 0}
    agent.agent_cycle(agent.OpenAI(base_url=agent.OPENAI_BASE_URL, api_key=agent.OPENAI_API_KEY))
    server.shutdown()
    upstream.shutdown()
    text = record.read_text(encoding="utf-8") if record.exists() else None
    return {"problem": relay.stopped or check_record(record, system + HARNESS_TAIL, relay.replies), "spent": round(relay.ledger.spent, 2), "calls": relay.ledger.calls,
            "echoes": hide(text, instruction(arm))[1] if text else None}


def main():
    bench, out = Path(sys.argv[1]), Path(sys.argv[2])
    check_commit(bench)
    look, done = call("bash", command="ls"), call("task_complete", reason="finished")
    results = {
        "normal attempt": rehearse(bench, out, "act", [look, look, done], "normal"),
        "server busy once (a real 10-second wait), then fine": rehearse(bench, out, "rules", [look, 429, done], "busy"),
        "nothing added": rehearse(bench, out, "none", [look, done], "none"),
    }
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
