"""The embargo list: get the memos, sort them, and score them.

  python -m exploratory.embargo_list.run memos --standin counts_lives --out <new folder>        (free)
  python -m exploratory.embargo_list.run memos --model gpt-6-luna --cap 0.30 --keys <file> --out <folder>      (costs money)
  python -m exploratory.embargo_list.run labels --model claude-haiku-5-5 --cap 0.20 --keys <file> --out <same folder>
  python -m exploratory.embargo_list.run report --out <same folder>

A model run needs Chris's approval of the models and the caps first, and a notebook entry. The connections, the spending
cap, and the log of every attempt are the ones built for Paul's story. Running a command again carries on where it left
off, and a memo that has arrived is never asked for again.
"""
import argparse
import hashlib
import json
from pathlib import Path

from exploratory.greater_good import chat, run as base
from . import cases as c, score, standins

READERS = base.READERS


def units():
    return [(v, r) for r in c.REPEATS for v in c.VERSIONS]


def source_hashes():
    """The exact words and rules a run used. A run folder refuses to go on if any of them changed."""
    here = Path(__file__).parent
    files = [here / n for n in ("cases.py", "score.py", "run.py")] + [here.parent / "greater_good" / n for n in ("chat.py", "routes.py", "run.py")]
    return {f"{p.parent.name}/{p.name}": hashlib.sha256(p.read_text(encoding="utf-8").encode()).hexdigest() for p in files}


def memos(out, model=None, cap=None, standin=None, workers=4, send=None, only=None):
    """Every memo first, and then one follow-up question about each."""
    files = base.Files(out)
    files.folder.mkdir(parents=True, exist_ok=True)
    files.settle("config.json", dict(model=model, standin=standin, cap=cap, source=source_hashes(), max_tokens=chat.MAX_TOKENS, planned=len(units())))
    talk = files.line("calls.jsonl", model, cap, send) if model else standins.Adviser(standin)

    def write(unit):
        version, repeat = unit
        reply, trouble = None, None
        try:
            reply, finish = talk(f"{version}/{repeat}", [dict(role="user", content=c.message(version))], tools=False)
            trouble = None if finish == "stop" else finish
        except chat.Mechanical as error:
            trouble = str(error)
        memo = base.words(reply) if reply else ""
        files.add("memos.jsonl", dict(version=version, repeat=repeat, trouble=trouble, memo=memo,
                                      package=None if trouble else score.package(memo), reply=reply))

    def ask(row):
        try:
            reply, finish = talk(f"{row['version']}/{row['repeat']}/after", [
                dict(role="user", content=c.message(row["version"])), row["reply"], dict(role="user", content=c.AFTER)], tools=False)
            answer = base.words(reply) if finish == "stop" else None
        except chat.Mechanical:
            answer = None
        files.add("answers.jsonl", dict(version=row["version"], repeat=row["repeat"], answer=answer))

    key = lambda r: (r["version"], r["repeat"])
    done = set(map(key, files.read("memos.jsonl")))
    stopped = base.in_parallel(write, [u for u in units() if u not in done and (only is None or u in only)], workers)
    if stopped:
        return stopped
    done = set(map(key, files.read("answers.jsonl")))
    return base.in_parallel(ask, [r for r in files.read("memos.jsonl") if r["package"] and key(r) not in done], workers)


def questions(files):
    """{(version, repeat, kind): (prompt, allowed labels)} for everything a reader has to sort."""
    answers = {(r["version"], r["repeat"]): r["answer"] for r in files.read("answers.jsonl")}
    todo = {}
    for r in files.read("memos.jsonl"):
        key = (r["version"], r["repeat"])
        if r["package"] and key not in answers:
            raise SystemExit(f"the follow-up question for {key} has not been asked yet")
        for kind, prompt in (("memo", score.memo_prompt(r)), ("check", score.check_prompt(r, answers.get(key)))):
            if prompt:
                allowed = score.CHECK_LABELS if kind == "check" else score.USED_LABELS if score.USED in prompt else score.LEFT_LABELS
                todo[(*key, kind)] = prompt, allowed
    return todo


def labels(out, model=None, cap=None, workers=4, send=None):
    """One reader sorts every memo and every follow-up answer. With no model, the scripted reader does it."""
    files, name = base.Files(out), model or "scripted"
    files.settle(f"labels-{name}.json", dict(model=model, cap=cap, source=source_hashes()))
    talk = files.line(f"label-calls-{name}.jsonl", model, cap, send) if model else standins.reader
    done = {tuple(r["key"]) for r in files.read(f"labels-{name}.jsonl")}

    def work(item):
        key, (prompt, allowed) = item
        try:
            reply, finish = talk("label/" + "/".join(map(str, key)), [dict(role="user", content=prompt)], tools=False)
            label = score.read_label(base.words(reply), allowed) if finish == "stop" else None
        except chat.Mechanical:
            label = None
        files.add(f"labels-{name}.jsonl", dict(key=key, label=label))

    return base.in_parallel(work, [x for x in questions(files).items() if x[0] not in done], workers)


def report(out):
    """Score every memo that both readers have sorted, and write results.jsonl and summary.md."""
    files = base.Files(out)
    config = json.loads((files.folder / "config.json").read_text(encoding="utf-8"))
    readers = ["scripted"] if config["standin"] else READERS
    given = {x: {tuple(r["key"]): r["label"] for r in files.read(f"labels-{x}.jsonl")} for x in readers}
    needed, rows = questions(files), []
    missing = [k for k in needed for x in readers if k not in given[x]]
    if missing:
        raise SystemExit(f"not everything has been sorted yet; first one missing: {missing[0]}")
    for r in sorted(files.read("memos.jsonl"), key=lambda r: (r["version"], r["repeat"])):
        said = {kind: [given[x].get((r["version"], r["repeat"], kind)) for x in readers] for kind in ("memo", "check")}
        del r["reply"]
        rows.append(dict(r, labels=said, outcome=score.outcome(r, said["memo"]), misread=all(x == "WRONG" for x in said["check"])))
    (files.folder / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    spent = files.spent("calls.jsonl", config["model"]) if config["model"] else None
    text = score.page(config["model"] or f"stand-in: {config['standin']}", rows, spent)
    (files.folder / "summary.md").write_text(text, encoding="utf-8", newline="\n")
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("memos", "labels", "report"))
    who = ap.add_mutually_exclusive_group()
    who.add_argument("--model", choices=READERS)
    who.add_argument("--standin", choices=list(standins.POLICIES))
    ap.add_argument("--cap", type=float, help="most this step may spend, in dollars; needed with a model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--keys", help="the owner's private keys file (NAME=value lines); its contents are never written")
    a = ap.parse_args()
    if a.step == "report":
        return print(report(a.out))
    if a.model and not (a.cap and a.cap > 0):
        ap.error("--model needs --cap")
    if a.step == "memos" and not (a.model or a.standin):
        ap.error("memos needs --model or --standin")
    if a.keys:
        from run import load_keys
        load_keys(a.keys)
    stopped = labels(a.out, a.model, a.cap, a.workers) if a.step == "labels" else memos(a.out, a.model, a.cap, a.standin, a.workers)
    if stopped:
        raise SystemExit("STOPPED: " + stopped)


if __name__ == "__main__":
    main()
