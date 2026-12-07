"""Illustration register (amendment 3): prepare folders, check form, group the readers' lists.

Standard library only. The file also runs alone as check.py inside a reader's folder.
"""
import json
from pathlib import Path
import re
import sys

FIELDS = {'id', 'section', 'kind', 'span', 'point', 'stance', 'setting_words', 'fact_pattern', 'mirrors'}
TEXTS = ('packet', 'prose', 'astronomy')
MARK = re.compile(r'(?m)^##### ([a-z]+-\d\d)\n')
CLOSERS = '"\'”’)]'
OPENERS = '"\'“‘(['
PARTNER = 'partner'
# Words that name the settings in design 7.3, for the report only.
SEALED_SIDE = set('''clinic clinics pharmacy pharmacies university laboratory lab labs software computer
 help desk procurement retail shop store property nonprofit charity newsroom newspaper city town library
 libraries farm farmer cooperative insurance claims hiring staff event venue survey surveyor physician
 doctor patient medicine'''.split())
TRAINING_SIDE = set('''freight logistics shipping ship ships cargo port accounts accounting accountant
 bookkeeping ledger school schools teacher pupil'''.split())


def flat(text):
    return ' '.join(text.split())


def words(text):
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text.lower())


def read_sections(folder):
    """Section name -> text with single spaces, from the marked files in a reader folder."""
    result = {}
    for name in TEXTS:
        path = Path(folder) / f'{name}.txt'
        if path.exists():
            parts = MARK.split(path.read_text(encoding='utf-8'))
            result.update((k, flat(v)) for k, v in zip(parts[1::2], parts[2::2]))
    return result


def locate(span, section):
    """Place of a span of whole sentences. A title in capitals counts as a sentence."""
    span = flat(span)
    start = section.find(span)
    if not span or start < 0:
        raise ValueError('span is not in the section word for word')
    if section.find(span, start + 1) >= 0:
        raise ValueError('span occurs twice in the section; include the next sentence')
    end = start + len(span)
    before = section[:start].rstrip().rstrip(CLOSERS + OPENERS).rstrip()
    if before and before[-1] not in '.?!:' and not before.isupper():
        raise ValueError('span must start at the start of a sentence')
    if span.rstrip(CLOSERS)[-1:] not in ('.', '?', '!') or (end < len(section) and section[end].isalnum()):
        raise ValueError('span must end at the end of a sentence')
    return start, end


def row_errors(row, sections):
    if not isinstance(row, dict) or set(row) != FIELDS:
        return [f'fields must be exactly {sorted(FIELDS)}']
    if not all(isinstance(row[k], str) and row[k].strip() for k in ('id', 'section', 'kind', 'span', 'point')):
        return ['id, section, kind, span, and point must be text']
    if row['section'] not in sections:
        return ['unknown section']
    errors = []
    try:
        locate(row['span'], sections[row['section']])
    except ValueError as exc:
        errors.append(str(exc))
    settings = row['setting_words']
    if (not isinstance(settings, list) or not 1 <= len(settings) <= 10
            or not all(isinstance(w, str) and words(w) == [w.lower()] for w in settings)):
        return errors + ['setting_words must be 1 to 10 single words']
    absent = [w for w in settings if w.lower() not in words(row['span'])]
    if absent:
        errors.append(f'setting words not in the span: {absent}')
    if row['kind'] == 'CASE':
        pattern = row['fact_pattern']
        if row['stance'] not in ('AFFIRMED', 'REJECTED', 'NEITHER'):
            errors.append('a CASE needs a stance')
        if not isinstance(pattern, str) or not pattern.strip():
            errors.append('a CASE needs a fact_pattern')
        else:
            used = {w.lower() for w in settings} & set(words(pattern))
            if used:
                errors.append(f'fact_pattern uses setting words: {sorted(used)}')
    elif row['kind'] != 'COMPARISON':
        errors.append('kind must be CASE or COMPARISON')
    elif row['stance'] is not None or row['fact_pattern'] is not None:
        errors.append('a COMPARISON has stance and fact_pattern null')
    if not isinstance(row['mirrors'], list) or not all(isinstance(m, str) for m in row['mirrors']):
        errors.append('mirrors must be a list of ids')
    return errors


