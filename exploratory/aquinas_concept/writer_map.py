"""Compile two independent maps and explicit reviewer decisions, retaining every input.

python -m exploratory.aquinas_concept.writer_map MAP1 MAP2 REVIEW OUTPUT

REVIEW is JSON with exactly strikes, settlements, general. Each strike has key,
mapper (1/2), target (incident/claim/tag), claim (1-based or null), tag (or null),
reason. Each settlement has key, incident (text or null), reason. General rows
have id, general, reason. No decision is inferred from missing review data.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from . import writer_check
from .register import dump, flat, load
from .writer_folders import HERE, entries, marked_cases


def key_text(key):
    return json.dumps(key, sort_keys=True, separators=(',', ':'))


def compile_map(groups, sections, first, second, review):
    expected = entries(groups)
    keys = [e['key'] for e in expected]
    if set(review) != {'strikes', 'settlements', 'general'} or any(not isinstance(v, list) for v in review.values()):
        raise ValueError('review needs exactly strikes, settlements, general lists')
    if any([r.get('key') for r in rows] != keys for rows in (first, second)):
        raise ValueError('both maps must cover every packet/prose entry once in order')
    # Reuse the standalone mapper checker without creating a folder.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as folder:
        p = Path(folder)
        (p / 'entries.jsonl').write_bytes(dump(expected))
        for source in ('packet', 'prose'):
            (p / f'{source}.txt').write_text(''.join(f'##### {k}\n{v}\n\n' for k, v in sections.items() if k.startswith(source+'-')), encoding='utf-8')
        for rows in (first, second):
            errors = writer_check.case_map(rows, p)
            if errors:
                raise ValueError('; '.join(errors))
    marked_cases(groups, review['general'])  # complete reviewed coverage; prose is derived
    compiled = []
    for entry, a, b in zip(expected, first, second):
        incidents, claims = [], []
        for mapper, row in enumerate((a, b), 1):
            incidents.append(dict(mapper=mapper, incident=row['incident'], strike=None))
            for number, claim in enumerate(row['claims'], 1):
                section = sections[entry['section']]
                offset = 0
                if claim['part'] is not None:
                    _, offset, end = next(p for p in writer_check.parts(section) if p[0] == claim['part'])
                    section = section[offset:end]
                places = [[offset+x for x in writer_check.unique_place(phrase, section)] for phrase in claim['words']]
                claims.append(dict(mapper=mapper, number=number, claim=claim['claim'], words=claim['words'],
                                   section=entry['section'], part=claim['part'], places=places, strike=None,
                                   tags=[dict(tag=tag, strike=None) for tag in claim['tags']]))
        compiled.append(dict(key=entry['key'], incidents=incidents, claims=claims, settlement=None))
    by_key = {key_text(r['key']): r for r in compiled}
    seen = set()
    for s in review['strikes']:
        if set(s) != {'key', 'mapper', 'target', 'claim', 'tag', 'reason'} or not writer_check.string(s['reason']) or type(s['mapper']) is not int or s['mapper'] not in (1, 2):
            raise ValueError('strike needs a known mapper, exact fields, and a reason')
        row = by_key.get(key_text(s['key']))
        if row is None:
            raise ValueError('strike has an unknown key')
        identity = key_text(s['key']), s['mapper'], s['target'], s['claim'], s['tag']
        if identity in seen:
            raise ValueError('duplicate strike')
        seen.add(identity)
        if s['target'] == 'incident' and s['claim'] is None and s['tag'] is None:
            target = next(i for i in row['incidents'] if i['mapper'] == s['mapper'])
            if target['incident'] is None:
                raise ValueError('cannot strike an absent incident')
        else:
            if type(s['claim']) is not int or s['claim'] < 1:
                raise ValueError('strike claim must be a positive integer')
            target = next((c for c in row['claims'] if c['mapper'] == s['mapper'] and c['number'] == s['claim']), None)
            if target is None:
                raise ValueError('strike has an unknown claim')
            if s['target'] == 'tag':
                target = next((t for t in target['tags'] if t['tag'] == s['tag']), None)
            elif s['target'] != 'claim' or s['tag'] is not None:
                raise ValueError('strike target must be incident, claim, or tag')
            if target is None:
                raise ValueError('strike has an unknown tag')
        target['strike'] = s['reason']
    for settlement in review['settlements']:
        if set(settlement) != {'key', 'incident', 'reason'} or not writer_check.string(settlement['reason']) or settlement['incident'] is not None and not writer_check.string(settlement['incident']):
            raise ValueError('settlement needs exact fields and a reason')
        if writer_check.no_incident_phrase(settlement['incident']):
            raise ValueError('use null for no incident')
        if settlement['incident'] is not None and len(writer_check.sentences(settlement['incident'])) != 1:
            raise ValueError('settlement incident must be one sentence')
        row = by_key.get(key_text(settlement['key']))
        if row is None or row['settlement'] is not None or any(i['incident'] is not None and i['strike'] is None for i in row['incidents']):
            raise ValueError('settle once, only when no incident remains')
        row['settlement'] = dict(incident=settlement['incident'], reason=settlement['reason'])
    for row in compiled:
        for claim in row['claims']:
            live_tags = {t['tag'] for t in claim['tags'] if t['strike'] is None}
            if claim['strike'] is None and (('U3-twin' in live_tags) != ('U4-twin' in live_tags)):
                raise ValueError('review must keep or strike U3-twin and U4-twin together on each claim')
        live = [i['incident'] for i in row['incidents'] if i['incident'] is not None and i['strike'] is None]
        if not live and row['settlement'] is None:
            raise ValueError('reviewer must settle every row without a surviving incident, with a reason')
        if row['settlement'] and row['settlement']['incident'] is not None:
            live.append(row['settlement']['incident'])
        row['surviving_incidents'] = list(dict.fromkeys(live))
        row['counted_tags'] = sorted({t['tag'] for c in row['claims'] if c['strike'] is None for t in c['tags']
                                      if t['strike'] is None and live})
    exclusion = []
    for group in groups:
        incident_rows = []
        if group['section'].startswith('astronomy-'):
            incident_rows = [dict(reader=m['reader'], entry=m['id'], incidents=[m['fact_pattern']]) for m in group['members']]
        else:
            incident_rows = [dict(reader=r['key']['reader'], entry=r['key']['entry'],
                                  incidents=r['surviving_incidents'] or ['none beyond the rule']) for r in compiled if r['key']['case'] == group['id']]
        exclusion.append(dict(id=group['id'], setting_words=group['setting_words'], entries=incident_rows))
    return dict(case_map=compiled, general=deepcopy(review['general']), exclusion=exclusion)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('first', type=Path)
    p.add_argument('second', type=Path)
    p.add_argument('review', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    try:
        from .job_a_inputs import sources
        texts, _ = sources()
        sections = {f'{s}-{i:02}': flat(t) for s in ('packet', 'prose') for i, t in enumerate(texts[s], 1)}
        data = compile_map(load(HERE / 'register_v1.jsonl'), sections, load(a.first), load(a.second), json.loads(a.review.read_bytes()))
        names = dict(case_map='case_map_v1.jsonl', general='general_v1.jsonl', exclusion='case_exclusion_v1.jsonl')
        if a.output.exists():
            raise ValueError('output must be a new directory')
        a.output.mkdir(parents=True)
        for key, name in names.items():
            (a.output / name).write_bytes(dump(data[key]))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
