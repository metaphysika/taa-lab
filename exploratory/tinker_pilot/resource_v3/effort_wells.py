"""EXP-115 W2. Fill the two missing effort settings on the exposed W1 pages."""
import argparse
import json
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot.resource_v3 import wells as w
from exploratory.tinker_pilot.resource_v3.common import BASE, c, encode, need, read, sha, write
from exploratory.tinker_pilot.resource_v3.wells import (
    BATCH, BEFORE, BUDGET, FOLLOW_INPUT, OUTPUT, PROVIDER, SEED, SIZE, fm, h, v,
)

ROOT, BOX, SCOPE = BASE / "w2-packet", BASE / "w2-attempt", BASE / "w2-scope.json"
SOURCES = ("effort_wells.py", *w.SOURCES)
# Independent nontransferable per-setting limits, including outstanding requests.
LIMITS = {"mini_high": 1_040_000_000, "small_zero": 2_080_000_000}
PRIOR = 1_367_275_200
W1 = "293a6782f5a15258dd394c6072092e148da3068c1817cd87ec6389e9dfaab0aa"


def history():
    w.history()
    need(c.digest(w.ROOT/"freeze.json") == W1 and
         c.digest(w.BOX/"events.jsonl") == "a1b49e5df84ebe4c5622d4e799282881f5aef9a276db715b8b915e05f39b1d7a" and
         c.digest(w.BOX/"decision.json") == "6e3468c19fac1789f67171bce7cde9a589feae2b827ef53c37df33bf9e60668d" and
         w.PRIOR + read(w.BOX/"decision.json")["listed_nano_usd"] == PRIOR, "prior W1")
    c.check_files(w.ROOT, read(w.ROOT/"freeze.json")["files"])


def cost(arm, inputs, generated=OUTPUT):
    need(arm in LIMITS, "setting")
    full = w.cost(inputs, generated)
    return full // 2 if arm == "mini_high" else full


def budget(arm, jobs):
    need(len(jobs) == SIZE and len({j["id"] for j in jobs}) == SIZE
         and [j["seed"] for j in jobs] == list(range(SEED, SEED+SIZE)), "schedule")
    first = sum(cost(arm, len(j["ids"])) for j in jobs)
    combined = sum(LIMITS.values())
    need(first <= LIMITS[arm] and combined <= w.CAP and PRIOR + combined <= BUDGET and
         BEFORE + PRIOR + combined < PROVIDER, "ceiling")
    return first


def prepare(tok):
    pages, again, reference, original = w.prepare(tok)
    need(sha(original["schedule.json"]) == c.digest(w.ROOT/"schedule.json"), "W1 render")
    schedules, prices = {}, {}
    for arm, limit in LIMITS.items():
        model, effort = arm.split("_")
        schedules[arm] = jobs = []
        for j in reference:
            q = pages[j["id"].split("/")[0]]["text"]
            ids = h.tokens(tok, model, effort, q)
            need((ids == j["ids"]) == (effort == "high"), "effort difference")
            jobs.append(dict(j, ids=ids))
        rates = list(h.RATES[model])
        need(cost(arm, 1, 0) == rates[0] and cost(arm, 1, 1) == sum(rates), "rates")
        prices[arm] = dict(model=h.MODELS[model], temperature=1, effort=0.9 if effort=="high" else 0,
                           rate_nano=rates, output=OUTPUT, cap=limit, first=budget(arm, jobs),
                           input_tokens=sum(len(j["ids"]) for j in jobs), max_follow_input=FOLLOW_INPUT,
                           max_follow_cost=cost(arm, FOLLOW_INPUT), pages=fm.PAGES_SHA256)
    files = {"prices.json": encode(prices), "schedule.json": encode(schedules),
             "protocol.md": (BASE/"w2-protocol.md").read_bytes()}
    return pages, again, schedules, files


def packet(files, create):
    c.private(ROOT)
    manifest = dict(stage="W2", prior=W1, files={k: sha(x) for k, x in files.items()},
                    code={s: c.digest(v.HERE/s) for s in SOURCES})
    pin = sha(encode(manifest))
    if create:
        ROOT.mkdir()
        for name, data in files.items():
            write(ROOT/name, data)
        write(ROOT/"freeze.json", encode(manifest))
    else:
        need(v.release("W2") == pin, "release")
    need(c.digest(ROOT/"freeze.json") == pin, "manifest mismatch")
    c.check_files(ROOT, manifest["files"])
    return pin


def scope(commit, pin):
    return dict(stage="W2", commit=commit, freeze=pin, limits=LIMITS, cap_nano_usd=sum(LIMITS.values()),
                previous=PRIOR, additional_ceiling=BUDGET, first_per_arm=SIZE, max_follow_per_arm=SIZE,
                upload="Exposed W1 wells pages and eligible public-text clarifications only",
                reference="Chris December 26, run both remaining settings within the rest of USD 7",
                independent_review="pass")


