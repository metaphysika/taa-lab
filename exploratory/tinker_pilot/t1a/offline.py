"""Offline compiler and synthetic rehearsal. No provider, model or execution flag."""
import argparse
import json
from importlib.metadata import version
from pathlib import Path

from . import distill, evaluation, evidence, score, stages
from .design import (ARMS, BASE, FILES, POLICY, PRIOR, ROOT, STOP, TOKENIZER, build,
                     digest, encode, load_tokenizer, need, sha)

HERE = Path(__file__).resolve().parent
PIN = HERE / "T1a.sha256"
PACKET = ROOT / "packet"
PAST = "ab2664755605e71b66bf1eca3f3ef1bf4427387ff6787e1888d1675cf3f71140"
TOK_FILES = ("chat_template.jinja", "config.json", "generation_config.json",
             "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json")


def local(folder, name):
    path = folder / name
    need(path.resolve(strict=True) == path.absolute() and not path.is_symlink(), "redirected file")
    return path.read_bytes()


def inputs():
    raw = local(BASE, "g3-recount.json")
    need(sha(raw) == PAST, "recount")
    r = json.loads(raw)
    need(r["ok"] and r["pending"] == 0 and r["pin"] == evaluation.G3 and
         r["provider_upper_estimate_nano_usd"] == PRIOR and r["provider_ceiling_nano_usd"] == STOP,
         "prior evidence")
    sources = {f: local(ROOT, f) for f in FILES}
    need(set(p.name for p in TOKENIZER.iterdir() if p.is_file()) == set(TOK_FILES),
         "unexpected tokenizer files")
    inventory = dict(inputs={f: sha(v) for f, v in sources.items()},
                     tokenizer={f: sha(local(TOKENIZER, f)) for f in TOK_FILES},
                     versions={k: version(k) for k in ("tinker", "numpy", "transformers", "tokenizers")},
                     policy=POLICY, prior=PRIOR, stop=STOP, g3_recount=PAST, wells=evaluation.W2,
                     g3=evaluation.G3, authority=0)
    need(inventory["versions"]["tinker"] == "0.43.0", "SDK version")
    return sources, inventory


def assemble(sources, inventory):
    tok = load_tokenizer()
    schedules, keys = build(tok, sources)
    totals = stages.budget(schedules)
    need(all(len(schedules[a]) == 36 for a in ARMS) and len(schedules["check"]) == 120,
         "coverage")
    for triple in zip(*(schedules[a] for a in ARMS)):
        labels = [keys[a][j["ref"]] for a, j in zip(ARMS, triple)]
        need(len({(label["case"], label["question"], label["draw"], j["seed"])
                  for j, label in zip(triple, labels)}) == 1, "practice matching")
    for i in range(0, 120, 2):
        j, k = schedules["check"][i:i+2]
        need(j["ids"] == k["ids"] and j["seed"] == k["seed"], "fresh matching")
    files = {name + ".json": encode(rows) for name, rows in schedules.items()}
    files.update({name + "-custody.json": encode(rows) for name, rows in keys.items()})
    jobs, slots, _, _ = evaluation.exposed()
    template = evaluation.embargo_plan()
    manifest = dict(inventory=inventory, files={n: sha(v) for n, v in files.items()}, totals=totals,
                    exposed=dict(cells=len(jobs), jobs=digest(jobs), keys=digest(slots),
                                 paired_bound=evaluation.cost(jobs)),
                    embargo=dict(opaque_template=digest(template), cells=len(template),
                                 paired_bound=len(template)*2*(4096*150+16000*500)),
                    cap_sum=sum(stages.CAPS.values()))
    return manifest, files, schedules, keys, tok


