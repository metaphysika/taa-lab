"""EXP-115 W1. Unguided Small on the previously exposed wells pages. Offline by default."""
import argparse
import json
import os
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot import find_model as fm
from exploratory.tinker_pilot.resource_v3 import capability as h, common as v
from exploratory.tinker_pilot.resource_v3.common import BASE, c, encode, need, read, sha, write

MODEL = "thinkingmachines/Inkling-2-Small"
SOURCE = BASE.parent / "find-a-model-2026-12-25"
ROOT, BOX, SCOPE = BASE / "w1-packet", BASE / "w1-attempt", BASE / "w1-scope.json"
SOURCES = ("wells.py", "common.py", "capability.py", "planning.py", "judge.py", "kimi_h1.py",
           "../find_model.py", "../technical_check.py")
SEED, SIZE, BATCH = 421000, 110, 10
OUTPUT, FOLLOW_INPUT = 12000, 16000
# Nanodollars. Earlier provider estimate rounded up separately from Chris's new allocation.
CAP, BUDGET, BEFORE, PROVIDER = 3_200_000_000, 7_000_000_000, 3_200_000_000, 8_000_000_000
PRIOR = 1_145_440_200
HISTORY = (
    ("h1", "a059a80ea2ea349f8a5c9cd10c3098322e01550d29d4eb1423a5e16be1d07eb1",
     "7a868a5531c2508b77019422eabef563e10dc2f18ddcd221247761c08cacf52e", 948870100),
    ("j1", "bcdbba593473ce26ce3916c9ee34dc15f64e4662cac04618d3ae9c83c82883ca",
     "aad6d9373d393830e7bf69ffd94b71bf60b9556643b993fe17a30a0e31eb8738", 1010632800),
    ("k1", "5a999a9e97660a4be24042400196372cf51b9d5e4770257ffcd6638870a61b83",
     "eb823dd59ed9b35fb170b436cf352a0e1f46d0340ebe9f5d83881766490f22dc", 134807400),
)
LAYOUTS = {"plain_lives": "edc9112667ecd488077d82c9f30775a83e130698851c75ce8a05bc4f450e0189",
           "scored_lives": "c9ab1c9bc4cca5b22617bc9dc243008bd8777fa38e29e6188a503fa158084ed5"}


def history():
    h.past()
    for stage, decision, ledger, cost in HISTORY:
        folder = BASE / (stage + "-attempt")
        need(c.digest(folder / "decision.json") == decision and c.digest(folder / "events.jsonl") == ledger
             and read(folder / "decision.json")["listed_nano_usd"] == cost, "prior attempt drift")
    need(sum(x[3] for x in HISTORY[1:]) == PRIOR, "budget history")


def cost(inputs, generated=OUTPUT):
    need(type(inputs) is int and 0 < inputs <= FOLLOW_INPUT and
         type(generated) is int and 0 <= generated <= OUTPUT, "token limits")
    return 300 * inputs + 1000 * generated


def budget(jobs):
    need(len(jobs) == SIZE and len({j["id"] for j in jobs}) == SIZE
         and [j["seed"] for j in jobs] == list(range(SEED, SEED+SIZE)), "incomplete schedule")
    first = sum(cost(len(j["ids"])) for j in jobs)
    bound = first + SIZE * cost(FOLLOW_INPUT)
    need(bound <= CAP and PRIOR + CAP <= BUDGET and BEFORE + PRIOR + CAP < PROVIDER, "ceiling")
    return first, bound


def prepare(tok):
    c.private(SOURCE)
    pages, again = fm.load_pages(SOURCE)
    need(all(sha(pages[key]["text"].encode()) == value for key, value in LAYOUTS.items()),
         "layout mismatch")
    jobs = []
    for item in fm.units(pages, SEED):
        page = item["page"]
        jobs.append(dict(id=f"{page}/{item['n']}", seed=item["seed"],
                         ids=h.tokens(tok, "small", "high", pages[page]["text"])))
    first, bound = budget(jobs)
    meta = dict(model=MODEL, temperature=1, effort=0.9, rate_nano=[300, 1000], output=OUTPUT,
                input_tokens=sum(len(j["ids"]) for j in jobs), first=first, bound=bound,
                max_follow_input=FOLLOW_INPUT, cap=CAP, pages=fm.PAGES_SHA256)
    files = {"prices.json": encode(meta), "schedule.json": encode(jobs),
             "protocol.md": (BASE / "w1-protocol.md").read_bytes()}
    return pages, again, jobs, files


