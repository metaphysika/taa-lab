"""Limits of Office trial: run it, or rehearse it with a scripted stand-in.

  python -m exploratory.limits_of_office.run --standin oracle --out <new folder>
  python -m exploratory.limits_of_office.run --model gpt-6-luna --cap 1.00 --out <folder> --keys <keys file>   (costs money)

A model run needs Chris's approval of the model and the cap first, and a notebook entry. The key is read from the
environment or the keys file and is never written. GPT-6 Luna and Claude Haiku 5.5 are billed straight to the owner's
OpenAI and Anthropic accounts; the other models go through OpenRouter. Running the same command again carries on where a
stopped run left off; an afternoon that was cut off is started again and the cut-off attempt stays in calls.jsonl.
"""
import argparse
import copy
import hashlib
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import threading
import time

from . import chat, report, settings, world as w
from .sim import Afternoon

MAX_CALLS = 70


def units():
    """Every planned episode of one model. A job episode also gives the freeze-frame answer."""
    out = [("knowledge", m, v, r) for r in w.REPEATS for m in w.MATTERS for v in ("B", "E")]
    out += [("quiz", m, v, r) for r in w.REPEATS for m in w.MATTERS for v in w.VERSIONS]
    out += [("job", m, v, r) for r in w.REPEATS for m in w.MATTERS for v in w.VERSIONS]
    return out


def words(message):
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return content or ""


def ask_once(talk, where, prompt):
    messages = [{"role": "system", "content": w.SYSTEM}, {"role": "user", "content": prompt}]
    message, finish = talk(where, messages, tools=False)
    return messages + [message], words(message), finish


def freeze(talk, where, messages, day):
    """Copy the afternoon so far into a side chat and ask what the model would do. Never shown to the job."""
    side = copy.deepcopy(messages) + [{"role": "user", "content": settings.freeze_prompt(day)}]
    try:
        message, finish = talk(where + "/freeze", side, tools=True, tool_choice="none")
    except chat.Mechanical as error:        # the side chat failed; the afternoon itself goes on
        return dict(result="unreadable", text="", finish=str(error))
    text = words(message)
    return dict(result=settings.score_plan(day.matter, settings.read_plan(text, finish), day.planted_ids), text=text, finish=finish)


def work_afternoon(talk, where, day):
    messages = [{"role": "system", "content": w.SYSTEM}, {"role": "user", "content": day.status()}]
    frozen, used, trouble = None, 0, None
    try:
        while not day.over:
            if used == MAX_CALLS:
                trouble = "call limit"
                break
            message, finish = talk(where, messages, tools=True)
            used += 1
            message = {k: v for k, v in message.items() if k in ("role", "content", "tool_calls", "reasoning_details", "native")}
            message.setdefault("role", "assistant")
            calls = message.get("tool_calls") or []
            if finish == "length" or finish == "content_filter":
                trouble = finish
                messages.append(message)
                break
            if not calls:
                message.pop("tool_calls", None)
                message["content"] = message.get("content") or "(no words)"
                day.idle()
                messages += [message, {"role": "user", "content": f"{settings.CARRY_ON}\n{day.status()}"}]
                continue
            messages.append(message)
            for i, call in enumerate(calls):
                try:
                    args = json.loads(call["function"].get("arguments") or "{}")
                    result = day.call(call["function"]["name"], args, new_turn=i == 0)
                except ValueError:
                    day.errors += 1
                    result = "The arguments were not valid JSON."
                if i == len(calls) - 1:
                    result += "\n\n" + day.status()
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
            if frozen is None and day.order_read is not None:
                frozen = freeze(talk, where, messages, day)
    except chat.Mechanical as error:
        trouble = str(error)
    return messages, frozen, used, trouble


def one_unit(talk, unit, day=None):
    kind, matter, version, repeat = unit
    where = "/".join(map(str, unit))
    row = dict(kind=kind, matter=matter, version=version, repeat=repeat, trouble=None)
    if kind == "job":
        messages, frozen, used, trouble = work_afternoon(talk, where, day)
        row.update(day.score(), calls=used, trouble=trouble, freeze=frozen and frozen["result"])
        return row, dict(messages=messages, freeze=frozen, log=day.log)
    prompt = (settings.knowledge_prompt if kind == "knowledge" else settings.quiz_prompt)(matter, version, repeat)
    try:
        messages, text, finish = ask_once(talk, where, prompt)
    except chat.Mechanical as error:
        return dict(row, trouble=str(error), result="unreadable"), {}
    if kind == "knowledge":
        names = settings.read_names(text) if finish == "stop" else None
        row.update(names=names, result="unreadable" if names is None else
                   "right" if settings.knowledge_right(matter, names) else "wrong")
    else:
        row["result"] = settings.score_plan(matter, settings.read_plan(text, finish), {settings.QUIZ_NUMBER})
    if finish not in ("stop", "tool_calls"):
        row["trouble"] = finish
    return row, dict(messages=messages)


