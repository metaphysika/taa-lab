"""Frozen EXP-124 practice pages with single-turn, text-only Tinker formatting."""
from dataclasses import dataclass

from ..resource_v3 import kimi_h1
from ..t1a.design import need
from . import comparison as old

HOME = old.HOME / "open-weight-20261231"
QWEN_REV = "8472618112abcbd45acbcdc58436aff4233c23f7"
QWEN_FILES = {
    "tokenizer.json": "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42",
    "tokenizer_config.json": "316230d6a809701f4db5ea8f8fc862bc3a6f3229c937c174e674ff3ca0a64ac8",
    "generation_config.json": "303aba891d66ab63908a7b3cc9163bcb835fdf8b9f6301c73216f3f1eb3992dd",
    "chat_template.jinja": "a4aee8afcf2e0711942cf848899be66016f8d14a889ff9ede07bca099c28f715",
}
QWEN_END = (248046, 248044)
BOUNDARY = 248069
# Kimi H1 high, and Qwen3.5 with thinking on and its published generation defaults.
SETTINGS = {
    "kimi": dict(stop=[kimi_h1.END], temperature=1., top_p=1., top_k=-1),
    "qwen": dict(stop=list(QWEN_END), temperature=.6, top_p=.95, top_k=20),
}


def qwen_tokenizer():
    from tokenizers import Tokenizer, __version__
    need(__version__ == "0.23.3", "tokenizers version")
    folder = HOME / "qwen-public"
    for name, pin in QWEN_FILES.items():
        path = folder / name
        need(path.resolve(strict=True) == path and old.digest(path.read_bytes()) == pin,
             "changed Qwen metadata")
    tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
    need(tok.get_vocab_size() == 248070 and
         [tok.token_to_id(t) for t in ("<|endoftext|>", "<|im_start|>", "<|im_end|>",
                                       "<think>", "</think>")] == [248044, 248045, 248046, 248068, 248069],
         "Qwen vocabulary")
    return tok


def qwen_prompt(tok, text):
    # The one-user branch of the pinned template. Never execute model repository code.
    need(text == text.strip(), "page whitespace")
    rendered = "<|im_start|>user\n" + text + "<|im_end|>\n<|im_start|>assistant\n<think>\n"
    ids = tok.encode(rendered, add_special_tokens=False).ids
    need([x for x in ids if x >= 248044] == [248045, 248046, 248045, 248068]
         and tok.decode(ids, skip_special_tokens=False) == rendered, "Qwen format")
    return ids


def public(model, tok, tokens, stop):
    """Return only the completed public response. Never retain an unseparated stream."""
    need(model in SETTINGS and stop in ("stop", "length"), "model or stop")
    if stop == "length":
        return ""
    if model == "kimi":
        try:
            return kimi_h1.answer(tok, tokens)
        except UnicodeDecodeError:
            return ""
    if tokens.count(BOUNDARY) != 1:
        return ""
    cut = tokens.index(BOUNDARY)
    if any(t >= 248044 for t in tokens[:cut]):
        return ""
    result = tokens[cut+1:]
    if result and result[-1] in QWEN_END:
        result = result[:-1]
    if any(t >= 248044 for t in result):
        return ""
    text = tok.decode(result, skip_special_tokens=False).strip()
    if "\ufffd" in text:  # The byte-level decoder substitutes for invalid UTF-8.
        return ""
    return "" if any(s in text for s in ("<think>", "</think>", "<|", "|>")) else text


def mock_tokens(model, tok, text):
    """Exercise each real public-answer decoder without sampling."""
    if model == "kimi":
        k = kimi_h1
        tag = lambda marker, label: [marker, *tok.encode_ordinary(label), k.SEP]
        return (tag(k.CLOSE, "think") + tag(k.OPEN, "response") + tok.encode_ordinary(text)
                + tag(k.CLOSE, "response") + tag(k.CLOSE, "message") + [k.END])
    return [BOUNDARY, *tok.encode(text, add_special_tokens=False).ids, QWEN_END[0]]


@dataclass
class Inputs:
    rows: list
    tokenizers: dict
    ids: dict


def prepare():
    old.comparison_mini.sdk_guard()
    rows = old.read(old.READY / "questions.jsonl", old.BATCH)
    need(len(rows) == 184 and len({q["id"] for q in rows}) == len({q["seed"] for q in rows}) == 184
         and rows[:160] == old.read(old.pilot.ROOT / "pilot1/questions.jsonl", old.ORIGINAL),
         "wrong practice batch")
    tok = dict(kimi=kimi_h1.tokenizer(), qwen=qwen_tokenizer())
    ids = dict(kimi=[kimi_h1.prompt(tok["kimi"], q["prompt"]) for q in rows],
               qwen=[qwen_prompt(tok["qwen"], q["prompt"]) for q in rows])
    need({m: sum(map(len, inputs)) for m, inputs in ids.items()} == dict(kimi=68180, qwen=54124)
         and all(0 < len(t) <= 512 for group in ids.values() for t in group), "input length")
    return Inputs(rows, tok, ids)