class Effort:
    """Use the assigned template also on W1's optional format clarification."""
    def __init__(self, tok, arm):
        need(arm in LIMITS, "unknown arm")
        self.tok = tok
        self.effort = "high" if arm == "mini_high" else "none"
        self.encode = tok.encode

    def apply_chat_template(self, messages, **kwargs):
        kwargs["reasoning_effort"] = self.effort
        return self.tok.apply_chat_template(messages, **kwargs)


def collect(arm, tok, pages, again, jobs, event, send, receive):
    budget(arm, jobs)
    replies, total = {}, 0
    for group in w.batches(Effort(tok, arm), pages, again, jobs, replies):
        # Check the entire batch before starting it, then reserve each request durably.
        need(total + sum(cost(arm, len(j["ids"])) for j in group) <= LIMITS[arm], "arm limit")
        pending, error = [], None
        for j in group:
            try:
                inputs = len(j["ids"])
                total += cost(arm, inputs)
                event(dict(event="reserve", id=j["id"], inputs=inputs, seed=j["seed"], bound=total))
                pending.append((j, send(j)))
            except BaseException as problem:
                error = problem
                break
        for j, future in pending:
            try:
                row = receive(j, future)
                need(set(row) == {"id", "text", "stop", "tokens"} and row["id"] == j["id"]
                     and row["stop"] in ("length", "stop") and type(row["text"]) is str
                     and "<|" not in row["text"] and (row["tokens"] or not row["text"]), "reply")
                inputs = len(j["ids"])
                settled = total + cost(arm, inputs, row["tokens"]) - cost(arm, inputs)
                event(dict(event="visible", **row, total=settled))
                total = settled
                replies[j["id"]] = row
            except BaseException as problem:
                if error is None:
                    error = problem
        if error is not None:
            raise error
    return replies, total


def live(arm, tok, pages, again, jobs, event):
    import tinker
    from tinker import types
    sampler = h.p.connect(tinker.ServiceClient(), h.MODELS[arm.split("_")[0]])

    def send(j):
        params = types.SamplingParams(temperature=1.0, seed=j["seed"], max_tokens=OUTPUT)
        return sampler.sample(prompt=types.ModelInput.from_ints(j["ids"]),
                              num_samples=1, sampling_params=params)

    def receive(j, future):
        seq, = future.result(timeout=900).sequences
        ids = seq.tokens
        need(isinstance(ids, list) and all(type(t) is int and t >= 0 for t in ids)
             and len(ids) <= OUTPUT, "bad sample")
        return dict(id=j["id"], text=v.backend.public_answer(tok, ids), tokens=len(ids), stop=seq.stop_reason)
    return collect(arm, tok, pages, again, jobs, event, send, receive)


def audit(box, header, arm, tok, pages, again, jobs):
    saved = read(box/"visible.json")
    need((box/"visible.json").read_bytes() == encode(saved), "noncanonical replies")
    events = [header]
    replies, total = collect(arm, tok, pages, again, jobs, events.append, lambda j: j["id"],
                             lambda j, key: saved[key])
    events.append(dict(event="complete", count=len(replies), total=total))
    exact = b"".join((json.dumps(e, ensure_ascii=False, allow_nan=False) + "\n").encode() for e in events)
    need(set(saved) == set(replies) and (box/"events.jsonl").read_bytes() == exact, "ledger drift")
    return replies, total


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=("verify", "freeze", "run", "score"), nargs="?", default="verify")
    parser.add_argument("--commit")
    parser.add_argument("--pin")
    args = parser.parse_args()
    active = args.mode in ("run", "score")
    need((args.pin is not None) == (args.commit is not None) == active, "scope")
    if active:
        v.checkout(args.commit, list(SOURCES) + ["W2.sha256"])
    history()
    tok = h.r.tokenizer()
    pages, again, schedules, files = prepare(tok)
    pin = packet(files, args.mode == "freeze")
    print(pin, json.loads(files["prices.json"]), flush=True)
    if not active:
        return
    need(args.pin == pin, "wrong pin")
    c.private(BOX)
    c.private(SCOPE)
    spec = scope(args.commit, pin)
    need(SCOPE.read_bytes() == encode(spec), "scope or review")
    if args.mode == "run":
        BOX.mkdir()
    for arm, jobs in schedules.items():
        box = BOX/arm
        header = dict(event="start", **spec, arm=arm, model=h.MODELS[arm.split("_")[0]])
        if args.mode == "run":
            w.attempt(box, header, lambda event: live(arm, tok, pages, again, jobs, event))
        else:
            replies, total = audit(box, header, arm, tok, pages, again, jobs)
            result = w.decide(pages, jobs, replies)
            result.update(header=header, listed_nano_usd=total,
                          hashes={k: c.digest(box/k) for k in ("events.jsonl", "visible.json")})
            write(box/"decision.json", encode(result))
            print(arm, result["status"], total)


if __name__ == "__main__":
    main()