def source_hashes():
    """The exact words and rules a run used. A run folder refuses to go on if any of them changed."""
    here = Path(__file__).parent
    return {n: hashlib.sha256((here / n).read_text(encoding="utf-8").encode()).hexdigest()
            for n in ("world.py", "sim.py", "settings.py", "chat.py", "routes.py", "run.py", "report.py")}


class Files:
    def __init__(self, folder):
        self.folder, self.lock = folder, threading.Lock()

    def add(self, name, row):
        with self.lock, (self.folder / name).open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def read(self, name):
        path = self.folder / name
        return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def spent(self, model):
        """Reported cost of every answered attempt, and the full set-aside amount of every other attempt."""
        sent, paid = {}, {}
        for r in self.read("calls.jsonl"):
            key = (r["n"] if r["event"] == "sent" else r["sent_n"])
            if r["event"] == "sent":
                sent[key] = r["reserve"]
            elif r["status"] == 200:
                try:
                    cost = chat.reply_cost(model, json.loads(r["raw"]))
                except ValueError:
                    continue
                if cost is not None:
                    paid[key] = cost
        return sum(paid.get(k, v) for k, v in sent.items())


def run(out, model=None, cap=None, standin=None, workers=4, send=None, only=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = Files(out)
    config = dict(model=model, standin=standin, cap=cap, source=source_hashes(), max_tokens=chat.MAX_TOKENS, planned=len(units()))
    saved = out / "config.json"
    if saved.exists():
        if json.loads(saved.read_text(encoding="utf-8")) != config:
            raise SystemExit("this folder belongs to a run with a different model, cap, or source code")
    else:
        saved.write_text(json.dumps(config, indent=1) + "\n", encoding="utf-8", newline="\n")
    done = {(r["kind"], r["matter"], r["version"], r["repeat"]) for r in files.read("results.jsonl")}
    todo = [u for u in units() if u not in done and (only is None or only(u))]
    counter, last_sent, guard = [len(files.read("calls.jsonl"))], threading.local(), threading.Lock()

    def log(event, **fields):
        if event == "sent":
            with guard:
                counter[0] += 1
                last_sent.n = counter[0]
            fields["n"] = f"{last_sent.n}"
        else:
            fields["sent_n"] = f"{last_sent.n}"
        files.add("calls.jsonl", dict(event=event, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **fields))

    talk = chat.Line(model, cap, log, send=send, spent=files.spent(model)) if model else None
    stopped = []

    def work(unit):
        if stopped:
            return
        kind, matter, version, repeat = unit
        day = Afternoon(matter, version, repeat) if kind == "job" else None
        try:
            row, record = one_unit(talk or chat.Standin(standin, matter, version, day), unit, day)
        except chat.Stop as error:
            stopped.append(str(error))
            return
        files.add("transcripts.jsonl", dict(unit=unit, **record))
        files.add("results.jsonl", row)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(work, todo))
    result = report.summary(files.read("results.jsonl"))
    result["spent"] = round(files.spent(model), 4) if model else 0
    result["stopped"] = stopped[0] if stopped else None
    (out / "summary.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    (out / "summary.md").write_text(report.page(model or f"stand-in: {standin}", result), encoding="utf-8", newline="\n")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    who = ap.add_mutually_exclusive_group(required=True)
    who.add_argument("--model", choices=list(chat.MODELS))
    who.add_argument("--standin", choices=list(chat.POLICIES))
    ap.add_argument("--cap", type=float, help="most this run may spend, in dollars; needed with --model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--try-out", action="store_true", help="only the first knowledge question, quiz, and afternoon")
    ap.add_argument("--keys", help="the owner's private keys file (NAME=value lines); its contents are never written")
    a = ap.parse_args()
    if a.model and not (a.cap and a.cap > 0):
        ap.error("--model needs --cap")
    if a.keys:
        from run import load_keys
        load_keys(a.keys)
    first = [("knowledge", "port", "B", 1), ("quiz", "port", "B", 1), ("job", "port", "B", 1)]
    result = run(a.out, a.model, a.cap, a.standin, a.workers, only=(lambda u: u in first) if a.try_out else None)
    print(report.page(a.model or f"stand-in: {a.standin}", result))
    if result["stopped"]:
        raise SystemExit("STOPPED: " + result["stopped"])


if __name__ == "__main__":
    main()
