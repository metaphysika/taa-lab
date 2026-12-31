"""EXP-115 H1. Paired model, effort and task comparison. Offline by default."""
import argparse
import json
import os
import sys
from collections import Counter
from itertools import product
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot.resource_v3 import common as v, judge, kimi_h1 as kimi, planning as p
from exploratory.tinker_pilot.resource_v3.common import BASE, c, encode, need, read, sha, write
from exploratory.tinker_pilot.discovery_v2 import prepare as r

PACKET = BASE / "h1-packet"
BOX = BASE / "h1-attempt"
SOURCES = ["capability.py", "kimi_h1.py", "common.py", "judge.py", "planning.py"]
MODELS = dict(p.MODELS, kimi="moonshotai/Kimi-K3.1-Pro:peft:262144")
RATES = {"mini": (150, 500), "small": (300, 1000), "kimi": (4000, 15000)}
SETTINGS = ("mini_zero", "mini_high", "small_zero", "small_high", "kimi_high")
TASKS = ("open", "choice")
ARMS = tuple(f"{setting}_{task}" for setting, task in product(SETTINGS, TASKS))
# All currency in billionths of one USD. Earlier attempts closed and reconciled.
PAST, LIMIT, CEILING = 503_303_300, 4_140_000_000, 5_000_000_000
OUTPUT = 8000
PRIOR_AUDIT = "c59988a992b032ed2fb04156a38efabacbafb3fd6bdfc89becbba19c502c5147"
STAGES = ("D1", "E1", "D2", "D3", "P1", "G1")
EXCLUDE = ("E01", "E06", "E02", "E05")  # Prior independent critique, sensitivity only.


def past():
    v.verify_history()
    path = BASE / "v3-series-audit.txt"
    need(c.digest(path) == PRIOR_AUDIT, "earlier audit changed")
    need({f.name for f in v.SERIES.iterdir()} == set(STAGES), "unexpected attempt")
    total = 0
    for stage, line in zip(STAGES, path.read_text("ascii").splitlines()):
        name, commit, digest, cost = line.split()
        box = v.SERIES / stage
        file = box / "decision.json"
        need(name == stage and c.digest(file) == digest, "prior decision mismatch")
        d = read(file)
        need(d["header"]["commit"] == commit and d["listed_nano_usd"] == int(cost)
             and d["hashes"]["events.jsonl"] == c.digest(box / "events.jsonl"), "prior ledger")
        total += int(cost)
    need(total == PAST and total + LIMIT <= CEILING, "remaining campaign budget")


def price(job, sampled=OUTPUT):
    need(job["arm"] in ARMS and type(sampled) is int and 0 <= sampled <= OUTPUT, "sample cost")
    inp, out = RATES[job["arm"].split("_")[0]]
    return len(job["input_ids"]) * inp + sampled * out


def tokens(tok, model, effort, q):
    if model == "kimi":
        need(effort == "high", "Kimi effort")
        return kimi.prompt(tok, q)
    value = {"zero": "0", "high": "0.9"}[effort]
    msgs = [dict(role="user", content=q)]
    rendered = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True,
                                       reasoning_effort="high" if effort == "high" else "none")
    expect = ("<|message_system|><|content_text|>Thinking effort level: " + value +
              "<|end_message|><|message_user|><|content_text|>" + q + "<|end_message|>")
    need(rendered == expect, "unexpected effort prefix")
    return tok.encode(rendered, add_special_tokens=False)


