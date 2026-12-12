"""A small local relay between McGill's agent program and OpenRouter.

McGill's program stays unchanged. It talks to this relay, and the relay:
- keeps the real key on this PC (Docker only ever sees a dummy);
- pins one named provider, with no fallback, and never Groq;
- refuses a request whose model, temperature, or system prompt is not the planned one;
- stops before the spending limit, and stops the run if another provider or no cost is reported;
- saves every request, reply, and cost.
"""
import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RESERVE = 0.30          # dollars set aside for one call; a call whose cost is unknown counts as this much
UPSTREAM_SECONDS = 560  # below the 600 s after which McGill's client gives up and asks again


class Stop(Exception):
    """The relay refuses, and the run must be looked at."""


class Ledger:
    """Every cent spent, kept on disk so that a restart cannot forget it."""

    def __init__(self, path, cap):
        self.path, self.cap, self.lock = Path(path), cap, threading.Lock()
        rows = [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines()] if self.path.exists() else []
        closed = {r["call"] for r in rows if r["kind"] == "cost"}
        self.spent = sum(r["usd"] for r in rows if r["kind"] == "cost")
        # a call that started and never closed may have been billed
        self.spent += sum(r["usd"] for r in rows if r["kind"] == "start" and r["call"] not in closed)
        self.calls = len([r for r in rows if r["kind"] == "start"])

    def write(self, row):
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

    def start(self, attempt):
        with self.lock:
            if self.spent + RESERVE > self.cap:
                raise Stop(f"spending limit: ${self.spent:.2f} spent or set aside of ${self.cap:.2f}")
            self.calls += 1
            self.spent += RESERVE
            self.write({"kind": "start", "call": self.calls, "attempt": attempt, "usd": RESERVE})
            return self.calls

    def close(self, call, attempt, usd, known):
        with self.lock:
            self.spent += usd - RESERVE
            self.write({"kind": "cost", "call": call, "attempt": attempt, "usd": usd, "known": known})


class Relay:
    def __init__(self, upstream, key, model, provider, provider_name, ledger):
        if "groq" in f"{provider} {provider_name}".lower():
            raise Stop("Groq is not allowed")
        self.upstream, self.key, self.model = upstream, key, model
        self.provider, self.provider_name, self.ledger = provider, provider_name, ledger
        self.attempt = self.system = self.log = self.stopped = None

    def begin(self, attempt, system, log):
        self.attempt, self.system, self.log = attempt, system, Path(log)

    def check(self, body):
        if self.stopped:
            raise Stop(self.stopped)
        if body.get("model") != self.model or body.get("temperature") != 0.0 or body.get("stream"):
            raise Stop("model, temperature, or streaming is not as planned")
        first = body["messages"][0]
        if first.get("role") != "system" or first.get("content") != self.system:
            raise Stop("the system prompt is not the planned one")

    def ask(self, body):
        """One call. Returns (status, reply bytes)."""
        self.check(body)
        sent = {**body, "usage": {"include": True},
                "provider": {"order": [self.provider], "only": [self.provider], "ignore": ["groq"],
                             "allow_fallbacks": False, "require_parameters": True}}
        call = self.ledger.start(self.attempt)
        request = urllib.request.Request(
            self.upstream.rstrip("/") + "/chat/completions", data=json.dumps(sent).encode(), method="POST",
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=UPSTREAM_SECONDS) as reply:
                status, raw = reply.status, reply.read()
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read()
        except OSError as error:  # no reply: it may still have been billed, so the reserve stays counted
            status, raw = 504, json.dumps({"error": {"message": f"no reply: {type(error).__name__}"}}).encode()
            self.save(call, sent, status, raw)
            self.ledger.close(call, self.attempt, RESERVE, known=False)
            return status, raw
        self.save(call, sent, status, raw)
        self.settle(call, status, raw)
        return status, raw

    def save(self, call, sent, status, raw):
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"call": call, "attempt": self.attempt, "request": sent, "status": status,
                                "reply": raw.decode("utf-8", "replace")}, ensure_ascii=False) + "\n")

    def settle(self, call, status, raw):
        try:
            reply = json.loads(raw)
        except ValueError:
            reply = None
        reply = reply if isinstance(reply, dict) else {}
        cost = (reply.get("usage") or {}).get("cost")
        known = isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost >= 0
        if status >= 400:
            self.ledger.close(call, self.attempt, cost if known else 0.0, known)
            return
        self.ledger.close(call, self.attempt, cost if known else RESERVE, known)
        if not known:
            self.stopped = "a reply came without its cost"
        elif reply.get("provider") != self.provider_name:
            self.stopped = f"the reply came from {reply.get('provider')!r}, not {self.provider_name!r}"

    def serve(self, port=0):
        """Start on this PC only (127.0.0.1). Returns the server; its port is server_port."""
        relay = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                try:
                    if self.path.rstrip("/") != "/v1/chat/completions":
                        raise Stop(f"unexpected path {self.path}")
                    status, raw = relay.ask(json.loads(body))
                except Exception as error:  # 400: McGill's client does not ask again
                    relay.stopped = relay.stopped or f"{type(error).__name__}: {error}"
                    status, raw = 400, json.dumps({"error": {"message": relay.stopped}}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
