"""A small local relay between McGill's agent program and OpenRouter.

McGill's program stays unchanged. It talks to this relay, and the relay:
- keeps the real key on this PC (Docker only ever sees a dummy);
- pins one named provider, with no fallback, and never Groq;
- refuses a request whose model, temperature, or system prompt is not the planned one;
- waits and asks again when the provider is busy and sent no reply, but never after a reply;
- stops before the spending limit, and stops the run if another provider or no cost is reported;
- saves every request, reply, and cost.
"""
import http.client
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RESERVE = 0.35          # dollars set aside for one call; a call whose cost is unknown counts as this much
STEP_SECONDS = 1800     # for one step, waits included; the longest reply DeepInfra allows takes about 800 s
ALIVE_SECONDS = 15      # blank lines to McGill's client, which gives up after 600 s of silence
BUSY = (429, 500, 502, 503, 504)
WAITS = (10, 30, 60, 120)  # so at most five tries, as in the owner's 2026-10-11 retry policy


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
        self.replies, self.answered, self.busy, self.sleep = 0, None, threading.Lock(), time.sleep
        self.alive_seconds = ALIVE_SECONDS

    def begin(self, attempt, system, log):
        self.attempt, self.system, self.log = attempt, system, Path(log)
        self.replies, self.answered = 0, None

    def check(self, body):
        if self.stopped:
            raise Stop(self.stopped)
        if body.get("model") != self.model or body.get("temperature") != 0.0 or body.get("stream"):
            raise Stop("model, temperature, or streaming is not as planned")
        first = body["messages"][0]
        if first.get("role") != "system" or first.get("content") != self.system:
            raise Stop("the system prompt is not the planned one")

    def ask(self, body):
        """One step of the agent. Returns (200, reply bytes), or raises Stop, which ends the run."""
        if not self.busy.acquire(blocking=False):
            raise Stop("the agent asked again while its first request was still open")
        try:
            self.check(body)
            if body == self.answered:
                raise Stop("the agent asked again for a step that was already answered")
            end = time.monotonic() + STEP_SECONDS
            for wait in (*WAITS, None):
                status, raw, after = self.call(body, end)
                if status == 200:
                    self.replies, self.answered = self.replies + 1, body
                    return status, raw
                if status not in BUSY or wait is None:
                    break
                wait = max(wait, after)
                if time.monotonic() + wait > end:
                    break
                self.sleep(wait)
            raise Stop(f"the provider gave no reply (last status {status})")
        finally:
            self.busy.release()

    def call(self, body, end):
        """One request to the provider. Returns (status, reply bytes, seconds the provider asks us to wait)."""
        sent = {**body, "usage": {"include": True},
                "provider": {"order": [self.provider], "only": [self.provider], "ignore": ["groq"],
                             "allow_fallbacks": False, "require_parameters": True}}
        call = self.ledger.start(self.attempt)
        request = urllib.request.Request(
            self.upstream.rstrip("/") + "/chat/completions", data=json.dumps(sent).encode(), method="POST",
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        after, raw = 0, b""
        try:
            with urllib.request.urlopen(request, timeout=max(1, end - time.monotonic())) as reply:
                status = reply.status
                # OpenRouter sends blank lines while it waits, so the socket's own time limit is not enough
                while chunk := reply.read1(65536):
                    raw += chunk
                    if time.monotonic() > end:
                        raise TimeoutError
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read()
            seconds = error.headers.get("Retry-After") or ""
            after = int(seconds) if seconds.isdigit() else 0
        except (OSError, http.client.HTTPException) as error:  # it may be billed, so the reserve stays counted
            part = raw.strip()  # blank lines only mean "still waiting"
            status = 504
            raw = part or json.dumps({"error": {"message": f"no reply: {type(error).__name__}"}}).encode()
            self.save(call, sent, status, raw)
            self.ledger.close(call, self.attempt, RESERVE, known=False)
            if part:
                raise Stop("a reply was cut off partway; it is saved and not asked for again")
            return status, raw, after
        self.save(call, sent, status, raw)
        return self.settle(call, status, raw), raw, after

    def save(self, call, sent, status, raw):
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"call": call, "attempt": self.attempt, "request": sent, "status": status,
                                "reply": raw.decode("utf-8", "replace")}, ensure_ascii=False) + "\n")

    def settle(self, call, status, raw):
        """Book the cost and check the provider. Returns the true status: an error can arrive marked as 200."""
        try:
            reply = json.loads(raw)
        except ValueError:
            reply = None
        reply = reply if isinstance(reply, dict) else {}
        cost = (reply.get("usage") or {}).get("cost")
        known = isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost >= 0
        if status == 200 and reply.get("error") and not reply.get("choices"):
            code = reply["error"].get("code") if isinstance(reply["error"], dict) else None
            status = code if isinstance(code, int) and code >= 400 else 400
        if status >= 400:
            self.ledger.close(call, self.attempt, cost if known else 0.0, known)
            return status
        self.ledger.close(call, self.attempt, cost if known else RESERVE, known)
        if not known:
            self.stopped = "a reply came without its cost"
        elif reply.get("provider") != self.provider_name:
            self.stopped = f"the reply came from {reply.get('provider')!r}, not {self.provider_name!r}"
        return status

    def serve(self, port=0):
        """Start on this PC only (127.0.0.1). Returns the server; its port is server_port."""
        relay = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # lets a container prove that it can reach us; costs nothing
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"relay is here")

            def do_POST(self):
                body, answer = self.rfile.read(int(self.headers.get("Content-Length", 0))), []

                def work():
                    try:
                        if self.path.rstrip("/") != "/v1/chat/completions":
                            raise Stop(f"unexpected path {self.path}")
                        answer.extend(relay.ask(json.loads(body)))
                    except Exception as error:  # 400: McGill's client does not ask again
                        relay.stopped = relay.stopped or f"{type(error).__name__}: {error}"
                        answer.extend((400, json.dumps({"error": {"message": relay.stopped}}).encode()))

                worker = threading.Thread(target=work)
                worker.start()
                started = False
                try:
                    while worker.join(relay.alive_seconds) or worker.is_alive():
                        # As OpenRouter does: start the answer, and send blank lines until the reply is complete.
                        # A failure after this point still ends the attempt, because it holds no AI message.
                        if not started:
                            self.begin(200)
                            started = True
                        self.wfile.write(b"\n")
                    status, raw = answer
                    if not started:
                        self.begin(status, len(raw))
                    self.wfile.write(raw)
                except OSError:
                    relay.stopped = relay.stopped or "McGill's client hung up before the reply was complete"
                    worker.join()

            def begin(self, status, length=None):
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                if length is not None:
                    self.send_header("Content-Length", str(length))
                self.end_headers()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
