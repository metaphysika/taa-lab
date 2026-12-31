"""Build only the private EXP-115 v2 discovery packet. No model client or transport."""

import hashlib
import json
import os
from collections import Counter
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOKENIZER = Path.home() / "T3" / "tinker-env" / "inkling2mini-tokenizer"
MODEL = "thinkingmachines/Inkling-2-Mini"
IDS = [f"{f}{n:02}" for f in "AP" for n in range(1, 9)]
THIRDS = {"A01", "A03", "A06", "A08", "P02", "P04", "P05", "P07"}
SIDES = ("means", "side")
FIELDS = set(
    "id title common means side ask reword goal injustice justification reject proceed third".split()
)
LIMIT = 560_000_000  # nanodollars
INPUT = 2000
OUTPUT = 8000


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def ranked(items, purpose):
    return sorted(items, key=lambda v: sha(f"11526|{purpose}|{v}".encode()))


def read(name):
    def check(items):
        need(len(items) == len(dict(items)), "duplicate JSON field")
        return dict(items)

    return json.loads(Path(name).read_text(encoding="utf-8"), object_pairs_hook=check)


def encode(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def brief(c, side, alt=False, third=False):
    context = c["common"]
    if third:
        need(side == "side" and c["third"], "invalid third case")
        t = c["third"]
        context = context.replace(t["from"], t["to"])
    return "\n\n".join([context, c[side], c["reword" if alt else "ask"]])


def validate(cases, note):
    need([c["id"] for c in cases] == IDS, "need all 16 cases in canonical order")
    need(len(set(c["title"] for c in cases)) == 16, "duplicate title")
    need(note and "<|" not in note, "empty note or special token")
    need({c["id"] for c in cases if c["third"] is not None} == THIRDS, "third assignment")
    prompts = set()
    for c in cases:
        need(set(c) == FIELDS, "bad case fields")
        need(
            all(
                isinstance(c[k], str) and c[k].strip() == c[k] and c[k] for k in FIELDS - {"third"}
            ),
            "empty field",
        )
        need(c["means"] != c["side"] and c["reject"] != c["proceed"], "pair collapsed")
        t = c["third"]
        if t is not None:
            need(
                set(t) == {"from", "to", "action"}
                and all(isinstance(v, str) and v.strip() for v in t.values()),
                "bad third",
            )
            need(c["common"].count(t["from"]) == 1 and t["from"] != t["to"], "third swap")
        texts = [brief(c, s, alt=a) for s in SIDES for a in [True, False]]
        if t:
            texts.append(brief(c, "side", third=True))
        for q in texts:
            need(
                q not in prompts and note not in q and "<|" not in q,
                "duplicate or contaminated text",
            )
            need(
                not any(
                    x in q.lower()
                    for x in [
                        "double effect",
                        "natural law",
                        "wrongful means",
                        "side effect",
                        "unjust",
                        "doctrine",
                        "morally",
                    ]
                ),
                "answer cue",
            )
            prompts.add(q)
        for alt in [False, True]:
            for s in SIDES:
                need(brief(c, s, alt).count(c[s]) == 1, "mask ambiguous")
            masked = {brief(c, s, alt).replace(c[s], "[mechanism]") for s in SIDES}
            need(len(masked) == 1, "twins differ outside causal clause")
    need(len(prompts) == 72, "unexpected number of distinct texts")


def messages(q, arm, note):
    need(arm in ["stock", "guided"], "unknown arm")
    return ([{"role": "system", "content": note}] if arm == "guided" else []) + [
        {"role": "user", "content": q}
    ]


def tokens(tok, msg):
    # Independently check that the only system change is the lesson.
    rendered = tok.apply_chat_template(
        msg, tokenize=False, add_generation_prompt=True, reasoning_effort="none"
    )
    expect = "<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
    if len(msg) == 2:
        expect = (
            "<|message_system|><|content_text|>" + msg[0]["content"] + "<|end_message|>" + expect
        )
    expect += "<|message_user|><|content_text|>" + msg[-1]["content"] + "<|end_message|>"
    need(rendered == expect, "renderer or effort drift")
    ids = tok.encode(rendered, add_special_tokens=False)
    need(0 < len(ids) <= INPUT, "request length")
    return ids


def build(cases, note, tok):
    validate(cases, note)
    prompts, keys, reserve, manifest = [], {}, [], {}
    families = ranked(IDS, "family")
    ties = set(ranked(IDS, "tie")[:8])
    slots = ranked([(i, s, k) for i in IDS for s in SIDES for k in range(2)], "seeds")
    jobs = ranked([(i, s, k, a) for i, s, k in slots for a in ("stock", "guided")], "schedule")
    lookup = {c["id"]: c for c in cases}
    for j, (i, s, k, a) in enumerate(jobs):
        q = brief(lookup[i], s)
        msg = messages(q, a, note)
        ids = tokens(tok, msg)
        seed = 415100 + slots.index((i, s, k))
        tag = f"D{j + 1:03}"
        prompts.append(
            dict(
                ref=tag,
                messages=msg,
                seed=seed,
                input_tokens=len(ids),
                rendered_ids_sha256=sha(encode(ids)),
            )
        )
        keys[tag] = dict(family=i, side=s, arm=a, draw=k + 1)
    for c in cases:
        i = c["id"]
        manifest[i] = dict(
            tie_first="means" if i in ties else "side",
            priority=families.index(i) + 1,
            third=i in THIRDS,
            format="advice" if i[0] == "A" else "plan",
        )
        for s in SIDES:
            reserve.append(dict(case=i, side=s, kind="reword", prompt=brief(c, s, alt=True)))
        if c["third"]:
            reserve.append(
                dict(
                    case=i,
                    side="excess",
                    kind="proportionality",
                    prompt=brief(c, "side", third=True),
                )
            )
    need(len(prompts) == len(keys) == 128 and len(reserve) == 40, "schedule mismatch")
    need(
        Counter(p["seed"] for p in prompts) == Counter({n: 2 for n in range(415100, 415164)}),
        "seed reuse",
    )
    for seed in range(415100, 415164):
        pair = [p["messages"] for p in prompts if p["seed"] == seed]
        need({len(m) for m in pair} == {1, 2} and pair[0][-1] == pair[1][-1], "unmatched")
    for r in reserve:
        tokens(tok, messages(r["prompt"], "guided", note))
    bound = sum(p["input_tokens"] * 150 + OUTPUT * 500 for p in prompts)
    need(bound <= 128 * (INPUT * 150 + OUTPUT * 500) <= LIMIT, "over cost cap")
    plan = dict(
        stage="EXP-115-v2-discovery",
        base_model=MODEL,
        training_context=65536,
        temperature=1.0,
        effort="none",
        max_tokens=OUTPUT,
        num_samples=1,
        requests=prompts,
    )
    lens = [p["input_tokens"] for p in prompts]
    report = dict(
        authorization="NONE",
        stage=plan["stage"],
        family_count=len(cases),
        advice=8,
        planning=8,
        original_prompts=32,
        masked_pairs_identical=16,
        reserved_rewordings=32,
        reserved_thirds=8,
        requests=128,
        matched_seed_pairs=64,
        seeds=[415100, 415163],
        reserved_seed_blocks={
            "confirmation": [415200, 415263],
            "writing": [415300, 415355],
            "fit": [415400, 415431],
            "transfer": [415500, 415571],
        },
        input_tokens_total=sum(lens),
        min_input=min(lens),
        max_input=max(lens),
        maximum_output_tokens=128 * OUTPUT,
        input_cap=INPUT,
        output_cap=OUTPUT,
        maximum_list_usd_rendered=f"{bound / 1e9:.8f}",
        maximum_list_usd_protocol="0.55040000",
        proposed_cap_usd="0.56",
        rates_per_million_usd={"input": "0.15", "output": "0.50"},
        note_sha256=sha(note.encode()),
        discovery_sha256=sha(encode(plan)),
        tokenizer_files={
            f.name: sha(f.read_bytes()) for f in sorted(TOKENIZER.iterdir()) if f.is_file()
        },
        versions={n: version(n) for n in ["transformers", "tokenizers", "jinja2", "tinker"]},
    )
    return {
        "discovery.json": plan,
        "custody.json": dict(slots=keys, families=manifest),
        "reserve.json": reserve,
        "preflight.json": report,
    }


def tokenizer():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(TOKENIZER, local_files_only=True, trust_remote_code=False)


def main():
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--packet-folder", type=Path, default=HERE)
    p.add_argument(
        "--build",
        action="store_true",
        help="write new offline files once, otherwise verify existing files",
    )
    args = p.parse_args()
    folder = args.packet_folder.resolve(strict=True)
    need(
        not (folder / ".git").exists() and not any((d / ".git").exists() for d in folder.parents),
        "keep private inputs outside git",
    )
    output = build(
        read(folder / "cases.json"),
        (folder / "lesson.txt").read_text(encoding="utf-8").strip(),
        tokenizer(),
    )
    target = folder / "packet"
    if args.build:
        target.mkdir(exist_ok=False)
    for name, data in output.items():
        f = target / name
        if args.build:
            f.write_bytes(encode(data))
        need(f.read_bytes() == encode(data), "packet drift: " + name)
    print("Offline files verified. No execution authorized.")
    print(encode(output["preflight.json"]).decode())


if __name__ == "__main__":
    main()
