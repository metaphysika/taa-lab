"""Standard-library replay of amendment 2 Job A raw rows."""
import argparse
import json
import math
from pathlib import Path

from .job_a_inputs import TOTALS
from .openbook_inputs import encode

MANUALS = ('geology', 'astronomy', 'clock')


def choose(values):
    packet = values['packet']
    distances = {n: abs(values[n]['per_token'] - packet['per_token']) for n in MANUALS}
    best = min(distances.values())
    candidates = [n for n in MANUALS if distances[n] - best < 0.02]
    chosen = min(candidates, key=lambda n: (abs(values[n]['per_character'] - packet['per_character']),
                                           MANUALS.index(n)))
    return chosen, distances


def score(inputs, rows):
    sections = {s['id']: s for s in inputs['sections']}
    passages = {s['id']: s for s in inputs['passages']}
    seen, measured, recited, errors = set(), {}, {n: 0 for n in TOTALS}, []
    counts = dict(surprise=0, continuation=0)
    continuation = {}
    surprise_valid = True  # a bad continuation row makes the report incomplete but leaves the manual choice alone
    for row in rows:
        try:
            kind, ident = row['kind'], row['id']
            key = (kind, ident)
            if key in seen:
                raise ValueError('duplicate raw row')
            seen.add(key)
            if kind == 'surprise':
                s = sections[ident]
                values = row['log_probabilities']
                if (row['positions'] != s['scored_positions'] or len(values) != len(s['scored_positions'])
                    or not values or any(type(v) not in (int, float) or not math.isfinite(v) or v > 0 for v in values)):
                    raise ValueError('invalid token log probabilities')
                total = -math.fsum(values)
                measured[ident] = dict(text=s['text'], nll=total, tokens=len(values),
                                      characters=s['body_characters'], per_token=total/len(values),
                                      per_character=total/s['body_characters'])
            elif kind == 'continuation':
                p = passages[ident]
                got = row['generated']
                if len(got) != 50 or any(type(v) is not int or v < 0 for v in got):
                    raise ValueError('fifty generated token IDs required')
                prefix = 0
                for a, b in zip(got, p['reference']):
                    if a != b:
                        break
                    prefix += 1
                continuation[ident] = dict(matched=prefix, recited=prefix >= 32)
                recited[p['text']] += prefix >= 32
                if 'matched' in row and row['matched'] != prefix:
                    raise ValueError('saved prefix disagrees')
            else:
                raise ValueError('unknown row kind')
            counts[kind] += 1
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
            errors.append(str(exc))
            if not isinstance(row, dict) or row.get('kind') != 'continuation':
                surprise_valid = False
    complete_surprise = counts['surprise'] == len(sections) and surprise_valid
    values = {}
    for name in TOTALS:
        group = [v for v in measured.values() if v['text'] == name]
        nll = math.fsum(v['nll'] for v in group)
        tokens = sum(v['tokens'] for v in group)
        characters = sum(v['characters'] for v in group)
        values[name] = dict(sections=len(group), nll=nll, tokens=tokens, characters=characters,
                            per_token=nll/tokens if tokens else None,
                            per_character=nll/characters if characters else None)
    chosen, distances = choose(values) if complete_surprise else (None, None)
    return dict(complete=complete_surprise and not errors and counts['continuation'] == len(passages),
                surprise_complete=complete_surprise, counts=counts, errors=errors,
                sections=measured, texts=values, chosen_manual=chosen, distances=distances,
                continuation=continuation, recited=recited,
                character_distances={n: abs(values[n]['per_character']-values['packet']['per_character'])
                                     for n in MANUALS} if complete_surprise else None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs', type=Path)
    p.add_argument('raw', type=Path)
    a = p.parse_args()
    print(encode(score(json.loads(a.inputs.read_bytes()), json.loads(a.raw.read_bytes())['rows'])).decode())


if __name__ == '__main__':
    main()
