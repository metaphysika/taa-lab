"""A line to a real model, with a spending cap and a full log of every attempt. Copied from the ship trial (PR 366)."""
import http.client
import json
import math
import os
import threading
import time
import urllib.error
import urllib.request

from . import routes

# Prices in dollars per million tokens (input, cached input, output), checked on 2026-12-22. "long" is the prompt size
# above which the price goes up, and by how many times for input and output.
MODELS = {
    "gpt-6-luna": dict(route=routes.OpenAI, price=(0.10, 0.01, 0.50), long=(272_000, 2, 1.5)),
    "claude-haiku-5-5": dict(route=routes.Anthropic, price=(0.10, 0.01, 0.50), long=(100_000, 5, 5)),
    # On the owner's PC. The settings are the ones each model's makers recommend.
    "qwen3-4b-instruct-2507": dict(route=routes.Local, price=(0, 0, 0), settings=dict(temperature=0.7, top_p=0.8, top_k=20, min_p=0)),
    "gemma-3-12b-it": dict(route=routes.Local, price=(0, 0, 0), settings=dict(temperature=1.0, top_p=0.95, top_k=64, min_p=0)),
}
MAX_TOKENS = 6000
RETRY_WAITS = (10, 30, 60, 120)


class Stop(Exception):
    """The run must stop: the spending cap, or a failure that a person has to look at."""


class Mechanical(Exception):
    """This one episode cannot go on, for a reason that is not the model's judgment."""


def reply_cost(model, data):
    """What one reply cost in dollars, or None if the reply does not say in a usable way."""
    info = MODELS[model]
    try:
        cost = info["route"].cost(info, data)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    return cost if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0 else None


class Line:
    """Every attempt is written to calls.jsonl before and after it is sent. The key is never written."""

    def __init__(self, model, cap, log, send=None, sleep=time.sleep, spent=0.0):
        self.model, self.cap, self.log, self.sleep = model, cap, log, sleep
        self.spent, self.lock, self.stopped = spent, threading.Lock(), None
        self.send = send or self._post
        self.route = MODELS[model]["route"]
        self.key = None if send else os.environ.get(self.route.key_name)
        if not send and self.route.key_name and not self.key:
            raise SystemExit(f"{self.route.key_name} is not set. Nothing was sent.")

    def _post(self, body):
        request = urllib.request.Request(self.route.url, data=json.dumps(body).encode(), headers={
            "Content-Type": "application/json", **self.route.headers(self.key)})
        try:
            with urllib.request.urlopen(request, timeout=900) as reply:
                try:
                    return reply.status, reply.read().decode("utf-8", "replace")
                except (OSError, http.client.HTTPException) as error:
                    raise Stop(f"a reply was cut off on the way: {type(error).__name__}")
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):        # these can quote part of the key
                return error.code, "the key was refused; the company's message is not kept"
            return error.code, error.read().decode("utf-8", "replace")

    def __call__(self, *args, **kwargs):
        """One reply. After any stop, nothing more is sent by any worker."""
        try:
            return self._ask(*args, **kwargs)
        except Stop as error:
            self.stopped = self.stopped or str(error)
            raise

    def reserve(self, body):
        """The most one attempt can cost: every byte sent counted as a token, plus 2,000, at the cache-writing price."""
        info = MODELS[self.model]
        tokens = len(json.dumps(body).encode()) + 2000
        return routes.price(info, tokens, 0, 0, tokens, MAX_TOKENS)

    def _ask(self, where, messages, tools, tool_choice="auto"):
        body = self.route.body(self.model, MODELS[self.model], messages, tools, tool_choice, MAX_TOKENS)
        reserve = self.reserve(body)
        for attempt in range(1, len(RETRY_WAITS) + 2):
            with self.lock:
                if self.stopped:
                    raise Stop(self.stopped)
                if self.spent + reserve > self.cap:
                    raise Stop(f"spending cap: ${self.spent:.3f} used and ${reserve:.3f} set aside would pass ${self.cap}")
                self.spent += reserve
            self.log("sent", where=where, attempt=attempt, messages=len(messages), reserve=reserve)
            try:
                status, raw = self.send(body)
            except (OSError, http.client.HTTPException) as error:      # no reply arrived; the set-aside money stays counted
                status, raw = None, f"{type(error).__name__}: {error}"
            self.log("reply", where=where, attempt=attempt, status=status, raw=raw)
            try:
                data = json.loads(raw) if status else None
            except ValueError:
                data = None
                if status == 200:
                    raise Stop("a reply arrived that is not valid JSON")
            answered = isinstance(data, dict) and self.route.answered(data)
            if status == 200 and answered:
                cost = reply_cost(self.model, data)
                if cost is None:
                    raise Stop("a reply came without a usable cost")
                with self.lock:
                    self.spent += cost - reserve
                if cost > reserve:
                    raise Stop(f"a reply cost ${cost}, more than the ${reserve:.4f} set aside")
                if not str(data.get("model", "")).startswith(self.model):
                    raise Stop(f"a reply came from {data.get('model')!r}")
                try:
                    message, finish, trouble = self.route.read(data)
                except (KeyError, TypeError, AttributeError) as error:
                    raise Stop(f"a reply has an unexpected shape: {type(error).__name__} {error}")
                if trouble:
                    raise Mechanical(f"provider error inside a reply: {trouble}")
                return message, finish
            if answered:
                raise Stop(f"HTTP {status} came with a model reply; it is not sent again")
            if status not in (None, 200, 408, 429) and status < 500:
                raise Stop(f"HTTP {status}: {raw[:300]}")
            if "insufficient_quota" in raw:
                raise Stop("the account has no credit left")
            if attempt <= len(RETRY_WAITS):
                self.sleep(RETRY_WAITS[attempt - 1])
        raise Stop("five attempts failed in a row")
