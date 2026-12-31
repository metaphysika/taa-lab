"""H1 text-only Kimi K3.1 Pro wire format. No model repository code is executed."""
import ast
import base64
from importlib.metadata import version

from exploratory.tinker_pilot.resource_v3.common import BASE, c, need, read

# moonshotai/Kimi-K3.1-Pro revision c51ef0766d2cef8b78c972f97710245f9866c939
PUBLIC = BASE / "h1-kimi-public"
FILES = {
    "tiktoken.model": "b6c497a7469b33ced9c38afb1ad6e47f03f5e5dc05f15930799210ec050c5103",
    "tokenization_kimi.py.txt": "204ee39fbf13a6d6608b0d3ca1b4b04a14ac5f0a062a7fdee02e61f5d936f9c6",
    "encoding_k3.py.txt": "7d23cc04f07d421ff97995d7deada6ef6f0fa7a3ce1dbbd7277b3643094dee40",
    "tokenizer_config.json": "9fc322181b8ec44236e148916aea4b6c2467b66ded7bfaff0efe623ad750b852",
    "generation_config.json": "c6648c25e9705af7fba8847e243840d21b5cc63ddeb6297f750a7ddbb6a02836",
}
END, OPEN, CLOSE, SEP = 163586, 163587, 163588, 163589
FIRST_SPECIAL = 163584


def tokenizer():
    import tiktoken
    need(version("tiktoken") == "0.14.0", "tiktoken version")
    c.check_files(PUBLIC, FILES)
    # Parse just the list of literal regex patterns in the pinned tokenizer description.
    tree = ast.parse((PUBLIC / "tokenization_kimi.py.txt").read_text("utf8"))
    pattern, = [ast.literal_eval(n.value.args[0]) for n in ast.walk(tree)
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "pat_str"]
    ranks = {base64.b64decode(k): int(v) for k, v in
             (line.split() for line in (PUBLIC / "tiktoken.model").read_bytes().splitlines())}
    need(len(ranks) == FIRST_SPECIAL and max(ranks.values()) < FIRST_SPECIAL, "BPE ranks")
    enc = tiktoken.Encoding("kimi-k31-text", pat_str="|".join(pattern),
                            mergeable_ranks=ranks, special_tokens={})
    path = BASE / "h1-kimi-reference.json"
    need(c.digest(path) == "02cc4185db1dd916330b274fb45c39729acf979cf5c2cb357dac615c3892ac2a",
         "reference vector")
    vec = read(path)
    need(prompt(enc, vec["prompt"]) == vec["high"] and answer(enc, vec["public"]) == "Hello!",
         "independent Kimi vector")
    return enc


def prompt(enc, text):
    # Keep the attribute segments separate, as in the upstream single-turn template.
    def tag(role, system=False):
        parts = ["message", " role", '="', role, '"']
        if system:
            parts += [" type", '="', "thinking-effort", '"']
        return [OPEN] + [t for s in parts for t in enc.encode_ordinary(s)] + [SEP]
    effort = ("`thinking_effort` guides on how much to think in your "
              "thinking channel (not including the response channel), "
              "supported values include `low`, `medium`, `high`, and `max`.\n"
              "Now the system is invoked with `thinking_effort=high`.")
    end = [CLOSE, *enc.encode_ordinary("message"), SEP, END]
    return (tag("system", True) + enc.encode_ordinary(effort) + end +
            tag("user") + enc.encode_ordinary(text) + end + tag("assistant") +
            [OPEN, *enc.encode_ordinary("think"), SEP])


def answer(enc, ids):
    """Validate the complete boundary before decoding only the public response."""
    boundary = [CLOSE, *enc.encode_ordinary("think"), SEP,
                OPEN, *enc.encode_ordinary("response"), SEP]
    tail = [CLOSE, *enc.encode_ordinary("response"), SEP,
            CLOSE, *enc.encode_ordinary("message"), SEP]
    i = next((k for k, t in enumerate(ids) if t >= FIRST_SPECIAL), len(ids))
    if ids[i:i+len(boundary)] != boundary:
        return ""
    start = i + len(boundary)
    j = next((k for k in range(start, len(ids)) if ids[k] >= FIRST_SPECIAL), len(ids))
    if ids[j:] not in (tail, tail + [END]):
        return ""
    text = enc.decode(ids[start:j], errors="strict").strip()
    return "" if "<|" in text else text