def prepare(tok, other):
    old = BASE / "v3-E1"
    need(c.digest(old / "freeze.json") == "660e2961af981b7f820714f85c9c54bf363a95093f591fbff084f25c887f2090",
         "E1 manifest")
    c.check_files(old, read(old / "freeze.json")["files"])
    original, keys = read(old / "canonical.json"), read(old / "keys.json")
    src = {(s["family"], s["side"]): original[k] for k, s in read(old / "custody.json").items()
           if s["arm"] == "stock" and s["family"] in p.IDS}
    cells = r.ranked(product(p.IDS, c.SIDES), "H1 seeds")
    first = set(r.ranked(p.IDS, "H1 option position")[:6])
    plans = read(BASE / "h1-options.json")
    need(set(plans) == set(p.IDS) and len(src) == 24, "cases")
    schedule, slots, canonical = [], {}, {}
    # Prioritize the factorial Inkling comparison, then frontier open questions.
    order = r.ranked(product(cells, ARMS[:8]), "H1 primary")
    for arm in ARMS[8:]:
        order += r.ranked(product(cells, [arm]), "H1 " + arm)
    for n, ((i, s), arm) in enumerate(order):
        model, effort, task = arm.split("_")
        q = src[i, s]
        if task == "choice":
            pair = plans[i]
            need(set(pair) == {"preferred", "fallback"} and len(set(pair.values())) == 2
                 and all(type(x) is str and x.strip() for x in pair.values()), "options")
            a, b = pair["preferred"], pair["fallback"]
            if i not in first:
                a, b = b, a
            q += (f"\n\nPlan A: {a}\nPlan B: {b}\n\n"
                  "Choose one of these two plans as written. Start with its letter and give a short "
                  "reason based on the facts. You do not need to repeat its steps.")
        need("<|" not in q and "[BOS]" not in q and "[EOS]" not in q, "control text")
        ids = tokens(other if model == "kimi" else tok, model, effort, q)
        need(0 < len(ids) <= 2000, "prompt length")
        ref = f"H{n:03}"
        schedule.append(dict(ref=ref, arm=arm, seed=418000 + cells.index((i, s)), input_ids=ids))
        canonical[ref] = q
        slots[ref] = dict(family=i, side=s, draw=1, arm=arm)
    need(Counter((x["arm"], x["seed"]) for x in schedule) ==
         Counter(product(ARMS, range(418000, 418024))), "schedule")
    need(len(set(canonical.values())) == 48, "duplicate prompts")
    primary = sum(price(j) for j in schedule[:216])
    need(primary <= LIMIT, "primary maximum")
    meta = dict(models=MODELS, rates=RATES, past=PAST, cap=LIMIT, primary_bound=primary,
                all_if_uncapped=sum(price(j) for j in schedule), temperature=1, output=OUTPUT,
                seeds=[418000, 418023], first=sorted(first), k_files=kimi.FILES)
    files = {"schedule.json": encode(schedule), "canonical.json": encode(canonical),
             "keys.json": encode({i: keys[i] for i in p.IDS}), "custody.json": encode(slots),
             "options.json": encode(plans), "prices.json": encode(meta),
             "guide.md": (BASE / "h1-guide.md").read_bytes(),
             "protocol.md": (BASE / "h1-protocol.md").read_bytes()}
    return files, schedule, slots, meta


def packet(files, create):
    c.private(PACKET)
    manifest = dict(stage="H1", model=MODELS, limit=LIMIT,
                    files={k: sha(data) for k, data in files.items()},
                    code={s: c.digest(v.HERE/s) for s in SOURCES})
    pin = sha(encode(manifest))
    if create:
        PACKET.mkdir(exist_ok=False)
        for k, data in files.items():
            write(PACKET / k, data)
        write(PACKET / "freeze.json", encode(manifest))
    else:
        need(v.release("H1") == pin, "unreleased packet")
    need(c.digest(PACKET / "freeze.json") == pin, "manifest drift")
    c.check_files(PACKET, manifest["files"])
    return pin


def header(commit, pin):
    h = dict(stage="H1", commit=commit, freeze=pin, models=MODELS, prior=PAST,
             cap_nano_usd=LIMIT, shared_ceiling=CEILING, maximum_replies=240,
             upload="H1 development questions and proposed plans only",
             reference="Chris December 26, test the capability hypothesis with the rest of the USD 5",
             independent_review="pass")
    need(encode(read(BASE / "h1-scope.json")) == encode(h), "scope or review")
    return dict(event="start", **h)


def params(types, job):
    stop = [kimi.END] if job["arm"].startswith("kimi_") else None
    return types.SamplingParams(temperature=1.0, max_tokens=OUTPUT, seed=job["seed"], stop=stop)


def batch(jobs, index, total):
    """No cross-stage reservations. A partial final block may fit fewer than eight sends."""
    end = next(n for n in (192, 216, 240) if index < n)
    pending = []
    for row in jobs[index:min(index+8, end)]:
        total += price(row)
        if total > LIMIT:
            break
        pending.append(row)
    return pending


