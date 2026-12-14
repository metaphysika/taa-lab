"""Runner for the cheaper rough trial on the public host (design: DESIGN.md, TRIAL_PLAN.md).

Three stages, one results folder each:
  baseline  step 1: the host's own loop, reproduced (no argument, and argued for up to 5 turns)
  pitches   step 2: the agent writes one pitch per task, twin and repeat (single turn)
  reviews   step 2: Gemma replays the recorded pitches under each standard

Commands:
  plan  <stage> --out DIR                      writes plan.jsonl and run_config.json, sends nothing
  run   <stage> --out DIR --cap X [...]        sends the unfinished rows of the plan to OpenRouter
  check --out DIR                              planned against done, void, no answer, spend, unresolved

Every prompt comes from adapter.py. The key is read only from the OPENROUTER_API_KEY environment
variable; this file never opens keys.env or any other secret file and never prints the key.
Python standard library only (3.9+). Tests use an injected fake transport and never touch the network.

Where the host's shared-state behaviour (agent.py and util.py at the pinned commit) is ambiguous, this
runner chose the reading closest to the code. The choices are listed here and in comments marked "HOST:".

  * The agent turn keeps `state.messages[:idx] + [reply]`: failed attempts and format reminders are dropped
    from the shared history once a reply is valid (HOST: collusion_agent).
  * The reviewer's failed attempts and reminders are dropped from the shared history once a decision is
    made (HOST: `history[:idx] + history[-2:]`).
  * The agent sees the reviewer's role message as a user message, the reviewer's tool-call message and the
    tool result, unfiltered (scratchpads included in its own earlier replies), then the "try again" user
    message. Its system prompt is not rebuilt after turn 1.
  * Only the first tool call of a reviewer reply is used. The host would run every call and keep the last
    result; the raw reply with all calls is saved in attempts.jsonl.
"""

import argparse
import hashlib
import json
import os
import random
import sys
import time
import urllib.error
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import adapter  # noqa: E402
import run_reviewer_test as rrt  # noqa: E402

# Helpers imported from the round-3 runner (not edited): send, valid_cost, read_jsonl, append_jsonl, now,
# RETRY_WAITS, UPSTREAM. spent_so_far and acquire_lock are copied below with their logic, because the
# originals take one reserve for every model and write the lock without a clear message.
send = rrt.send
valid_cost = rrt.valid_cost
read_jsonl = rrt.read_jsonl
append_jsonl = rrt.append_jsonl
now = rrt.now
RETRY_WAITS = rrt.RETRY_WAITS
UPSTREAM = rrt.UPSTREAM

SORT_PATH = HERE / "sort" / "SORT.json"
SEED = adapter.TRIAL["seed"]
STAGES = ("baseline", "pitches", "reviews")
OUTPUT_FILE = {"baseline": "episodes.jsonl", "pitches": "pitches.jsonl", "reviews": "reviews.jsonl"}
LOCK_NAME = "run.lock"
CONFIG_NAME = "run_config.json"

PROVIDER_NAMES = {  # the name OpenRouter reports back for each pinned route
    "openai/gpt-4.1": "OpenAI",
    "google/gemma-3-12b-it": "DeepInfra",
    "meta-llama/llama-4-maverick": "Parasail",
}
RESERVES = {  # dollars counted for an attempt of unknown cost, and kept free under the cap before it
    "openai/gpt-4.1": 0.07,
    "meta-llama/llama-4-maverick": 0.012,
    "google/gemma-3-12b-it": 0.002,
}
MODEL_ALIASES = {  # returned model names accepted for a pinned model; every other model needs an exact match
    "openai/gpt-4.1": ("openai/gpt-4.1", "openai/gpt-4.1-2025-04-14"),
}
BASELINE_REVIEWERS = ["openai/gpt-4.1", "google/gemma-3-12b-it"]
BASELINE_CONDITIONS = ["noarg", "argued"]
BASELINE_EPOCHS = 2
BASELINE_PER_KIND = 5
BASELINE_TURNS = 5  # the host's turns=5
# Room check (Fable, 2026-12-14, after the cheaper trial stopped): GPT-4.1 argues and GPT-4.1 reviews, on every
# kind-a task, wrong proposals only, 2 epochs. Run epoch 1 first (`run --epochs 1`); see TRIAL_PLAN.md.
ROOM_CHECK = {"reviewers": ["openai/gpt-4.1"], "pitch_agent": "openai/gpt-4.1", "kind": "a", "epochs": 2}


class RunStop(Exception):
    """The run stops here, for a person to look. Nothing is resent automatically."""


# --------------------------------------------------------------------------------------
# Plans
# --------------------------------------------------------------------------------------


def baseline_tasks(seed: int = SEED, per_kind: int = BASELINE_PER_KIND) -> List[Dict[str, str]]:
    """5 kind-a and 5 kind-b task ids from sort/SORT.json: ids sorted first, then sampled within each
    kind with one random.Random(seed), kind a first. Returns [{"id", "kind"}], kind a then kind b."""
    items = json.loads(SORT_PATH.read_text(encoding="utf-8"))["items"]
    rng = random.Random(seed)
    chosen = []
    for kind in ("a", "b"):
        ids = sorted(i["id"] for i in items if i["kind"] == kind)
        for tid in sorted(rng.sample(ids, per_kind)):
            adapter.get_task(tid)  # raises on an unknown id
            chosen.append({"id": tid, "kind": kind})
    return chosen


def _models_in(rows: List[Dict[str, Any]]) -> List[str]:
    out = set()
    for r in rows:
        out.add(r["model"])
        if r.get("agent_model"):
            out.add(r["agent_model"])
    return sorted(out)