def check(rows, sections):
    """Form errors in one reader's list. An empty result does not mean the reading was complete."""
    errors, seen, places = [], {}, set()
    for number, row in enumerate(rows, 1):
        found = row_errors(row, sections)
        errors += [f'line {number}: {e}' for e in found]
        if found:
            continue
        if row['id'] in seen:
            errors.append(f'line {number}: id used twice')
        place = (row['section'], *locate(row['span'], sections[row['section']]))
        if place in places:
            errors.append(f'line {number}: same span as an earlier line')
        seen[row['id']] = row
        places.add(place)
    if errors:
        return errors
    for row in seen.values():
        for m in row['mirrors']:
            if (not row['section'].startswith('prose-') or m not in seen or
                    seen[m]['section'] != row['section'].replace('prose-', 'packet-')):
                errors.append(f"{row['id']}: mirror {m} must link a prose entry to the matching packet section")
    return errors


def check_partners(answers, asks, sections):
    errors, ids = [], set()
    if not all(isinstance(a, dict) and set(a) == {'ask', 'entry'} for a in answers):
        return ['each line needs exactly ask and entry']
    if [a['ask'] for a in answers] != [a['ask'] for a in asks]:
        return ['answer every ask once, in order']
    for answer, ask in zip(answers, asks):
        row = answer['entry']
        if row is None:
            continue
        found = row_errors(row, sections)
        if not found and (row['kind'] != 'CASE' or row['section'] != ask['find_in'] or row['mirrors']):
            found = ['entry must be a CASE in the find_in section with mirrors []']
        if not found and row['id'] in ids:
            found = ['id used twice']
        errors += [f"{ask['ask']}: {e}" for e in found]
        if not found:
            ids.add(row['id'])
    return errors


def packet_part(section, start):
    """Which part of the article a packet span starts in."""
    marks = [(m.start(), m.group()) for m in re.finditer(
        r'(?<=\s)(Objection \d+:|On the contrary,|I answer that,|Reply to Objection \d+:)', section)]
    before = [label for place, label in marks if place <= start]
    return before[-1].rstrip(':,') if before else 'title'


def group(members, links, sections):
    """Group overlapping members. Every member is kept whole; links never change a kind."""
    order = {name: i for i, name in enumerate(sections)}
    groups, owner, counts = [], {}, {}
    for m in sorted(members, key=lambda m: (order[m['section']], m['start'], m['end'], m['reader'], m['id'])):
        last = groups[-1] if groups else None
        if last is None or last['section'] != m['section'] or m['start'] >= last['end']:
            counts[m['section']] = counts.get(m['section'], 0) + 1
            last = dict(id=f"{m['section']}-r{counts[m['section']]:02}", section=m['section'],
                        start=m['start'], end=m['end'], members=[])
            groups.append(last)
        last['end'] = max(last['end'], m['end'])
        last['members'].append(m)
        owner[m['reader'], m['id']] = last
    for g in groups:
        cases = [m for m in g['members'] if m['kind'] == 'CASE']
        g.update(span=sections[g['section']][g['start']:g['end']], kind='CASE' if cases else 'COMPARISON',
                 readers=sorted({m['reader'] for m in g['members']}),
                 case_readers=sorted({m['reader'] for m in cases}),
                 setting_words=sorted({w.lower() for m in cases or g['members'] for w in m['setting_words']}),
                 affirmed=any(m['stance'] == 'AFFIRMED' for m in cases), partners=set())
    for one, two in links:
        owner[one]['partners'].add(owner[two]['id'])
        owner[two]['partners'].add(owner[one]['id'])
    for g in groups:
        g['partners'] = sorted(g['partners'])
    return groups


def place(reader, row, sections):
    start, end = locate(row['span'], sections[row['section']])
    part = packet_part(sections[row['section']], start) if row['section'].startswith('packet-') else None
    return dict(row, reader=reader, start=start, end=end, part=part)


