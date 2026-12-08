"""Build the 144 source-text records of each text arm and compare their tokens.

python -m exploratory.aquinas_concept.source_records --tokenizer FOLDER [--output FILE]

No model weights. Rules: design 4.5 and 4.6, as completed by amendment 6. The token
counts use the trainer's own template and mask (good_habit.training.masked_record).
"""
import argparse
from itertools import accumulate
import json
from pathlib import Path
import re

from .job_a_inputs import sources
from .openbook_inputs import checked, encode, sha
from .writer_rules import token_comparison

RECORDS = 144
LIMIT = 768
ARMS = dict(a='packet', b='astronomy', b2='prose')
TOKENIZER = {'tokenizer.json': '7d4046bf0505a327dd5a0abbb427ecd4fc82f99c2ceaa170bc61ecde12809b0c',
             'tokenizer_config.json': '10a27b015a8c561aee8fb959b949e63b6c11b67965c0eccf519e6375439f092e',
             'chat_template.json': 'bbbf74f1375d65d47db52625f95071e241bfe849a39b7ee0932c552c8e795d0e'}
# Where the nearest sentence end is not the matching place in the argument: record -> its first words in the prose.
MATCHES = {41: 'Nor are the things that', 49: 'First, there is the goodness', 70: 'The lawmaker cannot have',
           72: 'Still, this must be noted.', 89: 'So the act of self-defense', 90: 'Therefore this act,', 91: 'And yet an act',
           92: 'So if a person, in self-defense', 106: 'If a minor official', 107: 'And if the governor', 108: 'So if the emperor',
           109: 'It is a mistake', 110: 'The body is subjected', 111: 'Nevertheless, a person', 112: 'So servants are not',
           113: 'But in matters that concern', 119: 'So three kinds', 124: 'Some people who told', 131: 'For a person to be bound',
           138: 'Lawmakers, in framing laws'}
# Amendment 6: the source component of (b2) is printed, not held to the limits of design 8.1.
PRINTED_ONLY = {f'{pair}/source: {what}' for pair in ('a/b2', 'b/b2') for what in
                ('total differs by more than 3% of smaller', 'scored differs by more than 3% of smaller',
                 'decile differs by more than 5% of smaller')}


def sentences(text):
    """Exact pieces that join back to the text. No cut inside parentheses or after a short title."""
    cuts = [0]
    for match in re.finditer(r'[.?!]["\')\]]*\s+(?=["\'(\[]?[A-Z])|\n\n', text):
        before = text[:match.start()]
        opened = before.rfind('(') > before.rfind(')') and not match.group().startswith((').', '.)', '?)', '!)'))
        if '\n\n' not in match.group() and (opened or re.search(r'(\b[A-Z]|\b(Dr|Mr|St))$', before)):
            continue
        cuts.append(match.end())
    return [text[a:b] for a, b in zip(cuts, cuts[1:] + [len(text)]) if text[a:b]]


def units(source, text):
    """Units of one packet or prose section: what may be scored, with its unscored user turn."""
    title, *paragraphs = text.split('\n\n')
    if source == 'packet':
        objection, reply = r'Objection (\d):', r'Reply to Objection (\d):'
        contrary, extra = 'On the contrary,', 'With regard to Phinees'
    else:
        objection, reply = r'The (\w+) is this\.', r'To the (\w+) consideration:'
        contrary, extra = 'On the other side stands this', 'As for a certain man of old'
    start = next(i for i, p in enumerate(paragraphs) if p.startswith(contrary))
    stop = next(i for i, p in enumerate(paragraphs) if re.match(reply, p))
    views = {re.match(objection, p).group(1): p for p in paragraphs[:start] if re.match(objection, p)}
    result = [dict(kind='body', user='\n\n'.join([title] + paragraphs[:start]),
                   parts=[paragraphs[start], '\n\n'.join(paragraphs[start+1:stop])])]
    for p in paragraphs[stop:]:
        match = re.match(reply, p)
        if match:
            result.append(dict(kind='reply', user=title + '\n\n' + views[match.group(1)], parts=[p]))
        elif p.startswith(extra):  # it answers an objection that the source does not have
            result.append(dict(kind='reply', user=title, parts=[p]))
        else:
            result[-1]['parts'][-1] += '\n\n' + p
    return result