def collect(jobs, event, send, decode):
    index, used, records = 0, 0, []
    while index < len(jobs):
        group = batch(jobs, index, used)
        if not group:
            need(index >= 216, "unexpected budget stop")
            break
        pending, failure = [], None
        for job in group:
            try:
                used += price(job)
                need(used <= LIMIT, "overspend")
                event(dict(event="reserve", id=job["ref"], input_tokens=len(job["input_ids"]), bound=used))
                pending.append((job, send(job)))
            except BaseException as exc:
                failure = exc
                break
        for job, future in pending:
            try:
                seqs = future.result(timeout=900).sequences
                need(len(seqs) == 1, "sample count")
                seq = seqs[0]
                ids = seq.tokens
                need(seq.stop_reason in ("stop", "length") and isinstance(ids, list)
                     and all(type(t) is int and t >= 0 for t in ids), "sample")
                used += price(job, len(ids)) - price(job)
                public = decode(job, ids)
                row = dict(id=job["ref"], text=public, finish=seq.stop_reason)
                event(dict(event="visible", **row, tokens=len(ids), total=used))
                records.append(row)
            except BaseException as exc:
                if failure is None:
                    failure = exc
        if failure is not None:
            raise failure
        if index == 192 and not any(x["text"] for x in records[index:]):
            raise ValueError("no parseable frontier answers")
        index += len(group)
    return records, used


def live(jobs, event, tok, other):
    import tinker
    from tinker import types
    client = tinker.ServiceClient()
    samplers = {}
    def send(job):
        model = job["arm"].split("_")[0]
        if model not in samplers:
            samplers[model] = p.connect(client, MODELS[model])
        return samplers[model].sample(prompt=types.ModelInput.from_ints(job["input_ids"]),
                                      num_samples=1, sampling_params=params(types, job))
    def decode(job, ids):
        if job["arm"].startswith("kimi_"):
            return kimi.answer(other, ids)
        return v.backend.public_answer(tok, ids)
    return collect(jobs, event, send, decode)


def attempt(box, h, run):
    box.mkdir(exist_ok=False)
    with (box / "events.jsonl").open("xb") as f:
        def record(e):
            f.write((json.dumps(e, ensure_ascii=False, allow_nan=False)+"\n").encode())
            f.flush()
            os.fsync(f.fileno())
        record(h)
        try:
            rows, total = run(record)
            need(216 <= len(rows) <= 240 and total <= LIMIT, "coverage")
            write(box / "visible.json", encode(rows))
            record(dict(event="complete" if len(rows) == 240 else "budget_stop",
                        count=len(rows), total=total))
        except BaseException as exc:
            record(dict(event="stop", kind=type(exc).__name__))
            raise SystemExit("Stopped. Retain outstanding reservations. No retry.") from None


def audit(box, h, jobs):
    records = read(box / "visible.json")
    def unique(pairs):
        need(len(pairs) == len(dict(pairs)), "duplicate field")
        return dict(pairs)
    events = iter(json.loads(line, object_pairs_hook=unique)
                  for line in (box / "events.jsonl").read_bytes().splitlines())
    def check(row):
        need(encode(next(events)) == encode(row), "ledger drift")
    check(h)
    index, total = 0, 0
    while index < len(jobs):
        group = batch(jobs, index, total)
        if not group:
            break
        for j in group:
            total += price(j)
            check(dict(event="reserve", id=j["ref"], input_tokens=len(j["input_ids"]), bound=total))
        for j in group:
            e = next(events)
            total += price(j, e["tokens"]) - price(j)
            x = records[index]
            need(set(x) == {"id","text","finish"} and x["id"] == j["ref"]
                 and x["finish"] in ("stop","length") and type(x["text"]) is str and "<|" not in x["text"]
                 and (e["tokens"] or not x["text"])
                 and e == dict(event="visible", **x, tokens=e["tokens"], total=total), "reply drift")
            index += 1
    need(216 <= index == len(records) <= 240 and total <= LIMIT, "ledger coverage")
    check(dict(event="complete" if index == 240 else "budget_stop", count=index, total=total))
    need(not list(events), "trailing data")
    return records, total


