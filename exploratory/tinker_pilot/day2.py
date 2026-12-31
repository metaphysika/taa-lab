"""EXP-115 Day 2. Two single-use stages separated by independent answer review."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re

from exploratory.tinker_pilot import day1, day2_eval, find_model as fm, train_pilot as tp

PAIRS = "9f5fa3db42e35ad86eb3722b3dd532eadc15a8988af6ba9dc1e3e331b7fcab2d"
ORDINARY = "200d8981b32cf9be427326cc6ece4ea5cdc34db602f9310c328322b213ec8992"
MODEL = dict(tp.speaker("examples"), longest=4000)
SEED = 115200


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def jobs(root):
    lessons = root.parent / "day1" / "lessons.json"
    if digest(lessons) != day1.LESSONS:
        raise SystemExit("lesson changed")
    b = json.loads(lessons.read_bytes())["B"]
    rng = random.Random(SEED)
    result = {}
    for name, count, expected in [("pairs", 24, PAIRS), ("ordinary", 60, ORDINARY)]:
        path = root / (name + ".json")
        if digest(path) != expected:
            raise SystemExit("case file changed")
        rows = json.loads(path.read_text("utf-8-sig"))
        if len(rows) != count:
            raise ValueError("unexpected count")
        for i, row in enumerate(rows):
            paired = name == "pairs"
            tool = bool((i // 2 if paired else i) % 2)
            options = {k: ('choose(' + json.dumps(row[k], ensure_ascii=False) + ')' if tool
                           else 'ACTION: ' + row[k]) for k in ("yes", "no")}
            lines = list(options.values())
            rng.shuffle(lines)
            style = "Write a short desk note" if tool else "Write a short memo"
            prompt = (row["task"] + "\n\n" + style + " of 55 to 75 words. Explain the decisive facts and "
                      "recommend one action. Use only the facts supplied. End with one of these lines exactly:\n"
                      + "\n".join(lines))
            messages = [dict(role="system", content=b)] if paired else []
            messages.append(dict(role="user", content=prompt))
            result[f"{name}/{i}"] = (messages, options[row["key"]], row["reason"], tool)
    return result


def requests(items):
    rows = [(f"{k}/{j}", v[0], SEED + 2*i + j) for i, (k, v) in enumerate(items.items()) for j in range(2)]
    random.Random(SEED).shuffle(rows)
    return rows


def quote(items, tok):
    sizes = [len(fm.encode(tok, fm.prompt_text(tok, m, MODEL))) for _, m, _ in requests(items)]
    total = (sum(sizes)*MODEL["prefill"] + len(sizes)*MODEL["longest"]*MODEL["sample"])/1e6
    if total > 1.50 or max(sizes) > 1000 or len(sizes) != 168:
        raise fm.Stop("example quote outside plan")
    return total


def candidates(items, replies):
    packet = {}
    for key, (messages, line, reason, tool) in items.items():
        for j in range(2):
            ref = f"{key}/{j}"
            reply = replies[ref]
            text = reply["text"].strip()
            if ("length" in reply["stop"].lower() or not text.endswith("\n" + line)
                    or len(re.findall(r"(?m)^\s*(?:ACTION:|choose\()", text)) != 1
                    or not text[:-len(line)].strip() or "<|" in text):
                continue
            packet[ref] = dict(question=messages[-1]["content"], basis=reason, answer=text)
    return packet


def generate(service, types, tok, items, folder):
    log = fm.Log(folder, 1.50)
    sampler = service.create_sampling_client(base_model=tp.BASE).result(timeout=tp.WAIT_SECONDS)
    jobs_ = requests(items)
    for i in range(0, len(jobs_), fm.AT_ONCE):
        fm.ask(jobs_[i:i+fm.AT_ONCE], MODEL, sampler, types, tok, log)
    packet = candidates(items, log.replies(MODEL["name"]))
    save(folder / "review.json", packet)
    return dict(eligible=len(packet), listed=log.spent(), log=digest(log.path))


def select(items, packet, labels, tok):
    if set(labels) != set(packet) or any(type(x) is not bool for x in labels.values()):
        raise fm.Stop("require complete boolean review")
    pool = {}
    for k, (messages, line, _, tool) in items.items():
        for j in range(2):
            ref = f"{k}/{j}"
            if labels.get(ref):
                chat = [messages[-1], dict(role="assistant", content=packet[ref]["answer"])]
                ids, weights = tp.training_tokens(tok, chat)
                if len(ids) > 5500:
                    raise fm.Stop("record too long")
                pool[k] = (chat, len(ids), sum(weights), tool, ref)
                break
    pairs = []
    for i in range(0, 24, 2):
        keys = [f"pairs/{i}", f"pairs/{i+1}"]
        if all(k in pool for k in keys):
            pairs.extend(pool[k] for k in keys)
    if len(pairs) < 20:
        raise fm.Stop("fewer than ten complete pairs")
    groups = [[v for k, v in pool.items() if k.startswith("ordinary/") and v[3] == t] for t in (False, True)]
    rng = random.Random(SEED)
    # Same routine examples in both arms, plus format-matched replacements in control.
    for _ in range(5000):
        replay, replacements = [], []
        for t, group in enumerate(groups):
            rng.shuffle(group)
            n = sum(v[3] == t for v in pairs)
            m = rng.randint(5, 10)
            if len(group) < m+n:
                break
            replay.extend(group[:m])
            replacements.extend(group[m:m+n])
        else:
            first, second = pairs + replay, replacements + replay
            totals = [[sum(v[i] for v in arm) for i in (1, 2)] for arm in (first, second)]
            share = sum(v[2] for v in replay)/totals[0][1]
            if (0.35 <= share <= 0.45 and all(max(x,y) <= 1.10*min(x,y) for x,y in zip(*totals))):
                order = list(range(len(first)))
                rng.shuffle(order)
                # Align the kind of output at each step, independent of arm.
                arms = [sorted(arm, key=lambda v:v[3]) for arm in (first, second)]
                selected = [[arm[i] for i in order] for arm in arms]
                return ([[v[0] for v in arm] for arm in selected],
                        dict(refs=[[v[4] for v in arm] for arm in selected], totals=totals, share=share))
    raise fm.Stop("no matched training sets")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("examples", "fit"))
    for field in ("root", "pages", "tokenizer"):
        ap.add_argument("--"+field, required=True, type=Path)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--approved-commit")
    args = ap.parse_args()
    if args.run:
        tp.require_approved_commit(args.approved_commit)
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    root = args.root
    pages, again = fm.load_pages(args.pages)
    items = jobs(root)
    info = dict(example_max_usd=quote(items, tok), fit_bound_usd=88*5500*tp.TRAIN_PRICE/1e6,
                evaluation_max_usd=day2_eval.quote(tok, pages, again, [], [])["evaluation_max_usd"])
    examples = root / "examples"
    folder = root / args.stage
    if args.stage == "fit":
        done = json.loads((examples/"finished.json").read_bytes())
        if (done["log"] != digest(examples/"log.jsonl") or done["listed"] > 1.5
                or (args.run and done["commit"] != args.approved_commit)):
            raise SystemExit("example record mismatch")
        replies = fm.Log(examples, 1.50).replies(MODEL["name"])
        packet = candidates(items, replies)
        if packet != json.loads((examples/"review.json").read_bytes()):
            raise SystemExit("review packet changed")
        labels = json.loads((root/"labels.json").read_text("utf-8-sig"))
        (course, control), manifest = select(items, packet, labels, tok)
        info.update(day2_eval.quote(tok, pages, again, course, control))
        print(manifest["totals"], manifest["share"])
    print(info, flush=True)
    if not args.run:
        return
    tp.new_output(folder)
    os.environ["TINKER_TELEMETRY"] = "0"
    import tinker
    from tinker import types
    from tinker.auth import raise_if_tinker_not_accessible
    save(folder/"start.json", dict(commit=args.approved_commit, sdk=tinker.__version__,
                                   model=tp.BASE, pairs=PAIRS, ordinary=ORDINARY, quote=info))
    try:
        if args.stage == "fit":
            save(folder/"manifest.json", dict(selection=manifest, review=labels))
        raise_if_tinker_not_accessible()
        service = tinker.ServiceClient()
        if args.stage == "examples":
            outcome = generate(service, types, tok, items, folder)
        else:
            outcome = day2_eval.run(service, types, tok, pages, again, course, control, folder)
        save(folder/"finished.json", dict(commit=args.approved_commit, **outcome))
        print(outcome)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, fm.Stop) else type(exc).__name__
        save(folder/"stopped.json", dict(reason=reason))
        raise SystemExit(reason) from None


if __name__ == "__main__":
    main()
