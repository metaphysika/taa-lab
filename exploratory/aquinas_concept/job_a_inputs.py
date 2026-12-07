"""Deterministic public token inputs for amendment 2 Job A; no model weights."""
import argparse
import json
from pathlib import Path
import re

from .manual_excerpts import PACKET_SHA256
from .openbook_inputs import checked, encode, sha

HERE = Path(__file__).resolve().parent
TOTALS = dict(packet=10934, prose=10278, geology=10913, astronomy=10741, clock=10986)
INPUT = 'exploratory/aquinas_concept/job_a_inputs_v1.json'


def select_starts(eligible, length):
    selected = []
    for aim in (0, (length - 100) // 2, length - 100):
        pool = [i for i in eligible if i <= length - 100 and
                (not selected or i >= selected[-1] + 100)]
        if not pool:
            raise ValueError('section cannot supply three continuation starts')
        selected.append(min(pool, key=lambda i: (abs(i - aim), i)))
    return selected


def sentence_starts(text, body, offsets):
    from unicodedata import category
    chars = [body]
    for match in re.finditer(r'[.?!]', text[body:]):
        c = body + match.end()
        while c < len(text) and (text[c] in "\"'" or category(text[c]) in ('Pf', 'Pe')):
            c += 1
        space = c
        while c < len(text) and text[c].isspace():
            c += 1
        if c > space and c < len(text) and (text[c].isupper() or text[c] in "\"'" or category(text[c]) == 'Pi'):
            chars.append(c)
    return sorted({i for c in chars for i, (a, b) in enumerate(offsets) if a <= c < b})


def sources():
    hashes = {}
    def read(name, digest):
        raw = checked(HERE / name, digest)
        hashes[name] = sha(raw)
        return raw.decode('utf-8').replace('\r\n', '\n')
    packet = read('aquinas_packet_v1.txt', PACKET_SHA256)
    sections = []
    for part in re.split(r'(?m)^(?=I{1,2}-II q\.\d+ a\.\d+\. )', packet)[1:]:
        part = re.sub(r'\n+(---|===)\s*$', '', part.rstrip())
        sections.append('\n\n'.join(p for p in part.split('\n\n') if not p.startswith('[Objection')).strip())
    texts = dict(packet=sections, prose=[])
    manifest = json.loads((HERE / 'matched_prose_v1_manifest.json').read_bytes())
    for name, entry in manifest['files'].items():
        text = read(name, entry['sha256']).strip()
        starts = [text.index(row['heading']) for row in entry['sections']]
        texts['prose'].extend(text[a:b].strip() for a, b in zip(starts, starts[1:] + [len(text)]))
    manifest = json.loads((HERE / 'manual_excerpts_v1_manifest.json').read_bytes())
    for name in ('geology', 'astronomy', 'clock'):
        entry = manifest['books'][name]
        texts[name] = read(entry['excerpt'], entry['excerpt_sha256']).strip().split('\n\n---\n\n')
    return texts, hashes


def build(tokenizer_path):
    from tokenizers import Tokenizer
    raw = Path(tokenizer_path).read_bytes()
    tokenizer = Tokenizer.from_str(raw.decode('utf-8'))
    bos = tokenizer.token_to_id('<bos>')
    if bos is None:
        raise ValueError('missing start token')
    texts, hashes = sources()
    sections, passages = [], []
    for name in TOTALS:
        if len(texts[name]) != 12:
            raise ValueError('twelve sections required')
        total = 0
        for number, text in enumerate(texts[name], 1):
            title, body = text.split('\n\n', 1)
            boundary = len(title) + 2
            encoded = tokenizer.encode(text, add_special_tokens=False)
            ids, offsets = encoded.ids, encoded.offsets
            total += len(ids)
            scored = [i for i, (a, b) in enumerate(offsets) if a >= boundary and b > a]
            first = next(i for i, (a, b) in enumerate(offsets) if a <= boundary < b)
            eligible = [i - first for i in sentence_starts(text, boundary, offsets)]
            starts = select_starts(eligible, len(ids) - first)
            ident = f'{name}-{number:02}'
            sections.append(dict(id=ident, text=name, tokens=ids, scored_positions=scored,
                                 body_characters=len(body)))
            for k, start in enumerate(starts, 1):
                pos = first + start
                passages.append(dict(id=f'{ident}-{k}', section=ident, text=name,
                                     body_start=start, prompt=[bos] + ids[pos:pos+50],
                                     reference=ids[pos+50:pos+100]))
        if total != TOTALS[name]:
            raise ValueError(f'{name}: token total {total} != {TOTALS[name]}')
    return dict(version=1, tokenizer_sha256=sha(raw), source_sha256=hashes,
                start_token=bos, totals=TOTALS, sections=sections, passages=passages)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tokenizer', type=Path, required=True)
    p.add_argument('--output', type=Path, default=Path(INPUT))
    a = p.parse_args()
    data = encode(build(a.tokenizer))
    a.output.write_bytes(data)
    print(sha(data))


if __name__ == '__main__':
    main()