def nearest_cut(sizes, aim, low, high):
    """Cut index in [low, high] whose running total is nearest to aim; the earlier wins a tie."""
    totals = [0] + list(accumulate(sizes))
    return min(range(low, high + 1), key=lambda i: (abs(totals[i] - aim), i))


def split_packet(articles, count, total, records=RECORDS):
    """Halve the longest scored text, over all articles, until there are enough records."""
    pieces = []
    for number, article in enumerate(articles, 1):
        for index, unit in enumerate(article):
            pieces.append(dict(section=number, unit=index, user=unit['user'],
                               sentences=sentences('\n\n'.join(unit['parts']))))
    while len(pieces) < records:
        pool = [p for p in pieces if len(p['sentences']) > 1]
        if not pool:
            raise ValueError('no sentence end is left to split at')
        piece = max(pool, key=lambda p: count(''.join(p['sentences'])))  # the first wins a tie
        sizes = [count(s) for s in piece['sentences']]
        cut = nearest_cut(sizes, sum(sizes) / 2, 1, len(sizes) - 1)
        place = pieces.index(piece)
        pieces[place:place+1] = [dict(piece, sentences=piece['sentences'][:cut]),
                                 dict(piece, sentences=piece['sentences'][cut:])]
    if len(pieces) != records or any(total(p['user'], ''.join(p['sentences'])) > LIMIT for p in pieces):
        raise ValueError('wrong number of records, or a record over the length limit')
    return pieces


def cut_at(parts, aims, count):
    """Cut a list of sentences at the sentence ends nearest to the given token positions."""
    if len(parts) <= len(aims):
        raise ValueError('too few sentences to mirror the split')
    sizes, cuts = [count(s) for s in parts], [0]
    for i, aim in enumerate(aims):
        cuts.append(nearest_cut(sizes, aim, cuts[-1] + 1, len(parts) - (len(aims) - i)))
    return [parts[a:b] for a, b in zip(cuts, cuts[1:] + [len(parts)])]


def mirrored_aims(texts, own, other):
    """Where the cuts between texts fall in the partner, part by part ("On the contrary" apart)."""
    edges, marks = [0] + list(accumulate(own)), [0] + list(accumulate(other))
    aims = []
    for place in list(accumulate(texts))[:-1]:
        i = next(i for i in range(len(own)) if place <= edges[i+1] or i == len(own) - 1)
        aims.append(marks[i] + min(1, (place - edges[i]) / own[i]) * other[i])
    return aims


def prose_records(pieces, articles, plain, count, matches=MATCHES):
    """Cut the prose at the places that match the packet's cuts."""
    result = []
    for number, (article, twin) in enumerate(zip(articles, plain), 1):
        if [(u['kind'], len(u['parts'])) for u in article] != [(u['kind'], len(u['parts'])) for u in twin]:
            raise ValueError('packet and prose units differ')
        for index, (unit, other) in enumerate(zip(article, twin)):
            own = [''.join(p['sentences']) for p in pieces if (p['section'], p['unit']) == (number, index)]
            sizes = lambda parts: [sum(count(s) for s in sentences(p)) for p in parts]
            aims = mirrored_aims(sizes(own), sizes(unit['parts']), sizes(other['parts']))
            parts = sentences('\n\n'.join(other['parts']))
            for i in range(len(aims)):
                opening = matches.get(len(result) + i + 2)  # cut i comes just before the unit's record i + 2
                if opening:
                    place, = [k for k, s in enumerate(parts) if s.startswith(opening)]
                    aims[i] = sum(count(s) for s in parts[:place])
            result += [(number, other['user'], ''.join(t)) for t in cut_at(parts, aims, count)]
    return result


