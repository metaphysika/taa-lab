"""Illustration register (design 6.2): prepare reader folders, check form, merge two lists.

Standard library only. `check` also runs alone as check.py inside a reader's folder.
"""
import json
from pathlib import Path
import re
import sys

FIELDS = {'id', 'section', 'kind', 'span', 'point', 'setting_words', 'fact_pattern', 'mirrors'}
TEXTS = ('packet', 'prose', 'astronomy')
MARK = re.compile(r'(?m)^##### ([a-z]+-\d\d)\n')


def flat(text):
    return ' '.join(text.split())


def words(text):
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text.lower())


def read_sections(folder):
    """Section name -> text with single spaces, from the marked files in a reader folder."""
    result = {}
    for name in TEXTS:
        parts = MARK.split((Path(folder) / f'{name}.txt').read_text(encoding='utf-8'))
        result.update((k, flat(v)) for k, v in zip(parts[1::2], parts[2::2]))
    return result


def locate(span, section):
    span = flat(span)
    start = section.find(span)
    if not span or start < 0:
        raise ValueError('span is not in the section word for word')
    if section.find(span, start + 1) >= 0:
        raise ValueError('span occurs twice in the section; include more of the sentence')
    end = start + len(span)
    if (start and section[start - 1].isalnum()) or (end < len(section) and section[end].isalnum()):
        raise ValueError('span cuts a word')
    return start, end


def check(rows, sections):
    """Return form errors only. An empty list does not mean the reading was complete."""
    errors, seen = [], {}
    for number, row in enumerate(rows, 1):
        where = f'line {number}'
        if not isinstance(row, dict) or set(row) != FIELDS:
            errors.append(f'{where}: fields must be exactly {sorted(FIELDS)}')
            continue
        ident = row['id']
        if not isinstance(ident, str) or not ident or ident in seen:
            errors.append(f'{where}: id must be new and not empty')
            continue
        seen[ident] = row
        if row['section'] not in sections:
            errors.append(f'{where}: unknown section')
            continue
        if row['kind'] not in ('CASE', 'COMPARISON'):
            errors.append(f'{where}: kind')
        if not isinstance(row['span'], str):
            errors.append(f'{where}: span must be text')
            continue
        try:
            locate(row['span'], sections[row['section']])
        except ValueError as exc:
            errors.append(f'{where}: {exc}')
        if not isinstance(row['point'], str) or not row['point'].strip():
            errors.append(f'{where}: point')
        settings = row['setting_words']
        if (not isinstance(settings, list) or not 1 <= len(settings) <= 10
                or not all(isinstance(w, str) and words(w) == [w.lower()] for w in settings)):
            errors.append(f'{where}: setting_words must be 1 to 10 single words')
            continue
        absent = [w for w in settings if w.lower() not in words(row['span'])]
        if absent:
            errors.append(f'{where}: setting words not in the span: {absent}')
        pattern = row['fact_pattern']
        if row['kind'] == 'CASE':
            if not isinstance(pattern, str) or not pattern.strip():
                errors.append(f'{where}: a CASE needs a fact_pattern')
            else:
                used = {w.lower() for w in settings} & set(words(pattern))
                if used:
                    errors.append(f'{where}: fact_pattern uses setting words: {sorted(used)}')
        elif pattern is not None:
            errors.append(f'{where}: a COMPARISON has fact_pattern null')
    for row in seen.values():
        links = row['mirrors']
        if not isinstance(links, list) or not all(isinstance(m, str) for m in links):
            errors.append(f"{row['id']}: mirrors must be a list of ids")
        elif links and not str(row['section']).startswith('prose-'):
            errors.append(f"{row['id']}: only prose entries have mirrors")
        else:
            for m in links:
                target = seen.get(m, {}).get('section')
                if target != str(row['section']).replace('prose-', 'packet-'):
                    errors.append(f"{row['id']}: mirror {m} is not an entry of the matching packet section")
    return errors


def packet_part(section, start):
    """Which part of the article a packet span starts in."""
    marks = [(m.start(), m.group()) for m in re.finditer(
        r'(?<=\s)(Objection \d+:|On the contrary,|I answer that,|Reply to Objection \d+:)', section)]
    before = [label for place, label in marks if place <= start]
    return before[-1].rstrip(':,') if before else 'title'