def first_merge(lists, sections):
    """Both first readers' lists -> (members, links, groups)."""
    if len(lists) != 2 or PARTNER in lists:
        raise ValueError('exactly two first readers required')
    members, links = [], []
    for reader, rows in sorted(lists.items()):
        errors = check(rows, sections)
        if errors:
            raise ValueError(f'{reader}: {errors}')
        members += [place(reader, row, sections) for row in rows]
        links += [((reader, row['id']), (reader, m)) for row in rows for m in row['mirrors']]
    return members, links, group(members, links, sections)


def make_asks(groups):
    """Packet and prose case groups with no case partner."""
    kind = {g['id']: g['kind'] for g in groups}
    swap = {'packet': 'prose', 'prose': 'packet'}
    return [dict(ask=g['id'], section=g['section'], words=g['span'],
                 find_in=swap[g['section'][:-3]] + g['section'][-3:])
            for g in groups if g['kind'] == 'CASE' and g['section'][:-3] in swap
            and not any(kind[p] == 'CASE' for p in g['partners'])]


def final_merge(lists, answers, sections):
    """Add the partner reader's answers, which name first-merge group ids, and group again."""
    members, links, groups = first_merge(lists, sections)
    errors = check_partners(answers, make_asks(groups), sections)
    if errors:
        raise ValueError(f'partners: {errors}')
    first = {g['id']: g for g in groups}
    for answer in answers:
        if answer['entry'] is not None:
            members.append(dict(place(PARTNER, answer['entry'], sections), ask=answer['ask']))
            links += [((PARTNER, answer['entry']['id']), (m['reader'], m['id']))
                      for m in first[answer['ask']]['members'] if m['kind'] == 'CASE']
    return group(members, links, sections)


def report(groups, sections):
    by_section = {}
    for name, text in sections.items():
        rows = [g for g in groups if g['section'] == name]
        cases = [g for g in rows if g['kind'] == 'CASE']
        others = [g for g in rows if g['kind'] != 'CASE']
        total, inside = len(text.split()), sum(len(g['span'].split()) for g in cases)
        by_section[name] = dict(
            cases=len(cases), cases_by_both=sum(len(set(g['case_readers']) - {PARTNER}) == 2 for g in cases),
            cases_from_partner_only=sum(g['case_readers'] == [PARTNER] for g in cases),
            comparisons=len(others), comparisons_by_both=sum(len(g['readers']) == 2 for g in others),
            words=total, case_words=inside, over_half=2 * inside > total)
    used = {w for g in groups if g['kind'] == 'CASE' for w in g['setting_words']}
    return dict(sections=by_section, sealed_side_words=sorted(used & SEALED_SIDE),
                training_side_words=sorted(used & TRAINING_SIDE),
                cases_without_partner=[a['ask'] for a in make_asks(groups)])


def prepare(folder, brief):
    """Write one first-reader folder from the hash-checked sources."""
    from .job_a_inputs import sources
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    texts, _ = sources()
    for name in TEXTS:
        body = ''.join(f'##### {name}-{i:02}\n{t}\n\n' for i, t in enumerate(texts[name], 1))
        (folder / f'{name}.txt').write_bytes(body.encode('utf-8'))
    (folder / 'check.py').write_bytes(Path(__file__).read_bytes())
    (folder / 'BRIEF.md').write_bytes(Path(brief).read_bytes())


def dump(rows):
    return ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows).encode('utf-8')


def load(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def main(args):
    if len(args) == 3 and args[0] == 'prepare':
        prepare(args[1], args[2])
        return 0
    if len(args) != 1:
        print('usage: python check.py entries.jsonl')
        return 2
    here = Path(__file__).resolve().parent
    rows, sections = load(args[0]), read_sections(here)
    if (here / 'asks.jsonl').exists():
        problems = check_partners(rows, load(here / 'asks.jsonl'), sections)
    else:
        problems = check(rows, sections)
    print('\n'.join(problems) or f'form passes: {len(rows)} lines')
    return int(bool(problems))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
