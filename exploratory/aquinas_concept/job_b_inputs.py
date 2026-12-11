"""Turn Job B's final items and the held-out records into committed token lists. Offline; no model weights.

python -m exploratory.aquinas_concept.job_b_inputs build WORK ITEMS DRAW --tokenizer FOLDER
python -m exploratory.aquinas_concept.job_b_inputs score RAW ITEMS --binding SHA256

WORK holds accepted/ (the finished text), ITEMS holds recall-packet, recall-prose, recall-astronomy, apply, and
probe as JSON Lines files, and DRAW is the matching table's report.json, whose input hashes and held-out draw are final.
"""
import argparse
import json
from pathlib import Path
import re

from . import job_b_score as B
from .matching_table import texts
from .openbook_inputs import checked, encode, sha
from .register import load

INPUT = 'exploratory/aquinas_concept/job_b_inputs_v1.json'
NAMES = ('recall-packet', 'recall-prose', 'recall-astronomy', 'apply', 'probe')


def read_items(folder):
    rows = {n: load(folder / f'{n}.jsonl') for n in NAMES}
    return dict(recall={s: rows[f'recall-{s}'] for s in B.SOURCES.values()}, apply=rows['apply'], probe=rows['probe'])


def item_hashes(folder):
    return {n: sha((folder / f'{n}.jsonl').read_bytes()) for n in NAMES}


def left_out(row):
    """Places in the answer that are not part of the surprise check: quoted words and citation labels."""
    quotes = [tuple(q['answer_place']) for q in row['quote_places']]
    return quotes, [(m.start(), m.end()) for label in row['labels'] for m in re.finditer(re.escape(label), row['answer'])]


def held_record(tokenizer, row):
    """Token list as the trainer makes it. Positions count from the first token after the start token."""
    from exploratory.good_habit.training import masked_record
    record = masked_record(tokenizer, [dict(role='system', content=''), dict(role='user', content=row['question']),
                                       dict(role='assistant', content=row['answer'])])
    coded = tokenizer(row['answer'], add_special_tokens=False, return_offsets_mapping=True)
    start = next(i for i, x in enumerate(record['labels']) if x != -100)
    ids = record['input_ids']
    if ids[start:start + len(coded['input_ids'])] != coded['input_ids'] or ids[0] != tokenizer.bos_token_id:
        raise ValueError('answer tokens do not match: ' + row['id'])
    quotes, labels = left_out(row)
    over = lambda place, spans: any(place[0] < b and a < place[1] for a, b in spans)
    out = dict(scored=[], labels=[], quoted=[])
    for i, place in enumerate(coded['offset_mapping'], start - 1):
        out['quoted' if over(place, quotes) else 'labels' if over(place, labels) else 'scored'].append(i)
    return dict(id=row['id'], tokens=ids[1:], **out)


def build(rows, items, draw, tokenizer):
    from exploratory.k2_kaggle.core import prompt
    by_id = {r['id']: r for arm in rows.values() for r in arm}
    return dict(version=1, start_token=tokenizer.bos_token_id,
                prompts=[dict(id=p['id'], kind=p['kind'], tokens=prompt(tokenizer, [dict(role='user', content=p['user'])])) for p in B.prompts(items)],
                held=[dict(held_record(tokenizer, by_id[i]), arm=arm) for arm in B.SOURCES for i in draw['held'][arm]])


def loosely_readable(inputs, replies):
    """Printed only, and decides nothing: invalid replies that a kinder reading could place, such as "FINAL: (B)"."""
    out = {}
    for p in inputs['prompts']:
        reply, group = replies[p['id']], p['id'].rsplit('-', 2)[0] if p['kind'] == 'recall' else p['kind']
        if B.read(reply, p['kind']) is None:
            lines = reply['raw'].strip().splitlines() or ['']
            found = re.search(r'FINAL\W*(' + '|'.join(B.ANSWERS[p['kind']]) + r')\W*$', lines[-1], re.I)
            count = out.setdefault(group, dict(invalid=0, loosely_readable=0))
            count['invalid'] += 1
            count['loosely_readable'] += bool(found)
    return out


def score(inputs, items, raw, binding_sha256):
    """Offline, from the raw rows that the job saved. The binding is the approved one's, so no other run can be scored."""
    if raw['binding_sha256'] != binding_sha256:
        raise ValueError('these rows come from another run')
    replies = {r['id']: r for r in raw['rows'] if r['kind'] == 'reply'}
    values = {r['id']: dict(zip(r['positions'], r['log_probabilities'])) for r in raw['rows'] if r['kind'] == 'surprise'}
    if len(replies) + len(values) != len(raw['rows']) or raw['status'] != 'complete':
        raise ValueError('the job is incomplete, or a row is there twice')
    if set(replies) != {p['id'] for p in inputs['prompts']} or set(values) != {h['id'] for h in inputs['held']}:
        raise ValueError('rows do not match the inputs')
    held = {arm: {h['id']: dict(scored=h['scored'], labels=h['labels']) for h in inputs['held'] if h['arm'] == arm} for arm in B.SOURCES}
    return dict(B.report(items, replies, held, values), binding_sha256=binding_sha256, invalid_replies_printed_only=loosely_readable(inputs, replies))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='mode', required=True)
    b = sub.add_parser('build')
    b.add_argument('work', type=Path)
    b.add_argument('items', type=Path)
    b.add_argument('draw', type=Path)
    b.add_argument('--tokenizer', type=Path, required=True)
    s = sub.add_parser('score')
    s.add_argument('raw', type=Path)
    s.add_argument('items', type=Path)
    s.add_argument('--binding', required=True, help='SHA-256 of the approved binding')
    a = p.parse_args()
    target = Path(__file__).with_name(Path(INPUT).name)
    if a.mode == 'score':
        inputs = json.loads(target.read_bytes())
        if inputs['items_sha256'] != item_hashes(a.items):
            raise ValueError('these are not the items that were asked')
        print(encode(score(inputs, read_items(a.items), json.loads(a.raw.read_bytes()), a.binding)).decode())
        return
    from transformers import AutoTokenizer
    from .source_records import TOKENIZER
    for name, digest in TOKENIZER.items():
        checked(a.tokenizer / name, digest)
    table = json.loads(a.draw.read_bytes())
    rows, hashes = texts(a.work)
    if any(table['inputs_sha256'][n] != h for n, h in hashes.items()):
        raise ValueError('the text changed after the held-out draw')
    data = dict(build(rows, read_items(a.items), table['draw'], AutoTokenizer.from_pretrained(a.tokenizer, local_files_only=True)),
                tokenizer_sha256=TOKENIZER['tokenizer.json'], items_sha256=item_hashes(a.items), draw_sha256=sha(a.draw.read_bytes()))
    target.write_bytes(encode(data))
    print(sha(encode(data)), len(data['prompts']), 'prompts', len(data['held']), 'held-out records')


if __name__ == '__main__':
    main()