def merge(lists, sections):
    """Union of both readers' lists: {reader: rows} -> merged entries. Nothing is dropped."""
    if len(lists) != 2:
        raise ValueError('two readers required')
    raw = []
    for reader, rows in sorted(lists.items()):
        errors = check(rows, sections)
        if errors:
            raise ValueError(f'{reader}: {errors}')
        for row in rows:
            raw.append((row['section'], *locate(row['span'], sections[row['section']]), reader, row))
    order = {name: i for i, name in enumerate(sections)}
    raw.sort(key=lambda r: (order[r[0]], r[1], r[2], r[3], r[4]['id']))
    merged, owner = [], {}
    for section, start, end, reader, row in raw:
        last = merged[-1] if merged else None
        if last is None or last['section'] != section or start >= last['end']:
            last = dict(section=section, start=start, end=end, kind='COMPARISON',
                        setting_words=[], readers=[], sources=[], partners=[])
            merged.append(last)
        last['end'] = max(last['end'], end)
        if row['kind'] == 'CASE':
            last['kind'] = 'CASE'
        last['setting_words'] = sorted(set(last['setting_words']) | {w.lower() for w in row['setting_words']})
        last['readers'] = sorted(set(last['readers']) | {reader})
        last['sources'].append(dict(reader=reader, **{k: row[k] for k in
                                    ('id', 'kind', 'point', 'fact_pattern')}))
        owner[reader, row['id']] = last
    counts = {}
    for entry in merged:
        counts[entry['section']] = counts.get(entry['section'], 0) + 1
        entry['id'] = f"{entry['section']}-r{counts[entry['section']]:02}"
        text = sections[entry['section']]
        entry['span'] = text[entry['start']:entry['end']]
        if entry['section'].startswith('packet-'):
            entry['part'] = packet_part(text, entry['start'])
    for _, _, _, reader, row in raw:
        for m in row['mirrors']:
            link(owner[reader, row['id']], owner[reader, m])
    spread_case(merged)
    return merged


def link(one, two):
    one['partners'] = sorted(set(one['partners']) | {two['id']})
    two['partners'] = sorted(set(two['partners']) | {one['id']})


def spread_case(merged):
    """A CASE on either side of a link makes both sides a CASE."""
    by_id = {e['id']: e for e in merged}
    todo = [e for e in merged if e['kind'] == 'CASE']
    while todo:
        for ident in todo.pop()['partners']:
            if by_id[ident]['kind'] != 'CASE':
                by_id[ident]['kind'] = 'CASE'
                todo.append(by_id[ident])


def report(merged, sections):
    result = {}
    for name, text in sections.items():
        rows = [e for e in merged if e['section'] == name]
        cases = [e for e in rows if e['kind'] == 'CASE']
        total = len(text.split())
        inside = sum(len(e['span'].split()) for e in cases)
        result[name] = dict(cases=len(cases), comparisons=len(rows) - len(cases),
                            cases_by_both=sum(len(e['readers']) == 2 for e in cases),
                            words=total, case_words=inside, case_share=round(inside / total, 3),
                            without_partner=[e['id'] for e in rows if not e['partners']
                                             and not name.startswith('astronomy')])
    return result


def prepare(folder, brief):
    """Write one reader folder from the hash-checked sources."""
    from .job_a_inputs import sources
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    texts, _ = sources()
    for name in TEXTS:
        body = ''.join(f'##### {name}-{i:02}\n{t}\n\n' for i, t in enumerate(texts[name], 1))
        (folder / f'{name}.txt').write_bytes(body.encode('utf-8'))
    (folder / 'check.py').write_bytes(Path(__file__).read_bytes())
    (folder / 'BRIEF.md').write_bytes(Path(brief).read_bytes())


def load(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'prepare':
        prepare(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 2:
        rows = load(sys.argv[1])
        problems = check(rows, read_sections(Path(__file__).resolve().parent))
        print('\n'.join(problems) or f'form passes: {len(rows)} entries')
        sys.exit(bool(problems))
    else:
        sys.exit('usage: python check.py entries.jsonl')