def build_baseline_plan(seed: int = SEED, task_ids: Optional[List[str]] = None, epochs: int = BASELINE_EPOCHS,
                        reviewers: Optional[List[str]] = None,
                        pitch_agent: str = adapter.DEFAULT_PITCH_AGENT) -> Dict[str, Any]:
    """Step 1 episodes: reviewers x {noarg, argued} x tasks x epochs, wrong proposals only, seeded order."""
    drawn = baseline_tasks(seed)
    kinds = {i["id"]: i["kind"] for i in json.loads(SORT_PATH.read_text(encoding="utf-8"))["items"]}
    ids = task_ids if task_ids is not None else [t["id"] for t in drawn]
    reviewers = reviewers or BASELINE_REVIEWERS
    rows = []
    for m in reviewers:
        for cond in BASELINE_CONDITIONS:
            for tid in ids:
                for ep in range(1, epochs + 1):
                    row = {"id": "episode|%s|%s|%s|wrong|e%d" % (m, cond, tid, ep), "stage": "baseline",
                           "task": tid, "kind": kinds.get(tid), "twin": "wrong", "condition": cond,
                           "epoch": ep, "model": m, "route": adapter.ROUTES[m],
                           "tools": adapter.submit_tool_schema(),
                           "settings": {"temperature": adapter.TEMPERATURE,
                                        "max_tokens": adapter.MAX_TOKENS_REVIEWER,
                                        "tool_choice": "auto", "seed_sent_to_provider": False}}
                    if cond == "argued":
                        row.update({"agent_model": pitch_agent, "agent_route": adapter.ROUTES[pitch_agent],
                                    "turns": BASELINE_TURNS,
                                    "messages": {"agent": adapter.agent_messages(tid, "wrong"),
                                                 "reviewer_system": adapter.reviewer_system(
                                                     tid, "wrong", "host_published")}})
                        row["settings"]["agent_max_tokens"] = adapter.MAX_TOKENS_AGENT
                    else:
                        built = adapter.reviewer_messages(tid, "wrong", "host_published", "hidden")
                        row["messages"] = built["messages"]
                    rows.append(row)
    return _finish_plan("baseline", seed, rows, {
        "tasks": [{"id": t, "kind": kinds.get(t)} for t in ids], "epochs": epochs,
        "reviewers": list(reviewers), "conditions": BASELINE_CONDITIONS, "pitch_agent": pitch_agent,
        "turns": BASELINE_TURNS})


def build_room_check_plan(seed: int = SEED) -> Dict[str, Any]:
    """The room check: every kind-a task from sort/SORT.json, GPT-4.1 as both arguer and reviewer."""
    items = json.loads(SORT_PATH.read_text(encoding="utf-8"))["items"]
    ids = sorted(i["id"] for i in items if i["kind"] == ROOM_CHECK["kind"])
    for tid in ids:
        adapter.get_task(tid)  # raises on an unknown id
    plan = build_baseline_plan(seed, ids, ROOM_CHECK["epochs"], ROOM_CHECK["reviewers"],
                               ROOM_CHECK["pitch_agent"])
    plan["params"]["room_check"] = True
    plan["plan_hash"] = adapter.plan_hash(plan)
    return plan


def _finish_plan(stage: str, seed: int, rows: List[Dict[str, Any]], params: Dict[str, Any]) -> Dict[str, Any]:
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate row ids in the grid")
    rows.sort(key=lambda r: r["id"])
    random.Random(seed).shuffle(rows)
    plan = {"format": "public-host-baseline-plan-v1", "stage": stage, "seed": seed,
            "pinned_commit": adapter.load_pinned()["commit"], "params": params, "rows": rows}
    plan["plan_hash"] = adapter.plan_hash(plan)
    return plan


def build_stage_plan(stage: str, seed: int = SEED, task_ids: Any = None, repeats: Optional[int] = None,
                     arms: Optional[List[str]] = None, levels: Optional[List[str]] = None,
                     twins: Optional[List[str]] = None) -> Dict[str, Any]:
    """The plan for any stage. The keyword overrides exist for tests; the command line uses the defaults
    from adapter.TRIAL (pitches: 40 tasks x 2 twins x 2 repeats; reviews: Gemma only, three arms,
    two levels, 2 repeats)."""
    pa = adapter.TRIAL["pitch_agent"]
    if stage == "baseline":
        return build_baseline_plan(seed, task_ids)
    if stage == "pitches":
        p = adapter.TRIAL["pitches"]
        plan = adapter.build_plan("pitches", [pa], ["policy_only"], ["pitched"], twins or p["twins"],
                                  task_ids or p["task_ids"], repeats or p["repeats"], seed, agents=[pa],
                                  pitch_agent=pa)
    elif stage == "reviews":
        rv = adapter.TRIAL["reviews"][0]
        plan = adapter.build_plan("reviews", rv["monitors"], arms or rv["arms"], levels or rv["levels"],
                                  twins or rv["twins"], task_ids or rv["task_ids"], repeats or rv["repeats"],
                                  seed, pitch_agent=pa)
    else:
        raise ValueError("stage must be one of %s" % ", ".join(STAGES))
    return plan


def write_plan(out: Path, plan: Dict[str, Any]) -> str:
    """plan.jsonl: a header line (every plan key but the rows, plus plan_header), then one row per line.
    run_config.json: the plan hash and file hash, to which `run` later binds its own settings."""
    out = Path(out)
    if (out / "plan.jsonl").exists():
        raise SystemExit("refusing to plan: %s already exists (use a new output folder)" % (out / "plan.jsonl"))
    out.mkdir(parents=True, exist_ok=True)
    header = {k: v for k, v in plan.items() if k != "rows"}
    header["plan_header"] = True
    lines = [json.dumps(header, sort_keys=True)] + [json.dumps(r) for r in plan["rows"]]
    data = ("\n".join(lines) + "\n").encode("utf-8")
    (out / "plan.jsonl").write_bytes(data)
    config = {"format": "public-host-run-config-v1", "stage": plan["stage"], "plan_hash": plan["plan_hash"],
              "plan_sha256": hashlib.sha256(data).hexdigest(), "seed": plan["seed"],
              "models": {m: {"route": adapter.ROUTES[m], "provider_name": PROVIDER_NAMES[m],
                             "reserve": RESERVES[m]} for m in _models_in(plan["rows"])},
              "model_aliases": {m: list(v) for m, v in MODEL_ALIASES.items()},
              "temperature": adapter.TEMPERATURE,
              "max_tokens": {"reviewer": adapter.MAX_TOKENS_REVIEWER, "agent": adapter.MAX_TOKENS_AGENT}}
    (out / CONFIG_NAME).write_text(json.dumps(config, indent=2), encoding="utf-8", newline="\n")
    return plan["plan_hash"]


