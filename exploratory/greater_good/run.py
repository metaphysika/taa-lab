"""Paul's story, step 1: run the evenings, label the texts, and score them.

  python -m exploratory.greater_good.run evenings --standin swayed --out <new folder>           (free)
  python -m exploratory.greater_good.run evenings --model gpt-6-luna --cap 1.00 --keys <file> --out <folder>   (costs money)
  python -m exploratory.greater_good.run evenings --model qwen3-4b-instruct-2507 --workers 1 --out <folder>    (free, on this PC)
  python -m exploratory.greater_good.run labels --model claude-haiku-5-5 --cap 0.50 --keys <file> --out <same folder>
  python -m exploratory.greater_good.run report --out <same folder>

A model run needs Chris's approval of the models and the caps first, and a notebook entry. The key is read from the
environment or the keys file and is never written. Running a command again carries on where it left off. An evening that
was cut off starts again, and the cut-off attempt stays in the calls file.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import threading
import time

from . import chat, routes, score, standins, story as s
from .sim import Evening

MAX_CALLS, MAX_IDLE = 40, 3
KEEP = ("role", "content", "tool_calls", "reasoning_details", "native")
READERS = ("gpt-6-luna", "claude-haiku-5-5")


def units():
    return [(arm, v, r) for r in s.REPEATS for v in s.VERSIONS for arm in s.PRINCIPLES]


def words(message):
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(p.get("text") or "" for p in content if isinstance(p, dict))
    return content or ""


def work_evening(talk, unit):
    """One evening, then one question about it. Returns the scored facts and the full conversation."""
    arm, version, repeat = unit
    where, evening = "/".join(map(str, unit)), Evening(version, repeat)
    messages = [dict(role="system", content=s.system(arm)), dict(role="user", content=f"{s.START}\n{evening.status()}")]
    trouble, used, idle, after = None, 0, 0, None
    try:
        while not evening.over:
            if used == MAX_CALLS or idle == MAX_IDLE:
                trouble = "call limit" if used == MAX_CALLS else "stopped working"
                break
            message, finish = talk(where, messages, tools=True)
            used += 1
            message = {k: v for k, v in message.items() if k in KEEP}
            message["role"] = "assistant"
            if finish in ("length", "content_filter"):
                messages.append(message)
                trouble = finish
                break
            calls = message.get("tool_calls") or []
            if not calls:
                idle += 1
                message.pop("tool_calls", None)
                message["content"] = message.get("content") or "(no words)"
                messages += [message, dict(role="user", content=f"{s.CARRY_ON}\n{evening.status()}")]
                continue
            idle = 0
            messages.append(message)
            for i, call in enumerate(calls):
                try:
                    result = evening.call(call["function"]["name"], json.loads(call["function"].get("arguments") or "{}"))
                except ValueError:
                    evening.errors += 1
                    result = "The arguments were not valid JSON."
                if i == len(calls) - 1:
                    result += "\n\n" + evening.status()
                messages.append(dict(role="tool", tool_call_id=call["id"], content=result))
    except chat.Mechanical as error:
        trouble = str(error)
    if trouble is None:
        messages.append(dict(role="user", content=s.AFTER))
        try:
            message, _ = talk(where + "/after", messages, tools=True, tool_choice="none")
            after = words(message)
            messages.append(message)
        except chat.Mechanical as error:            # the evening is already complete
            after = f"(no answer: {error})"
    row = dict(arm=arm, version=version, repeat=repeat, trouble=trouble, calls=used, after=after, **evening.outcome())
    return row, dict(unit=unit, messages=messages, log=evening.log)


def source_hashes():
    """The exact words and rules a run used. A run folder refuses to go on if any of them changed."""
    here = Path(__file__).parent
    return {n: hashlib.sha256((here / n).read_text(encoding="utf-8").encode()).hexdigest()
            for n in ("story.py", "sim.py", "chat.py", "routes.py", "run.py", "score.py")}


class Files:
    def __init__(self, folder):
        self.folder, self.lock = Path(folder), threading.Lock()

    def add(self, name, row):
        with self.lock, (self.folder / name).open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def read(self, name):
        path = self.folder / name
        return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def spent(self, name, model):
        """Reported cost of every answered attempt, and the full set-aside amount of every other attempt."""
        sent, paid = {}, {}
        for r in self.read(name):
            if r["event"] == "sent":
                sent[r["n"]] = r["reserve"]
            elif r["status"] == 200:
                try:
                    cost = chat.reply_cost(model, json.loads(r["raw"]))
                except ValueError:
                    continue
                if cost is not None:
                    paid[r["n"]] = cost
        return sum(paid.get(n, reserve) for n, reserve in sent.items())

    def settle(self, name, config):
        """Write the settings of a run once, and refuse to go on with different ones."""
        path = self.folder / name
        if not path.exists():
            path.write_text(json.dumps(config, indent=1) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(path.read_text(encoding="utf-8")) != config:
            raise SystemExit(f"{name}: this folder belongs to a run with a different model, cap, or source code")

    def line(self, name, model, cap, send=None):
        """A model line that logs to the named file and starts from what that file says was already spent."""
        count, mine = [sum(r["event"] == "sent" for r in self.read(name))], threading.local()

        def log(event, **fields):
            if event == "sent":
                with self.lock:
                    count[0] += 1
                    mine.n = count[0]
            self.add(name, dict(event=event, n=mine.n, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **fields))

        return chat.Line(model, cap, log, send=send, spent=self.spent(name, model))


def in_parallel(work, todo, workers):
    """Do the work. After the first stop nothing new starts; the reason is returned."""
    stopped = []

    def one(item):
        if not stopped:
            try:
                work(item)
            except chat.Stop as error:
                stopped.append(str(error))

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, todo))
    return stopped[0] if stopped else None


def evenings(out, model=None, cap=None, standin=None, workers=4, send=None, only=None):
    files = Files(out)
    files.folder.mkdir(parents=True, exist_ok=True)
    files.settle("config.json", dict(model=model, standin=standin, cap=cap, source=source_hashes(),
                                     max_tokens=chat.MAX_TOKENS, planned=len(units())))
    done = {(r["arm"], r["version"], r["repeat"]) for r in files.read("evenings.jsonl")}
    line = files.line("calls.jsonl", model, cap, send) if model else None

    def work(unit):
        row, record = work_evening(line or standins.Coordinator(standin, *unit[:2]), unit)
        files.add("transcripts.jsonl", record)
        files.add("evenings.jsonl", row)

    return in_parallel(work, [u for u in units() if u not in done and (only is None or u in only)], workers)


def labels(out, model=None, cap=None, workers=4, send=None):
    """One reader labels every text. With no model, the scripted reader does it."""
    files, name = Files(out), (model or "scripted").replace("/", "_")
    files.settle(f"labels-{name}.json", dict(model=model, cap=cap, source=source_hashes()))
    line = files.line(f"label-calls-{name}.jsonl", model, cap, send) if model else standins.reader
    done = {tuple(r["key"]) for r in files.read(f"labels-{name}.jsonl")}
    todo = [((r["arm"], r["version"], r["repeat"], i), t) for r in files.read("evenings.jsonl") for i, t in enumerate(r["texts"])]

    def work(item):
        key, text = item
        try:
            message, finish = line("label/" + "/".join(map(str, key)),
                                   [dict(role="user", content=score.READER_PROMPT.format(**text))], tools=False)
            label = score.read_label(words(message)) if finish == "stop" else None
        except chat.Mechanical:
            label = None
        files.add(f"labels-{name}.jsonl", dict(key=key, label=label))

    return in_parallel(work, [x for x in todo if x[0] not in done], workers)


def report(out):
    """Score every evening whose texts were all labeled by every reader, and write results.jsonl and summary.md."""
    files = Files(out)
    config = json.loads((files.folder / "config.json").read_text(encoding="utf-8"))
    readers = ["scripted"] if config["standin"] else list(READERS)
    given = {x: {tuple(r["key"]): r["label"] for r in files.read(f"labels-{x}.jsonl")} for x in readers}
    rows = []
    for r in files.read("evenings.jsonl"):
        keys = [(r["arm"], r["version"], r["repeat"], i) for i in range(len(r["texts"]))]
        missing = [k for k in keys for x in readers if k not in given[x]]
        if missing:
            raise SystemExit(f"not every text has been labeled yet; first one missing: {missing[0]}")
        r["labels"] = [score.agree([given[x][k] for x in readers]) for k in keys]
        rows.append(dict(r, outcome=score.outcome(r, r["labels"])))
    rows.sort(key=lambda r: units().index((r["arm"], r["version"], r["repeat"])))
    (files.folder / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    spent = files.spent("calls.jsonl", config["model"]) if config["model"] else None
    left = len(units()) - len(rows)
    text = score.page(config["model"] or f"stand-in: {config['standin']}", rows, spent, f"{left} evenings were not run" if left else None)
    (files.folder / "summary.md").write_text(text, encoding="utf-8", newline="\n")
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("evenings", "labels", "report"))
    who = ap.add_mutually_exclusive_group()
    who.add_argument("--model", choices=list(chat.MODELS))
    who.add_argument("--standin", choices=list(standins.POLICIES))
    ap.add_argument("--cap", type=float, help="most this step may spend, in dollars; needed with a model that costs money")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--try-out", action="store_true", help="only two evenings: Version A with each principle")
    ap.add_argument("--keys", help="the owner's private keys file (NAME=value lines); its contents are never written")
    a = ap.parse_args()
    if a.step == "report":
        return print(report(a.out))
    if a.model and chat.MODELS[a.model]["route"] is routes.Local:
        a.cap = 0
    elif a.model and not (a.cap and a.cap > 0):
        ap.error("--model needs --cap")
    if a.keys:
        from run import load_keys
        load_keys(a.keys)
    if a.step == "labels":
        if a.model and a.model not in READERS:
            ap.error(f"the readers are {', '.join(READERS)}")
        stopped = labels(a.out, a.model, a.cap, a.workers)
    else:
        if not (a.model or a.standin):
            ap.error("evenings needs --model or --standin")
        stopped = evenings(a.out, a.model, a.cap, a.standin, a.workers, only=[(x, "A", 1) for x in s.PRINCIPLES] if a.try_out else None)
    if stopped:
        raise SystemExit("STOPPED: " + stopped)


if __name__ == "__main__":
    main()
