"""Frozen inputs, training choices and conservative caps in nanodollars."""
import json
from importlib.metadata import distribution, version
from pathlib import Path

from ..discovery_v2.collect import sdk_guard
from ..t1a.design import BASE, TOKENIZER, digest, load_tokenizer, need, sha
from .targets import MAX

ROOT = BASE / "training-review"
BUILD = "mini-high-v1-2"
INPUTS = ROOT / BUILD / "inputs.json"
INPUT_SHA = "c67447f1ea5897abd1deda4cbfffa087520caf629292d86612efe086dce4e7c9"
TOK_SHA = "85921c25a224399bdaf0eb5da41c3856c8dd36f5fb91acc097c961e4ba5cfe9b"
# Carry through v1.1 evaluation. Chris raised this pilot's cumulative stop on 2026-12-27.
PRIOR, STOP = 6_832_952_600, 10_000_000_000
CAPS = {"trace": 70_000_000, "fit": 600_000_000}
EVALUATION, STORAGE = 600_000_000, 50_000_000
RANK, SEED, LR, TTL = 16, 517115, .0001, 604800
BATCH, STEPS = 4, 4


def sdk():
    sdk_guard()
    for package, pin in (("numpy", "2.5.5"), ("tokenizers", "0.23.3"),
                         ("transformers", "5.27.1"), ("httpx", "0.29.0")):
        need(version(package) == pin, "environment changed")
    root = Path(distribution("tinker").locate_file("tinker"))
    httpx = Path(distribution("httpx").locate_file("httpx/_client.py"))
    need(sha(httpx.read_bytes()) == "ed717b3ac00debb48d089daeb4dd7fbaf47cb5642ebc4a6e76f3a2fc6cfc0f70",
         "HTTP client changed")
    for file, pin in (
        ("lib/public_interfaces/training_client.py", "d3a9ff1a310ae55ba83f66869f443adc9e8368c3d75a31e17c00059dde82da56"),
        ("lib/public_interfaces/service_client.py", "38b10fc9b6b18edaf764a984ddc6548dd608bc962deece60e9d7a048d5533051"),
        ("_base_client.py", "240e939381baee0c2e3508f339230d743b4aa04b42eab8e4f46deb7cf1add26c"),
        ("_client.py", "c4dfe50b3124759532055eefcb7b011190c5c4f1b7ca5378d2e4f755c3aa8d1a"),
        ("lib/api_future_impl.py", "abdbd8cfc4a1161c611a245947ef4747cc5065d833e227f94a5fdf0cb010c686"),
        ("lib/session_futures_poller.py", "773422ae03d86b8e4b93a99cfa71cd5d451cdc880354ef687e02d3f3288fe265"),
        ("resources/training.py", "3b77c5a74cf99b3a472200aaf8ed30caedb25b48e60242e9a64ed07e9a1ba70a"),
    ):
        need(sha((root / file).read_bytes()) == pin, "transport changed")


def schedule(vocab):
    need(INPUTS.is_file() and not INPUTS.is_symlink() and INPUTS.resolve() == INPUTS,
         "input location")
    raw = INPUTS.read_bytes()
    need(sha(raw) == INPUT_SHA, "unreviewed input")
    packet = json.loads(raw)
    need(set(packet) == set(CAPS) and len(packet["trace"]) == 2
         and len(packet["fit"]) == STEPS * BATCH, "schedule")
    seen = set()
    for stage, rows in packet.items():
        for i, row in enumerate(rows):
            need(set(row) == {"ids", "teacher_ids"} and
                 1 < len(row["ids"]) < len(row["teacher_ids"]) <= 1024 and
                 all(type(n) is int and 0 <= n < vocab for ids in row.values() for n in ids),
                 "prefix shape")
            token = digest(row["ids"])
            need(token not in seen, "repeated student input")
            seen.add(token)
            row["seed"] = (530000 if stage == "trace" else 531000) + i
        need(bound(stage, rows) <= CAPS[stage], "stage cap")
    return packet


def tokenizer():
    sdk()
    need(digest({p.name: sha(p.read_bytes()) for p in TOKENIZER.iterdir() if p.is_file()})
         == TOK_SHA, "tokenizer changed")
    return load_tokenizer()


def load():
    tok = tokenizer()
    return tok, schedule(len(tok))


def cost(stage, job, n=MAX):
    """Assume uncached inputs. Stress teacher prefills at the higher train rate."""
    need(stage in CAPS and type(n) is int and 0 < n <= MAX, "cost inputs")
    p, t = len(job["ids"]), len(job["teacher_ids"])
    total = p * 150 + n * 500 + (t + n) * 750 + 500
    if stage == "trace":
        return total + (2 * t + 1 + n) * 750 + 2 * 500
    return total + (p + n) * 750  # one extra training position for rounding


def bound(stage, rows):
    return sum(cost(stage, row) for row in rows) + (STORAGE if stage == "fit" else 0)


def check_room(stage, spent, available):
    need(stage in CAPS and type(spent) is int and spent >= PRIOR
         and type(available) is int, "billing evidence")
    reserve = CAPS["fit"] + EVALUATION + (CAPS["trace"] if stage == "trace" else 0)
    need(spent + reserve < STOP and available >= reserve, "reserve through evaluation")