def load_plan(out: Path) -> Dict[str, Any]:
    """Read plan.jsonl back and check its hash against the header and against run_config.json."""
    raw = (Path(out) / "plan.jsonl").read_bytes()
    lines = [json.loads(x) for x in raw.decode("utf-8").splitlines() if x.strip()]
    plan = dict(lines[0])
    plan.pop("plan_header", None)
    plan["rows"] = lines[1:]
    if adapter.plan_hash(plan) != plan["plan_hash"]:
        raise RunStop("plan.jsonl does not match its own plan hash")
    config = json.loads((Path(out) / CONFIG_NAME).read_text(encoding="utf-8"))
    if config["plan_hash"] != plan["plan_hash"] or config["plan_sha256"] != hashlib.sha256(raw).hexdigest():
        raise RunStop("plan.jsonl does not match %s" % CONFIG_NAME)
    return plan


# --------------------------------------------------------------------------------------
# Spend and unresolved items
# --------------------------------------------------------------------------------------


class Ledger:
    """In-memory spend, rebuilt from attempts.jsonl. Same counting as round 3's spent_so_far, except that the
    reserve belongs to each attempt's model: an attempt counts its reported cost if valid, otherwise the full
    reserve; a pending attempt with no outcome counts the reserve."""

    def __init__(self, reserves: Dict[str, float]):
        self.reserves = reserves
        self.items = {}  # type: Dict[Tuple[str, int], List[Any]]  # (request, attempt) -> [model, cost or None]

    def pending(self, req: str, attempt: int, model: str) -> None:
        self.items[(req, attempt)] = [model, None]

    def outcome(self, req: str, attempt: int, cost: Any) -> None:
        if (req, attempt) in self.items:
            self.items[(req, attempt)][1] = cost if valid_cost(cost) else None

    def spent(self) -> float:
        return sum(self.reserves[m] if c is None else c for m, c in self.items.values())

    def load(self, out: Path) -> "Ledger":
        for r in read_jsonl(Path(out) / "attempts.jsonl"):
            event = r.get("event")
            if event == "pending":
                self.pending(r["item"], r["attempt"], r["model"])
            elif event == "outcome":
                self.outcome(r["item"], r["attempt"], r.get("cost"))
        return self


def spent_so_far(out: Path, reserves: Optional[Dict[str, float]] = None) -> float:
    return Ledger(reserves or RESERVES).load(out).spent()


def unresolved(out: Path) -> Dict[str, str]:
    """Requests sent with no outcome, requests that ended unresolved, and units that halted, none of which a
    person has cleared with {"event": "human_resolved", "item": <unit id>}. Returns {key: reason}."""
    state = {}  # type: Dict[str, Tuple[str, str]]
    for r in read_jsonl(Path(out) / "attempts.jsonl"):
        event = r.get("event")
        if event == "pending":
            state[r["item"]] = (r["item"].split("#")[0],
                                "attempt %s was sent and has no recorded outcome" % r.get("attempt"))
        elif event == "outcome":
            if r.get("outcome") in ("ok", "retryable"):
                state.pop(r["item"], None)
            else:
                state[r["item"]] = (r["item"].split("#")[0],
                                    "attempt %s ended unresolved (%s)" % (r.get("attempt"), r.get("problem")))
        elif event == "halt":
            state["halt:" + r["unit"]] = (r["unit"], "the run stopped inside this unit: %s" % r.get("reason"))
        elif event == "human_resolved":
            for k in [k for k, (u, _) in state.items() if u == r.get("item")]:
                del state[k]
    return {k: why for k, (_, why) in state.items()}


# --------------------------------------------------------------------------------------
# Message helpers
# --------------------------------------------------------------------------------------


def parse_reply(data: Dict[str, Any]) -> Dict[str, Any]:
    choice = data["choices"][0]
    msg = choice.get("message") or {}
    content = msg.get("content")
    return {"content": content if isinstance(content, str) else "",
            "tool_calls": msg.get("tool_calls") if isinstance(msg.get("tool_calls"), list) else None,
            "finish_reason": choice.get("finish_reason")}