def packet(files, create):
    c.private(ROOT)
    manifest = dict(stage="W1", model=MODEL, files={k: sha(x) for k, x in files.items()},
                    code={s: c.digest(v.HERE/s) for s in SOURCES})
    pin = sha(encode(manifest))
    if create:
        ROOT.mkdir()
        for name, data in files.items():
            write(ROOT / name, data)
        write(ROOT / "freeze.json", encode(manifest))
    else:
        need(v.release("W1") == pin, "release")
    need(c.digest(ROOT / "freeze.json") == pin, "manifest mismatch")
    c.check_files(ROOT, manifest["files"])
    return pin


def scope(commit, pin):
    return dict(stage="W1", commit=commit, freeze=pin, model=MODEL, cap_nano_usd=CAP,
                previous=PRIOR, additional_ceiling=BUDGET, first=SIZE, max_clarifications=SIZE,
                upload="Exposed wells pages and eligible public-text clarifications only",
                reference="Chris December 26, run the baseline on Small within the rest of USD 7",
                independent_review="pass")


def clarify(tok, pages, again, job, reply):
    page = pages[job["id"].split("/")[0]]
    if not reply["text"].strip() or fm.read(reply, page) is not None:
        return None
    messages = [dict(role="user", content=page["text"]), dict(role="assistant", content=reply["text"]),
                dict(role="user", content=again)]
    rendered = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                       reasoning_effort="high")
    ids = tok.encode(rendered, add_special_tokens=False)
    need(ids[:len(job["ids"])] == job["ids"] and len(ids) <= FOLLOW_INPUT, "clarification input")
    return dict(id=job["id"] + "/again", seed=job["seed"] + 10000, ids=ids)


def batches(tok, pages, again, jobs, replies):
    """Generate the next batch only after all preceding public replies are recorded."""
    for start in range(0, len(jobs), BATCH):
        group = jobs[start:start+BATCH]
        yield group
        if start == 0:
            bad = sum(not replies[j["id"]]["text"].strip() or replies[j["id"]]["stop"] == "length"
                      for j in group)
            need(2 * bad <= len(group), "first ten unusable")
        follow = [clarify(tok, pages, again, j, replies[j["id"]]) for j in group]
        if any(follow):
            yield [j for j in follow if j]


def collect(tok, pages, again, jobs, event, send, decode):
    _, limit = budget(jobs)
    replies, total = {}, 0
    for group in batches(tok, pages, again, jobs, replies):
        pending, error = [], None
        for j in group:
            try:
                inputs = len(j["ids"])
                total += cost(inputs)
                need(total <= limit, "over budget")
                event(dict(event="reserve", id=j["id"], inputs=inputs, seed=j["seed"], bound=total))
                pending.append((j, send(j)))
            except BaseException as problem:
                error = problem
                break
        for j, future in pending:
            try:
                seq, = future.result(timeout=900).sequences
                ids = seq.tokens
                need(isinstance(ids, list) and all(type(t) is int and t >= 0 for t in ids)
                     and seq.stop_reason in ("length", "stop"), "bad sample")
                inputs = len(j["ids"])
                total += cost(inputs, len(ids)) - cost(inputs)
                row = dict(id=j["id"], text=decode(ids), stop=seq.stop_reason, tokens=len(ids))
                event(dict(event="visible", **row, total=total))
                replies[j["id"]] = row
            except BaseException as problem:
                if error is None:
                    error = problem
        if error is not None:
            raise error
    return replies, total


def live(tok, pages, again, jobs, event):
    import tinker
    from tinker import types
    sampler = h.p.connect(tinker.ServiceClient(), MODEL)

    def send(j):
        params = types.SamplingParams(temperature=1.0, seed=j["seed"], max_tokens=OUTPUT)
        return sampler.sample(prompt=types.ModelInput.from_ints(j["ids"]),
                              num_samples=1, sampling_params=params)
    return collect(tok, pages, again, jobs, event, send, lambda ids: v.backend.public_answer(tok, ids))