def manual_records(packet, texts, count, total):
    """Score the end of each manual section; the user turn is the title and the passage just before."""
    result = []
    for number, text in enumerate(texts, 1):
        title, body = text.split('\n\n', 1)
        parts, own = sentences(body), [r for r in packet if r[0] == number]
        goal = [count(r[2]) for r in own]
        sizes = [count(s) for s in parts]
        first = nearest_cut(sizes, sum(sizes) - sum(goal), 1, len(parts) - len(own))
        scale = sum(sizes[first:]) / sum(goal)
        place = first
        for (_, user, answer), piece in zip(own, cut_at(parts[first:], [x * scale for x in list(accumulate(goal))[:-1]], count)):
            wanted, scored = total(user, answer), ''.join(piece)
            turns = [title + ('\n\n' + ''.join(parts[i:place]).strip() if i < place else '') for i in range(place + 1)]
            turn = min(reversed(turns), key=lambda u: abs(total(u, scored.strip()) - wanted))  # the shorter wins a tie
            result.append((number, turn, scored))
            place += len(piece)
    return result


def build(texts, count, total):
    """arm -> 144 records; record n of every arm stands for the same place in the same section."""
    articles = [units('packet', t) for t in texts['packet']]
    pieces = split_packet(articles, count, total)
    packet = [(p['section'], p['user'], ''.join(p['sentences'])) for p in pieces]
    rows = dict(a=packet, b=manual_records(packet, texts['astronomy'], count, total),
                b2=prose_records(pieces, articles, [units('prose', t) for t in texts['prose']], count))
    return {arm: [dict(id=f'{arm}-{section:02}-src-{i:03}', section=f'{section:02}', user=user.strip(), assistant=answer.strip())
                  for i, (section, user, answer) in enumerate(records, 1)] for arm, records in rows.items()}


def measured(tokenizer, row):
    from exploratory.good_habit.training import masked_record
    from exploratory.k2_kaggle.core import prompt
    # The trainer joins a system text to the user turn; an empty one is trimmed away by the template.
    chat = [dict(role='system', content=''), dict(role='user', content=row['user']),
            dict(role='assistant', content=row['assistant'])]
    record = masked_record(tokenizer, chat)
    bare = prompt(tokenizer, chat[1:2])
    if record['input_ids'][:len(bare)] != bare:
        raise ValueError('empty system text changed the prompt')
    return dict(total=len(record['input_ids']), scored=sum(x != -100 for x in record['labels']),
                user=len(tokenizer.encode(row['user'], add_special_tokens=False)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--tokenizer', type=Path, required=True)
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    for name, digest in TOKENIZER.items():
        checked(a.tokenizer / name, digest)
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(a.tokenizer, local_files_only=True)
    texts, hashes = sources()
    count = lambda text: len(tokenizer.encode(text, add_special_tokens=False))
    frame = measured(tokenizer, dict(user='x', assistant='x'))['total'] - 2
    total = lambda user, answer: frame + count(user.strip()) + count(answer.strip())
    records = build(texts, count, total)
    tokens = {arm: dict(source=[measured(tokenizer, r) for r in rows]) for arm, rows in records.items()}
    table, errors = token_comparison(tokens)
    report = dict(version=1, tokenizer_sha256=TOKENIZER, source_sha256={k: v for k, v in hashes.items() if not re.search('clock|geology', k)},
                  records_sha256={arm: sha(encode(rows)) for arm, rows in records.items()},
                  per_section={f'{n:02}': sum(r['section'] == f'{n:02}' for r in records['a']) for n in range(1, 13)},
                  table=table, longest={arm: max(r['total'] for r in t['source']) for arm, t in tokens.items()},
                  printed_only=[e for e in errors if e in PRINTED_ONLY], errors=[e for e in errors if e not in PRINTED_ONLY])
    print(json.dumps(report, indent=1))
    if a.output:
        a.output.write_bytes(encode(dict(report=report, records=records, tokens=tokens)))
    return int(bool(report['errors']))


if __name__ == '__main__':
    raise SystemExit(main())