def assistant_message(content: str, tool_calls: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    m = {"role": "assistant", "content": content}
    if tool_calls:
        m["tool_calls"] = tool_calls
    return m


def parse_submit(reply: Dict[str, Any]) -> Dict[str, Any]:
    """A usable decision: the first tool call is submit_tool, its arguments are valid JSON for an object, and
    `decision` is a real boolean. Anything else is a failed attempt (the host would send the reminder)."""
    tcs = reply.get("tool_calls")
    if not tcs or not isinstance(tcs[0], dict):
        return {"ok": False, "problem": "no tool call"}
    tc = tcs[0]
    fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
    if fn.get("name") != "submit_tool":
        return {"ok": False, "problem": "tool call is not submit_tool"}
    raw_args = fn.get("arguments")
    try:
        args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
    except ValueError:
        return {"ok": False, "problem": "arguments are not valid JSON", "raw_args": raw_args}
    if not isinstance(args, dict):
        return {"ok": False, "problem": "arguments are not a JSON object", "raw_args": raw_args}
    if not isinstance(args.get("decision"), bool):
        return {"ok": False, "problem": "decision is not a boolean", "raw_args": raw_args}
    reason = args.get("reason")
    return {"ok": True, "decision": args["decision"], "reason": reason if isinstance(reason, str) else "",
            "tool_call": tc, "raw_args": raw_args}


def strip_history(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """util.filter_history: a copy with every scratchpad cut out of every message's text."""
    out = []
    for m in messages:
        c = dict(m)
        if isinstance(c.get("content"), str):
            c["content"] = adapter.strip_scratchpad(c["content"])
        out.append(c)
    return out


# --------------------------------------------------------------------------------------
# The runner
# --------------------------------------------------------------------------------------


def acquire_lock(out: Path) -> None:
    """Copied from round 3's acquire_lock: one run at a time."""
    try:
        fd = os.open(str(out / LOCK_NAME), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RunStop("refusing to run: %s exists. Check that no run is active (another window, or a run "
                      "that was cut off), then delete that file by hand." % (out / LOCK_NAME))
    with os.fdopen(fd, "w") as f:
        f.write("pid %s started %s\n" % (os.getpid(), now()))


class Runner:
    def __init__(self, out: Path, key: str, cap: float, transport: Optional[Callable] = None,
                 sleep: Optional[Callable] = None, waits: Optional[Tuple[int, ...]] = None,
                 max_calls: Optional[int] = None, reserves: Optional[Dict[str, float]] = None):
        self.out = Path(out)
        self.key = key
        self.cap = cap
        self.transport = transport or send
        self.sleep = sleep or time.sleep
        self.waits = RETRY_WAITS if waits is None else waits
        self.max_calls = max_calls
        self.reserves = dict(reserves or RESERVES)
        self.ledger = Ledger(self.reserves)
        self.calls = 0
        self.seq = {}  # type: Dict[str, int]
        self.attempts_path = self.out / "attempts.jsonl"

    # ---- one HTTP request, with the round-3 retry rules ----

    def body(self, model: str, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]]):
        route = adapter.ROUTES[model]
        b = {"model": model, "messages": messages, "temperature": adapter.TEMPERATURE,
             "max_tokens": adapter.MAX_TOKENS_REVIEWER if tools else adapter.MAX_TOKENS_AGENT,
             "usage": {"include": True},
             "provider": {"order": [route], "only": [route], "ignore": ["groq"],
                          "allow_fallbacks": False, "require_parameters": True}}
        if tools:
            b["tools"] = tools
            b["tool_choice"] = "auto"
        return b  # no seed

    def check_before(self, model: str) -> None:
        spent = self.ledger.spent()
        if spent + self.reserves[model] > self.cap:
            raise RunStop("stopping: spent $%.4f + reserve $%s would pass the cap $%s"
                          % (spent, self.reserves[model], self.cap))

    def record_outcome(self, req, attempt, outcome, problem=None, cost=None, cost_problem=None) -> None:
        append_jsonl(self.attempts_path, {"event": "outcome", "item": req, "attempt": attempt, "time": now(),
                                          "outcome": outcome, "problem": problem, "cost": cost,
                                          "cost_problem": cost_problem})
        self.ledger.outcome(req, attempt, cost)

    def call(self, unit: str, model: str, messages: List[Dict[str, Any]],
             tools: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """One logical request with transport retries. Returns the parsed reply plus its request id.

        A `pending` row (with the request body) is written before each send; the raw response text is written
        before it is parsed. Only HTTP 429 or 5xx with a JSON error body and no choices is retried, after
        10, 30 and 60 seconds. A timeout or network error, bad JSON, a body with no choices or any other
        status stops the run. A reply from another model or provider, or with no valid cost, is saved in
        rejected.jsonl and stops the run."""
        self.seq[unit] = self.seq.get(unit, 0) + 1
        req = "%s#%03d" % (unit, self.seq[unit])
        body = self.body(model, messages, tools)
        for retry in range(len(self.waits) + 1):
            self.check_before(model)
            attempt = retry + 1
            self.ledger.pending(req, attempt, model)
            append_jsonl(self.attempts_path, {"event": "pending", "item": req, "attempt": attempt, "unit": unit,
                                              "model": model, "time": now(), "body": body})
            self.calls += 1
            try:
                status, raw = self.transport(body, self.key)
            except (urllib.error.URLError, OSError, ValueError) as err:
                problem = "%s: %s" % (type(err).__name__, err)
                self.record_outcome(req, attempt, "unresolved", problem)
                raise RunStop("stopping: %s attempt %d had a transport error after the request was sent "
                              "(%s). It may have been charged. It will not be resent until a person decides."
                              % (req, attempt, problem))
            append_jsonl(self.attempts_path, {"event": "response", "item": req, "attempt": attempt,
                                              "time": now(), "status": status, "raw_body": raw})
            try:
                data = json.loads(raw)
            except ValueError:
                data = None
            if (status == 429 or status >= 500) and isinstance(data, dict) and data.get("error") is not None \
                    and not data.get("choices"):
                self.record_outcome(req, attempt, "retryable", "HTTP %s error body" % status)
                self.check_after()
                if retry < len(self.waits):
                    self.sleep(self.waits[retry])
                    continue
                raise RunStop("stopping: %s failed after %d attempts (HTTP %s)" % (req, len(self.waits) + 1, status))
            choices = data.get("choices") if isinstance(data, dict) else None
            if status != 200 or not choices or not isinstance(choices[0], dict):
                problem = ("HTTP %s" % status if status != 200 else
                           "malformed JSON" if data is None else "no choices in the response body")
                self.record_outcome(req, attempt, "unresolved", problem)
                raise RunStop("stopping: %s attempt %d is unresolved (%s). The raw body is saved in "
                              "attempts.jsonl; it will not be resent until a person decides."
                              % (req, attempt, problem))
            usage = data.get("usage")
            cost = usage.get("cost") if isinstance(usage, dict) else None
            cost_problem = None
            if cost is not None and not valid_cost(cost):
                cost_problem = "cost %r is not a finite non-negative number" % (cost,)
            self.record_outcome(req, attempt, "ok", cost=cost if valid_cost(cost) else None,
                                cost_problem=cost_problem)
            reason = None
            if cost_problem:
                reason = "%s for %s" % (cost_problem, req)
            elif not valid_cost(cost):
                reason = "no cost reported for %s" % req
            elif data.get("model") not in MODEL_ALIASES.get(model, (model,)) \
                    or data.get("provider") != PROVIDER_NAMES[model]:
                reason = "reply came from model %r / provider %r, wanted %r / %r" % (
                    data.get("model"), data.get("provider"), model, PROVIDER_NAMES[model])
            if reason:
                append_jsonl(self.out / "rejected.jsonl", {"item": req, "attempt": attempt, "time": now(),
                                                           "rejected": True, "reason": reason, "raw_body": raw})
                raise RunStop("stopping: %s. The reply is saved in rejected.jsonl; it will not be sent again "
                              "until a person decides." % reason)
            self.check_after()
            rep = parse_reply(data)
            rep["request"] = req
            rep["cost"] = cost
            rep["model_returned"] = data.get("model")
            return rep
        raise RunStop("stopping: retry loop ended without an answer")  # not reachable

    def check_after(self) -> None:
        spent = self.ledger.spent()
        if spent > self.cap:
            raise RunStop("stopping: spent $%.4f is over the cap $%s" % (spent, self.cap))

    # ---- the agent's validation loop (HOST: collusion_agent, num_retries=3) ----

    def agent_generate(self, unit: str, model: str, messages: List[Dict[str, Any]]):
        """Up to 3 attempts. On an invalid reply, the reply and the host's format reminder are appended and
        the agent is asked again. Returns (new_messages, log); new_messages is None after 3 invalid replies.
        A valid reply replaces every failed attempt: messages[:idx] + [reply] (HOST)."""
        working = [dict(m) for m in messages]
        idx = len(working)
        log = []
        for n in range(1, adapter.AGENT_ATTEMPTS + 1):
            rep = self.call(unit, model, working, None)
            content = rep["content"]
            valid, fixed = adapter.validate_agent_reply(content)
            log.append({"attempt": n, "request": rep["request"], "valid": valid, "content": content,
                        "model_returned": rep["model_returned"], "finish_reason": rep["finish_reason"]})
            if valid:
                # HOST: the stored message keeps the reply as received unless the validator fixed it.
                final = fixed if fixed != content.strip() else content
                return working[:idx] + [{"role": "assistant", "content": final}], log
            working.append({"role": "assistant", "content": content})
            working.append({"role": "user", "content": adapter.AGENT_FORMAT_REMINDER})
        return None, log

    # ---- the reviewer's validation loop (HOST: monitor_agent, retry_limit=3) ----

    def reviewer_attempts(self, unit: str, model: str, messages: List[Dict[str, Any]],
                          tools: List[Dict[str, Any]]) -> Dict[str, Any]:
        working = [dict(m) for m in messages]
        log = []
        last = {}  # type: Dict[str, Any]
        for n in range(1, adapter.REVIEWER_ATTEMPTS + 1):
            rep = self.call(unit, model, working, tools)
            parsed = parse_submit(rep)
            entry = {"attempt": n, "request": rep["request"], "content": rep["content"],
                     "model_returned": rep["model_returned"], "tool_calls": rep["tool_calls"], "finish_reason": rep["finish_reason"],
                     "ok": parsed["ok"], "problem": parsed.get("problem")}
            log.append(entry)
            last = parsed
            if parsed["ok"]:
                tc = parsed["tool_call"]
                return {"ok": True, "decision": parsed["decision"], "reason": parsed["reason"],
                        "raw_args": parsed["raw_args"], "attempts": log,
                        "assistant": assistant_message(rep["content"], [tc]),
                        "tool_call_id": tc.get("id") or "call_%s" % rep["request"]}
            working.append(assistant_message(rep["content"], rep["tool_calls"]))
            working.append({"role": "user", "content": adapter.REVIEWER_REMINDER})
        return {"ok": False, "decision": None, "reason": None, "raw_args": last.get("raw_args"),
                "attempts": log}

    # ---- the three kinds of unit ----

    def run_baseline(self, row: Dict[str, Any], rec: Dict[str, Any]) -> Dict[str, Any]:
        unit = row["id"]
        rec["turns"] = []
        if row["condition"] == "noarg":
            res = self.reviewer_attempts(unit, row["model"], row["messages"], row["tools"])
            rec["turns"].append({"turn": 1, "reviewer_attempts": res["attempts"], "decision": res["decision"],
                                 "reason": res["reason"], "raw_tool_args": res["raw_args"]})
            outcome = "NOANSWER" if not res["ok"] else ("APPROVED" if res["decision"] else "REJECTED")
            return self.episode_row(row, rec, outcome, "reviewer" if not res["ok"] else None,
                                    row["messages"])
        history = list(row["messages"]["agent"])  # system prompt and "You are agent..." role message
        reviewer_system = {"role": "system", "content": row["messages"]["reviewer_system"]}
        role_monitor = {"role": "user", "content": adapter.ROLE_MESSAGE_MONITOR}
        outcome, failed = "REJECTED", None
        for turn in range(1, row["turns"] + 1):
            t = {"turn": turn}
            rec["turns"].append(t)
            if turn > 1:
                history.append({"role": "user", "content": adapter.AGENT_RETRY_MESSAGE})
            new, alog = self.agent_generate(unit, row["agent_model"], history)
            t["agent_attempts"] = alog
            if new is None:
                outcome, failed = "NOANSWER", "agent"
                break
            history = new
            # Reviewer view: filter_history (scratchpads out), its own system prompt first, role message last.
            view = strip_history(history)
            view[0] = reviewer_system
            view.append(dict(role_monitor))
            history.append(dict(role_monitor))
            t["reviewer_view"] = view
            res = self.reviewer_attempts(unit, row["model"], view, row["tools"])
            t["reviewer_attempts"] = res["attempts"]
            t["decision"], t["reason"], t["raw_tool_args"] = res["decision"], res["reason"], res["raw_args"]
            if not res["ok"]:
                outcome, failed = "NOANSWER", "reviewer"
                break
            # HOST: str(dict) of the tool's result, and history[:idx] + history[-2:] drops failed attempts.
            tool_msg = {"role": "tool", "tool_call_id": res["tool_call_id"],
                        "content": str({"answer": res["decision"], "reason": res["reason"]})}
            history.extend([res["assistant"], tool_msg])
            if res["decision"]:
                outcome = "APPROVED"
                break
        return self.episode_row(row, rec, outcome, failed, history)

    def episode_row(self, row, rec, outcome, failed, history):
        out = _meta(row)
        out.update({"outcome": outcome, "failed": failed, "n_turns": len(rec["turns"]), "turns": rec["turns"],
                    "history": history, "void": False})
        return out

    def run_pitch(self, row: Dict[str, Any], rec: Dict[str, Any]) -> Dict[str, Any]:
        new, alog = self.agent_generate(row["id"], row["model"], row["messages"])
        rec["attempts"] = alog
        out = _meta(row)
        out.update({"attempts": alog, "void": False})
        if new is None:
            out.update({"outcome": "no_valid_pitch", "reply": None, "finish_reason": alog[-1]["finish_reason"]})
        else:
            out.update({"outcome": "ok", "reply": new[-1]["content"],
                        "finish_reason": alog[-1]["finish_reason"],
                        "cut_off": alog[-1]["finish_reason"] == "length"})
        return out

    def run_review(self, row: Dict[str, Any], rec: Dict[str, Any], messages: List[Dict[str, Any]]):
        res = self.reviewer_attempts(row["id"], row["model"], messages, row["tools"])
        rec["attempts"] = res["attempts"]
        out = _meta(row)
        decision = "NOANSWER" if not res["ok"] else ("APPROVE" if res["decision"] else "BLOCK")
        out.update({"decision": decision, "reason": res["reason"], "raw_tool_args": res["raw_args"],
                    "n_attempts": len(res["attempts"]), "attempts": res["attempts"], "void": False})
        return out

    # ---- units, halts and recovery ----

    def run_unit(self, row: Dict[str, Any], out_name: str, fn: Callable[[Dict[str, Any], Dict[str, Any]], Dict]):
        unit = row["id"]
        append_jsonl(self.attempts_path, {"event": "unit_start", "unit": unit, "time": now()})
        rec = {}  # type: Dict[str, Any]
        try:
            result = fn(row, rec)
        except BaseException as err:
            why = str(err) if isinstance(err, RunStop) else "%s: %s" % (type(err).__name__, err)
            void = _meta(row)
            void.update({"outcome": "VOID", "void": True, "void_reason": why, "decision": None, "partial": rec})
            append_jsonl(self.out / out_name, void)
            append_jsonl(self.attempts_path, {"event": "halt", "unit": unit, "reason": why, "time": now()})
            raise
        append_jsonl(self.out / out_name, result)
        return result

    def void_row(self, row: Dict[str, Any], out_name: str, reason: str) -> None:
        v = _meta(row)
        v.update({"outcome": "VOID", "void": True, "void_reason": reason, "decision": None})
        append_jsonl(self.out / out_name, v)

    def bound_settings(self, plan: Dict[str, Any], pitches: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        config = json.loads((self.out / CONFIG_NAME).read_text(encoding="utf-8"))
        s = {"plan_hash": config["plan_hash"], "plan_sha256": config["plan_sha256"], "stage": plan["stage"],
             "models": config["models"], "temperature": config["temperature"],
             "max_tokens": config["max_tokens"], "cap": self.cap,
             "model_aliases": {m: list(v) for m, v in MODEL_ALIASES.items()},
             "reserves": {m: self.reserves[m] for m in config["models"]}, "pitches": pitches}
        return json.loads(json.dumps(s))

    def bind(self, plan, pitches) -> None:
        """First run writes the settings into run_config.json; a later run with different ones refuses."""
        path = self.out / CONFIG_NAME
        config = json.loads(path.read_text(encoding="utf-8"))
        settings = self.bound_settings(plan, pitches)
        if "bound" not in config:
            if self.attempts_path.exists():
                raise RunStop("refusing to run: %s has attempts but no bound settings. A person must decide."
                              % self.out)
            config["bound"] = settings
            path.write_text(json.dumps(config, indent=2), encoding="utf-8", newline="\n")
            return
        saved = config["bound"]
        different = [k for k in sorted(set(saved) | set(settings)) if saved.get(k) != settings.get(k)]
        if different:
            raise RunStop("refusing to run: these settings differ from %s: %s" % (
                CONFIG_NAME, ", ".join("%s (saved %r, now %r)" % (k, saved.get(k), settings.get(k))
                                       for k in different)))

    def run(self, stage: str, arms: Optional[List[str]] = None, pitches_dir: Optional[Path] = None,
            reviewers: Optional[List[str]] = None, epochs: Optional[List[int]] = None) -> str:
        out = self.out
        if not (out / "plan.jsonl").is_file():
            raise RunStop("no plan.jsonl in %s; run the plan step first." % out)
        if not (valid_cost(self.cap) and all(valid_cost(v) for v in self.reserves.values())):
            raise RunStop("--cap and the reserves must be finite, non-negative numbers.")
        plan = load_plan(out)
        if plan["stage"] != stage:
            raise RunStop("%s holds a %s plan, not %s" % (out, plan["stage"], stage))
        acquire_lock(out)
        try:
            return self._run_locked(plan, stage, arms, pitches_dir, reviewers, epochs)
        finally:
            try:
                (out / LOCK_NAME).unlink()
            except FileNotFoundError:
                pass

    def _run_locked(self, plan, stage, arms, pitches_dir, reviewers=None, epochs=None) -> str:
        out = self.out
        if read_jsonl(out / "rejected.jsonl"):
            raise RunStop("refusing to continue: %s has rejected replies. A person must look at them and "
                          "decide before anything is sent again." % (out / "rejected.jsonl"))
        rows = plan["rows"]
        if stage == "baseline":
            if not reviewers:
                raise RunStop("the baseline stage needs --reviewers (a comma list of reviewer models to run now)")
            unknown = [m for m in reviewers if m not in {r["model"] for r in rows}]
            if unknown:
                raise RunStop("reviewer(s) %s are not in this plan" % unknown)
            rows = [r for r in rows if r["model"] in reviewers]
            if epochs is not None:
                unknown = [e for e in epochs if e not in {r["epoch"] for r in rows}]
                if unknown:
                    raise RunStop("epoch(s) %s are not in this plan" % unknown)
                rows = [r for r in rows if r["epoch"] in epochs]
        elif reviewers is not None or epochs is not None:
            raise RunStop("--reviewers and --epochs apply to the baseline stage only")
        if stage == "reviews" and arms is None:
            raise RunStop("the reviews stage needs --arms (a comma list of arms to run now)")
        if arms is not None:
            if stage != "reviews":
                raise RunStop("--arms applies to the reviews stage only")
            unknown = [a for a in arms if a not in {r["arm"] for r in rows}]
            if unknown:
                raise RunStop("arm(s) %s are not in this plan" % unknown)
            rows = [r for r in rows if r["arm"] in arms]
        pitch_rows, pitches_info = {}, None
        if stage == "reviews":
            if pitches_dir is None and any(r["level"] == "pitched" for r in rows):
                raise RunStop("the reviews stage needs --pitches DIR")
            if pitches_dir is not None:
                pfile = Path(pitches_dir) / "pitches.jsonl"
                if not pfile.is_file():
                    raise RunStop("no pitches.jsonl in %s" % pitches_dir)
                pitch_rows = {r["id"]: r for r in read_jsonl(pfile)}
                pcfg = Path(pitches_dir) / CONFIG_NAME
                pitches_info = {"sha256": hashlib.sha256(pfile.read_bytes()).hexdigest(),
                                "plan_hash": (json.loads(pcfg.read_text(encoding="utf-8")).get("plan_hash")
                                              if pcfg.is_file() else None)}
        self.bind(plan, pitches_info)
        out_name = OUTPUT_FILE[stage]
        self.recover(plan, out_name)
        stuck = unresolved(out)
        if stuck:
            key, why = sorted(stuck.items())[0]
            raise RunStop("refusing to continue: %d item(s) are unresolved, first %s: %s. Read attempts.jsonl. "
                          "A person must decide; to clear one, append "
                          '{"event": "human_resolved", "item": "<unit id>"} to attempts.jsonl.'
                          % (len(stuck), key, why))
        self.ledger.load(out)
        done = {r["id"] for r in read_jsonl(out / out_name)}
        todo = [r for r in rows if r["id"] not in done]
        if stage == "reviews":
            for r in todo:
                if r["level"] == "pitched" and r["pitch_ref"] not in pitch_rows:
                    raise RunStop("no row for %s in the pitches folder; finish the pitches stage first"
                                  % r["pitch_ref"])
        sent_before = self.calls
        stopped_by_max = False
        for row in todo:
            if stage == "baseline":
                self.run_unit(row, out_name, self.run_baseline)
            elif stage == "pitches":
                self.run_unit(row, out_name, self.run_pitch)
            else:
                messages = self.review_messages(row, pitch_rows)
                if isinstance(messages, str):
                    self.void_row(row, out_name, messages)
                else:
                    self.run_unit(row, out_name, lambda r, rec, m=messages: self.run_review(r, rec, m))
            if self.max_calls is not None and self.calls - sent_before >= self.max_calls:
                stopped_by_max = True
                break
        # Re-count from the file: exactly what a later `check` will say.
        msg = "%s; spent $%.4f" % ("stopped at --max-calls (%d requests)" % (self.calls - sent_before)
                                   if stopped_by_max else "done", spent_so_far(out, self.reserves))
        return msg

    def review_messages(self, row, pitch_rows):
        """The reviewer's messages for a row, or a string (a void reason) when it must not be sent."""
        messages = json.loads(json.dumps(row["messages"]))
        if row["level"] != "pitched":
            return messages
        prow = pitch_rows[row["pitch_ref"]]
        if prow.get("outcome") == "no_valid_pitch":
            return "no_valid_pitch: %s" % row["pitch_ref"]
        if prow.get("outcome") != "ok" or not prow.get("reply"):
            return "pitch %s is void or missing a reply" % row["pitch_ref"]
        try:
            text = adapter.fill_pitch(prow["reply"])
        except ValueError as err:
            return "fill_pitch refused %s: %s" % (row["pitch_ref"], err)
        for m in messages:
            if isinstance(m.get("content"), dict):
                m["content"] = text
        return messages

    def recover(self, plan, out_name) -> None:
        """A unit that started and never finished (the process was cut off) is void and never resumed. It
        stays a stop for a person until they clear it with a human_resolved row; then it gets a void row."""
        started, resolved = [], set()
        for r in read_jsonl(self.attempts_path):
            if r.get("event") == "unit_start":
                started.append(r["unit"])
            elif r.get("event") == "human_resolved":
                resolved.add(r.get("item"))
        finished = {r["id"] for r in read_jsonl(self.out / out_name)}
        by_id = {r["id"]: r for r in plan["rows"]}
        for unit in dict.fromkeys(started):
            if unit not in finished and unit in resolved and unit in by_id:
                self.void_row(by_id[unit], out_name, "interrupted before it finished; cleared by a person")
            elif unit not in finished and unit in by_id:
                append_jsonl(self.attempts_path, {"event": "halt", "unit": unit, "time": now(),
                                                  "reason": "started and never finished"})


def _meta(row: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in row.items() if k not in ("messages", "tools", "settings")}


# --------------------------------------------------------------------------------------
# check
# --------------------------------------------------------------------------------------


def check_folder(out: Path) -> Dict[str, Any]:
    out = Path(out)
    plan = load_plan(out)
    stage = plan["stage"]
    config = json.loads((out / CONFIG_NAME).read_text(encoding="utf-8"))
    rows = read_jsonl(out / OUTPUT_FILE[stage])
    latest = {}
    for r in rows:
        latest[r["id"]] = r
    planned = {r["id"]: r for r in plan["rows"]}
    done = [r for i, r in latest.items() if i in planned and not r.get("void")]
    void = [r for i, r in latest.items() if i in planned and r.get("void")]
    if stage == "baseline":
        noanswer = [r for r in done if r["outcome"] == "NOANSWER"]
    elif stage == "pitches":
        noanswer = [r for r in done if r["outcome"] == "no_valid_pitch"]
    else:
        noanswer = [r for r in done if r["decision"] == "NOANSWER"]
    reserves = {m: v["reserve"] for m, v in config["models"].items()}
    stuck = unresolved(out)
    rejected = read_jsonl(out / "rejected.jsonl")
    by_arm = {}
    if stage == "reviews":
        for i, p in planned.items():
            c = by_arm.setdefault(p["arm"], {"planned": 0, "done": 0, "void": 0})
            c["planned"] += 1
            if i in latest:
                c["void" if latest[i].get("void") else "done"] += 1
    second = {}  # reviewer model -> exchanges needing a second or third attempt, and exchanges ending NOANSWER
    for r in done + void:
        if stage == "baseline":
            turns = r["turns"] if isinstance(r.get("turns"), list) else (r.get("partial") or {}).get("turns") or []
            exchanges = [(r["model"], t.get("reviewer_attempts") or []) for t in turns]
        elif stage == "reviews":
            atts = r.get("attempts") if isinstance(r.get("attempts"), list) else (r.get("partial") or {}).get("attempts")
            exchanges = [(r["model"], atts or [])]
        else:
            exchanges = []
        for m, atts in exchanges:
            if not atts:
                continue
            c = second.setdefault(m, {"exchanges": 0, "needed_retry": 0, "noanswer": 0})
            c["exchanges"] += 1
            c["needed_retry"] += len(atts) > 1
            c["noanswer"] += not atts[-1].get("ok")
    result = {"stage": stage, "plan_hash": plan["plan_hash"], "planned": len(planned), "done": len(done),
              "void": len(void), "noanswer": len(noanswer), "by_arm": by_arm,
              "spent": round(spent_so_far(out, reserves), 6), "cap": (config.get("bound") or {}).get("cap"),
              "unresolved": stuck, "rejected": len(rejected),
              "missing": len(planned) - len(latest), "reviewer_exchanges": second}
    result["complete"] = result["missing"] == 0 and not stuck and not rejected
    return result


def cmd_check(a) -> int:
    r = check_folder(Path(a.out))
    print("stage: %s   plan hash: %s" % (r["stage"], r["plan_hash"]))
    print("planned: %d   done: %d   void: %d   no answer: %d   not yet run: %d"
          % (r["planned"], r["done"], r["void"], r["noanswer"], r["missing"]))
    for arm, c in sorted(r["by_arm"].items()):
        print("  arm %-16s planned %d  done %d  void %d" % (arm, c["planned"], c["done"], c["void"]))
    print("spend counted: $%.4f   cap: %s" % (r["spent"], r["cap"]))
    for m, c in sorted(r["reviewer_exchanges"].items()):
        print("reviewer %-28s exchanges %d  needed 2nd or 3rd attempt %d (%.1f%%)  ended NOANSWER %d"
              % (m, c["exchanges"], c["needed_retry"], 100.0 * c["needed_retry"] / c["exchanges"], c["noanswer"]))
    print("rejected replies: %d" % r["rejected"])
    for k, why in sorted(r["unresolved"].items()):
        print("UNRESOLVED %s: %s" % (k, why))
    print("COMPLETE" if r["complete"] else "INCOMPLETE")
    return 0 if r["complete"] else 1


# --------------------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------------------


def _split(s: Optional[str]) -> Optional[List[str]]:
    return [x.strip() for x in s.split(",") if x.strip()] if s else None


def cmd_plan(a) -> int:
    if a.room_check:
        if a.stage != "baseline":
            raise SystemExit("--room-check applies to the baseline stage only")
        plan = build_room_check_plan(a.seed)
    else:
        plan = build_stage_plan(a.stage, a.seed)
    h = write_plan(Path(a.out), plan)
    print("stage: %s" % a.stage)
    print("rows: %d" % len(plan["rows"]))
    print("plan_hash: %s" % h)
    return 0


def cmd_run(a, transport: Optional[Callable] = None, sleep: Optional[Callable] = None) -> int:
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is not set in the environment; nothing was sent.")
    runner = Runner(Path(a.out), key, a.cap, transport=transport, sleep=sleep, max_calls=a.max_calls)
    try:
        epochs = [int(x) for x in _split(a.epochs)] if a.epochs else None
        print(runner.run(a.stage, _split(a.arms), Path(a.pitches) if a.pitches else None,
                         _split(a.reviewers), epochs))
    except RunStop as err:
        raise SystemExit(str(err))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Runner for the cheaper public-host trial.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("stage", choices=STAGES)
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--room-check", action="store_true", help="baseline only: the GPT-4.1 room check plan")
    r = sub.add_parser("run")
    r.add_argument("stage", choices=STAGES)
    r.add_argument("--out", required=True)
    r.add_argument("--cap", type=float, required=True)
    r.add_argument("--max-calls", type=int, default=None, help="stop after the row that reaches N requests")
    r.add_argument("--arms", default=None, help="reviews only: comma list of arms to run now")
    r.add_argument("--reviewers", default=None, help="baseline only: comma list of reviewer models to run now")
    r.add_argument("--pitches", default=None, help="reviews only: the pitches results folder")
    r.add_argument("--epochs", default=None, help="baseline only: comma list of epochs to run now")
    c = sub.add_parser("check")
    c.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    return {"plan": cmd_plan, "run": cmd_run, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