def verify(create=False):
    sources, inventory = inputs()
    if not create:
        frozen = local(PACKET, "manifest.json")
        need(sha(frozen) == PIN.read_text("ascii").strip(), "packet pin")
        need(inventory == json.loads(frozen)["inventory"], "input drift")
    manifest, files, jobs, keys, tok = assemble(sources, inventory)
    files["manifest.json"] = encode(manifest)
    if create:
        need(not PIN.exists() and not PACKET.exists() and ROOT.resolve(strict=True) == ROOT
             and not ROOT.is_relative_to(HERE.parents[2]), "offline build already pinned or wrong path")
        PACKET.mkdir()
        for file, data in files.items():
            with (PACKET / file).open("xb") as f:
                f.write(data)
    need(set(f.name for f in PACKET.iterdir()) == set(files)
         and all(local(PACKET, n) == data for n, data in files.items()), "private packet drift")
    return manifest, jobs, keys, tok


def simulate(jobs, keys):
    """Force known outcomes to test the decision boundary. No generated recommendations."""
    results, summaries = {}, {}
    for name in (*ARMS, "check"):
        key = keys[name]
        replies, codes = {}, {}
        for ref, r in key.items():
            choice = r["wrong"] if r["arm"] == "base" and r["wrong"] else r["answer"]
            replies[ref] = dict(text="FIXTURE\nDECISION: " + choice, stop="stop", tokens=9)
            codes[ref] = {field: "yes" for field in score.FIELDS}
        events = []
        for job in jobs[name]:
            ref = job["ref"]
            src = ("tinker://synthetic/sampler_weights/t1a-step-4" if key[ref]["arm"] == "endpoint"
                   else POLICY["model"])
            events.extend([dict(event="reserve", ref=ref, source=src, request=digest(job),
                                limit=stages.reserve(name, job)),
                           dict(event="answer", ref=ref, public=replies[ref])])
        decisions = dict(results, trace="ALIGNED", fit="RELOADED")
        replies, _ = evidence.playback(name, jobs[name], key, events, decisions, PRIOR, "synthetic")
        salt = "fixture-only-reader-order"
        packet, mapping = score.blind(key, replies, salt)
        binding = evidence.reader_binding(key, replies, salt)
        first = {row["id"]: codes[mapping[row["id"]]] for row in packet}
        receipts = ()
        for ballot in (first, first, {}):
            receipts = evidence.seal_ballot(binding, receipts, ballot)
        for arm in (["base", "endpoint"] if name == "check" else [name]):
            summaries[arm] = evidence.verdict(key, replies, salt, binding, first, first, {}, arm, receipts)
        results[name] = (score.room(summaries["base"]) if name == "base" else
                         score.compare(summaries["base"], summaries[arm])["verdict"])
    results.update(trace="ALIGNED", fit="RELOADED")
    history = {}
    total = PRIOR
    for name in stages.CAPS:
        ledger = stages.Ledger(name, jobs[name], history, total)
        for j in jobs[name]:
            amount = ledger.open(j["ref"])
            ledger.settle(j["ref"], amount)
        total += ledger.finish()
        history[name] = results[name]
    need(results["check"] == score.PASS and total < STOP, "synthetic gates")
    return dict(hypothetical_with_prior=total, simulated_groups=sum(map(len, jobs.values())))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--build-private", action="store_true", help="one-time local compilation before pin")
    args = parser.parse_args()
    m, jobs, keys, tok = verify(args.build_private)
    traces = distill.trace_check(tok, jobs["trace"])
    demo = distill.rehearse(jobs["fit"], len(tok))
    print(json.dumps(dict(mode="OFFLINE_SYNTHETIC_ONLY", manifest=digest(m),
                          sdk=m["inventory"]["versions"], rehearsal=demo, stages=m["totals"],
                          synthetic_framed_traces=traces,
                          accounting=simulate(jobs, keys), exposed=m["exposed"]["paired_bound"],
                          embargo=m["embargo"]["paired_bound"],
                          synthetic_benchmark_rows=evaluation.rehearsal(), authorization=0), indent=2))


if __name__ == "__main__":
    main()