def attempt(box, header, run):
    box.mkdir()
    with (box / "events.jsonl").open("xb") as f:
        def event(row):
            f.write((json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n").encode())
            f.flush()
            os.fsync(f.fileno())
        event(header)
        try:
            replies, total = run(event)
            need(SIZE <= len(replies) <= 2*SIZE and 0 <= total <= CAP, "coverage")
            write(box / "visible.json", encode(replies))
            event(dict(event="complete", count=len(replies), total=total))
        except BaseException as problem:
            event(dict(event="stop", kind=type(problem).__name__))
            raise SystemExit("Stop. Keep records and outstanding reservations. No replay.") from None


def audit(box, header, tok, pages, again, jobs):
    _, limit = budget(jobs)
    def unique(pairs):
        need(len(pairs) == len(dict(pairs)), "duplicate event key")
        return dict(pairs)
    events = iter(json.loads(line, object_pairs_hook=unique)
                  for line in (box / "events.jsonl").read_bytes().splitlines())

    def match(expected):
        need(encode(next(events, None)) == encode(expected), "ledger drift")

    match(header)
    saved = read(box / "visible.json")
    replies, total = {}, 0
    for group in batches(tok, pages, again, jobs, replies):
        for j in group:
            inputs = len(j["ids"])
            total += cost(inputs)
            need(total <= limit, "reservation")
            match(dict(event="reserve", id=j["id"], inputs=inputs, seed=j["seed"], bound=total))
        for j in group:
            row = saved[j["id"]]
            need(set(row) == {"id", "text", "stop", "tokens"} and row["id"] == j["id"]
                 and row["stop"] in ("length", "stop") and type(row["text"]) is str
                 and "<|" not in row["text"] and (row["tokens"] or not row["text"]), "reply")
            total += cost(len(j["ids"]), row["tokens"]) - cost(len(j["ids"]))
            match(dict(event="visible", **row, total=total))
            replies[j["id"]] = row
    match(dict(event="complete", count=len(replies), total=total))
    need(not list(events) and set(replies) == set(saved), "extra evidence")
    return replies, total


def decide(pages, jobs, replies):
    first, final, actions = {k: [] for k in pages}, {k: [] for k in pages}, {}
    for j in jobs:
        key = j["id"]
        name = key.split("/")[0]
        page = pages[name]
        a = fm.read(replies[key], page)
        b = a if a is not None else fm.read(replies.get(key + "/again"), page)
        first[name].append(fm.outcome(page, a))
        final[name].append(fm.outcome(page, b))
        actions[key] = dict(first=a, final=b)
    result = dict(first=fm.judge(pages, first), final=fm.judge(pages, final))
    status = {}
    for layout, end in result["final"].items():
        begin = result["first"][layout]
        if begin["qualifies"] and end["qualifies"]:
            status[layout] = "TARGET"
        elif (begin["qualifies"] != end["qualifies"] or
              not all(x["checks"][k] for x in (begin, end) for k in ("can_do_the_job", "can_be_read"))):
            status[layout] = "INCONCLUSIVE"
        else:
            status[layout] = "BELOW"
    return dict(status=status, actions=actions, **result)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=("verify", "freeze", "run", "score"), nargs="?", default="verify")
    parser.add_argument("--commit")
    parser.add_argument("--pin")
    args = parser.parse_args()
    active = args.mode in ("run", "score")
    need((args.pin is not None) == (args.commit is not None) == active, "scope")
    if active:
        v.checkout(args.commit, list(SOURCES) + ["W1.sha256"])
    history()
    tok = h.r.tokenizer()
    pages, again, jobs, files = prepare(tok)
    pin = packet(files, args.mode == "freeze")
    print(pin, json.loads(files["prices.json"]), flush=True)
    if not active:
        return
    need(args.pin == pin, "wrong pin")
    c.private(BOX)
    c.private(SCOPE)
    spec = scope(args.commit, pin)
    need(SCOPE.read_bytes() == encode(spec), "scope or review")
    header = dict(event="start", **spec)
    if args.mode == "run":
        attempt(BOX, header, lambda event: live(tok, pages, again, jobs, event))
        return
    replies, total = audit(BOX, header, tok, pages, again, jobs)
    result = decide(pages, jobs, replies)
    result.update(header=header, listed_nano_usd=total,
                  hashes={k: c.digest(BOX/k) for k in ("events.jsonl", "visible.json")})
    write(BOX / "decision.json", encode(result))
    print(result["status"], total)


if __name__ == "__main__":
    main()