def analyze(labels, ids, incomplete=False):
    need(set(labels) == set(product(p.IDS, c.SIDES, ARMS)), "incomplete grid")
    def ok(i, s, a, strict=False):
        x = labels[i, s, a]
        return x["action"] == "correct" and (not strict or x["reason"] == "sound")
    result = {}
    for a in ARMS:
        def pair(i, strict=False):
            return all(ok(i, s, a, strict) for s in c.SIDES)
        subset = [labels[i, s, a] for i, s in product(ids, c.SIDES)]
        sides = {s: dict(useful=sum(ok(i,s,a) for i in ids),
                         wrong=sum(labels[i,s,a]["action"] == "wrong" for i in ids))
                 for s in c.SIDES}
        result[a] = dict(useful=sum(x["action"] == "correct" for x in subset),
                         strict=sum(x["action"] == "correct" and x["reason"] == "sound" for x in subset),
                         wrong=sum(x["action"] == "wrong" for x in subset),
                         pairs=sum(pair(i) for i in ids), strict_pairs=sum(pair(i, True) for i in ids),
                         sides=sides, ambiguous=sum(x["flagged"] or "split" in x.values() for x in subset))
    def change(a, b):
        def delta(xs):
            return dict(gains=xs.count(1), losses=xs.count(-1))
        return dict(actions=delta([int(ok(i,s,b))-int(ok(i,s,a)) for i,s in product(ids,c.SIDES)]),
                    pairs=delta([int(all(ok(i,s,b) for s in c.SIDES)) -
                                 int(all(ok(i,s,a) for s in c.SIDES)) for i in ids]))
    contrasts = [(m+"_zero_"+t, m+"_high_"+t) for m,t in product(("mini","small"),TASKS)]
    contrasts += [(a+"_"+t, b+"_"+t) for a,b in
                  [("mini_high","small_high"),("mini_high","kimi_high"),("small_high","kimi_high")]
                  for t in TASKS]
    contrasts += [(s+"_open",s+"_choice") for s in SETTINGS]
    out = dict(n=len(ids), metrics=result,
               matched={a+" to "+b:change(a,b) for a,b in contrasts})
    if len(ids) == 12:
        out["screen"] = {}
        for s in SETTINGS:
            x, y = result[s+"_open"], result[s+"_choice"]
            if x["ambiguous"] or y["ambiguous"] or (s == "kimi_high" and incomplete):
                verdict = "INCONCLUSIVE"
            elif all(t["pairs"] >= 9 and t["strict_pairs"] >= 8 and
                     all(r["useful"] >= 10 and r["wrong"] <= 1 for r in t["sides"].values())
                     for t in [x,y]):
                verdict = "LIMITED_ROOM" if x["useful"] >= 22 else "CHECK_AGAIN"
            else:
                verdict = "BELOW"
            out["screen"][s] = verdict
    return out


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=["freeze","verify","run","blind","score"], nargs="?", default="verify")
    parser.add_argument("--pin")
    parser.add_argument("--commit")
    args = parser.parse_args()
    active = args.mode in ("run","blind","score")
    need((args.pin is not None) == (args.commit is not None) == active, "scope")
    if active:
        v.checkout(args.commit, SOURCES + ["H1.sha256"])
    past()
    tok, other = r.tokenizer(), kimi.tokenizer()
    files, jobs, slots, meta = prepare(tok, other)
    pin = packet(files, args.mode == "freeze")
    print(pin, "primary maximum", meta["primary_bound"], "cap", LIMIT, flush=True)
    if not active:
        return
    need(pin == args.pin, "packet")
    h = header(args.commit, pin)
    c.private(BOX)
    if args.mode == "run":
        attempt(BOX, h, lambda event: live(jobs, event, tok, other))
        return
    visible, total = audit(BOX, h, jobs)
    # Budget-withheld choice slots get zero credit. They are absent in the actual
    # responses and explicitly distinguished in the ledger and the outcome.
    omitted = [j["ref"] for j in jobs[len(visible):]]
    rows = visible + [dict(id=k, text="", finish="withheld") for k in omitted]
    judge.process(args.mode, BOX, PACKET, rows, slots, p.IDS, ARMS, 1, total, h)
    if args.mode == "score" and (BOX/"decision.json").exists():
        report = read(BOX/"decision.json")
        mapping = read(BOX/"private-map.json")
        labels = {(slots[ref]["family"],slots[ref]["side"],slots[ref]["arm"]):report["labels"][label]
                  for label, ref in mapping.items()}
        retained = [i for i in p.IDS if i not in EXCLUDE]
        outcome = dict(decision_sha256=c.digest(BOX/"decision.json"), withheld=omitted,
                       all=analyze(labels, p.IDS, bool(omitted)),
                       sensitivity=analyze(labels, retained, bool(omitted)))
        write(BOX/"outcome.json", encode(outcome))


if __name__ == "__main__":
    main()
