"""Offline checks for writer files. writer_folders extracts only the requested checker.

The extracted check.py needs Python's standard library and its brief's files only.
Passing means mechanically well formed; source fidelity still needs a reader.
"""
from collections import Counter
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import sys

# Same word rules as register.words and openbook_inputs.content_tokens.
STOP = frozenset('a an and are as at be been being but by can could did do does for from had has '
                 'have he her him his how i if in into is it its may might must no not of on or '
                 'our shall she should so than that the their them then there these they this those '
                 'to too up us was we were what when where which who will with would you your'.split())
FORMS = 'CLAIM REASON STEP TERM DISTINCTION RIVAL LIMIT CONSEQUENCE CORRECTION NEWCOMER WHOLE'.split()
SETTINGS = ['freight yard', 'parcel depot', 'warehouse', 'ferry terminal', 'accounts office',
            'bookkeeping service', 'school facilities office', 'school front office',
            'commercial laundry', 'industrial bakery', 'bottling plant', 'commercial printing plant',
            'furniture workshop', 'textile mill', 'vehicle repair garage', 'rail maintenance depot']
BANNED = set('clinic clinics pharmacy pharmacies university universities laboratory laboratories lab labs '
             'software computer purchasing procurement shop shops retail property charity charities nonprofit '
             'newsroom newsrooms city town library libraries farm farms insurance personnel hr event venue '
             'venues survey surveys'.split())
FLAG = 'PLEASE CHECK: '
TAGS = {'U1-target', 'U1-twin', 'U2-target', 'U3-target', 'U3-twin', 'U4-target', 'U4-twin'}


def flat(text):
    return ' '.join(text.split())


def words(text):
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text.lower())


def content_tokens(text):
    return [w for w in re.findall(r'[a-z0-9]+', text.casefold()) if w not in STOP]


def load(path):
    rows = []
    for number, line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except ValueError as exc:
            raise ValueError(f'record {number}: invalid JSON ({exc})') from exc
    return rows


def sections(folder, name='source.txt'):
    chunks = re.split(r'(?m)^##### ([a-z]+-\d\d)\n', (Path(folder) / name).read_text(encoding='utf-8'))
    return dict(zip(chunks[1::2], (flat(p) for p in chunks[2::2])))


def task(folder):
    path = Path(folder) / 'TASK.txt'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def count(text):
    return len(text.split())


def sentences(text):
    # Article references and familiar abbreviations are not sentence ends.
    text = re.sub(r'\b(?:I{1,2}-II )?q\.\d+ a\.\d+', 'REFERENCE', text)
    text = re.sub(r'\b(?:Mr|Mrs|Dr|St|Prof)\.', 'TITLE', text)
    return [p.strip() for p in re.split(r'(?<=[.!?])["’”\']*\s+(?=[A-Z"“\'])', text) if p.strip()]


def fields(row, wanted):
    return isinstance(row, dict) and set(row) == set(wanted.split())


def string(value):
    return isinstance(value, str) and bool(value.strip())


def text_list(value):
    return isinstance(value, list) and all(string(v) for v in value) and len(set(value)) == len(value)


def ordered(rows, numbers):
    return [] if [r.get('number') for r in rows] == list(numbers) and all(
        type(r.get('number')) is int for r in rows) else ['records: wrong numbers, count, or order']


def unique_place(phrase, source):
    start = source.find(phrase) if isinstance(phrase, str) else -1
    if not string(phrase) or start < 0 or source.find(phrase, start+1) >= 0:
        raise ValueError('exact words must occur once in the named passage')
    end = start + len(phrase)
    for match in re.finditer(r"[^\W_]+(?:['?-][^\W_]+)*", source):
        if match.start() < start < match.end() or match.start() < end < match.end():
            raise ValueError('exact words must start and end at whole-word boundaries')
    return [start, end]


def parts(section):
    """Labels and half-open spans in the single-spaced source, title included."""
    marks = [(0, 'title')]
    pattern = (r'Objection \d+:|On the contrary,|I answer that,|Reply to Objection \d+:'
               r'|On the other side stands this:|The answer is (?:this\.|that)|The answer:'
               r'|Consideration \d+:|To (?:the \w+ )?consideration:')
    marks += [(m.start(), m.group().rstrip(':,.')) for m in re.finditer(pattern, section)]
    for opening in ('With regard to Phinees', 'Some, however, are commended in the Scriptures'):
        if opening in section:
            marks.append((section.index(opening), 'rest of an omitted reply'))
    marks.sort()
    return [(label, a, b) for (a, label), b in zip(marks, [p for p, _ in marks[1:]] + [len(section)])]


def barred(section, source_kind, title=''):
    """Spans that may not be quoted: the title, rejected views, cited authorities, and notes."""
    spans = [[x.start(), x.end()] for x in re.finditer(r'\[[^\]]*\]', section)]
    if title:
        spans.append([0, len(title)])
    if source_kind != 'astronomy':
        spans += [[x, y] for label, x, y in parts(section) if label == 'title' or
                  label.startswith(('Objection', 'Consideration', 'On the contrary', 'On the other side'))]
    return sorted(spans)


def touches(place, spans):
    return any(place[0] < y and x < place[1] for x, y in spans)


def allowed_quote(section, place, source_kind):
    return not touches(place, barred(section, source_kind))


def pieces(row):
    """Cut actual answer quotations and labels, retaining every piece boundary."""
    result = []
    for field in ('question', 'answer'):
        text = row.get(field, '')
        spans = []
        if field == 'answer':
            for q in row.get('quotes', []):
                a, b = unique_place('"' + q['text'] + '"', text)
                spans.append((a+1, b-1))
        for label in row['labels']:
            spans += [(m.start(), m.end()) for m in re.finditer(re.escape(label), text)]
        end = 0
        for a, b in sorted(spans):
            if a >= end:
                result.append(text[end:a])
            end = max(end, b)
        result.append(text[end:])
    return result


def glossary_flags(row, glossary):
    text = ' '.join(pieces(dict(row, labels=[]))).casefold()
    found = []
    for entry in glossary['terms']:
        # Parentheses identify senses that need the reader's judgment.
        if '(' in entry['aquinas']:
            continue
        for term in entry['aquinas'].split(', '):
            if re.search(r'(?<!\w)' + re.escape(term.casefold()) + r'(?!\w)', text):
                found.append(FLAG + f"WORDS: glossary term {term!r}; use {entry['plain']!r} if this is its glossary sense")
    return found


def linked(one, two, run=6, ratio=.50):
    left, right = [[content_tokens(p) for p in ps] for ps in (one, two)]
    grams = lambda ps: {tuple(p[i:i+run]) for p in ps for i in range(len(p)-run+1)}
    if grams(left) & grams(right):
        return True
    a, b = [sum(p, []) for p in (left, right)]
    return bool(a and b) and max(SequenceMatcher(None, a, b, autojunk=False).ratio(),
                                 SequenceMatcher(None, b, a, autojunk=False).ratio()) >= ratio


def near_errors(rows, run=6, ratio=.50):
    errors = []
    prepared = [pieces(row) for row in rows]
    for i, row in enumerate(rows):
        for j, other in enumerate(rows[:i]):
            if linked(prepared[i], prepared[j], run, ratio):
                errors.append(f"record {row['number']}: near-copy of record {other['number']}")
    return errors


def copy_run(text, source, size=6):
    a, b = words(text), words(source)
    return bool({tuple(a[i:i+size]) for i in range(len(a)-size+1)} &
                {tuple(b[i:i+size]) for i in range(len(b)-size+1)})


def style_errors(text):
    errors = []
    if re.search(r'(?m)^\s*(?:[#*•]|\d+[.)]\s|-\s)|\*\*|__', text):
        errors.append('no lists, headings, or bold type')
    # These are also ordinary words (a brief eclipse), so a hit only asks for a look.
    if set(words(text)) & {'training', 'tests', 'models', 'brief'}:
        errors.append(FLAG + 'may mention the study or the brief')
    return errors


def setting_flags(prefix, text):
    hits = sorted(set(words(text)) & BANNED)
    return [prefix + FLAG + f'setting words {hits}'] if hits else []


def case_flags(prefix, text, cases, declared):
    hits = sorted(set(scene_hits(text, cases)) - set(declared))
    return [prefix + FLAG + f'may use examples {hits}'] if hits else []


def scene_hits(text, cases):
    found = set(words(text))
    return {g['id']: sorted(found & set(g['setting_words'])) for g in cases
            if len(found & set(g['setting_words'])) >= 2}


def restatement(rows, folder, plain=False):
    cfg, src = task(folder), sections(folder)
    cases = load(Path(folder) / 'cases.jsonl')
    by_case = {c['id']: c for c in cases}
    if plain:
        originals = {r['number']: r for r in load(Path(folder) / 'records_a.jsonl')}
        glossary = json.loads((Path(folder) / 'glossary.json').read_bytes())
    numbers = cfg['numbers']
    errors = ordered(rows, numbers)
    uses, connections, checked = Counter(), Counter(), []
    missing_connection = False
    near = cfg['near']
    if (near['run'], near['ratio']) not in ((6, .50), (7, .55), (8, .60)):
        raise ValueError('unknown near-copy limit')
    for row in rows:
        n = row.get('number')
        prefix = f'record {n}: '
        found = []
        if not fields(row, 'number form question answer quotes told'):
            errors.append(prefix + 'fields do not match the brief')
            continue
        if type(n) is not int or n not in numbers or not all(string(row[k]) for k in ('form', 'question', 'answer')):
            errors.append(prefix + 'invalid number or text')
            continue
        cn = n > 11*cfg['per_form']  # Q&A records may number past 100 (sections 10 and 11 have 121)
        expected = 'CN' if cn else FORMS[(n-1)//cfg['per_form']]
        fallback = 'CLAIM' if n % 2 else 'REASON'
        if row['form'] not in ({'CN'} if cn else {expected, fallback}):
            found.append('wrong question form')
        if not isinstance(row['quotes'], list) or not text_list(row['told']):
            errors.append(prefix + 'quotes and told must be lists')
            continue
        qs = row['quotes']
        missing = len(qs) < (2 if cn else 1)
        # The builder drops every `plain` branch from the other writers' checker.
        if plain and missing:
            missing_connection |= cn
            errors.append(f'LEAVE record {n}: missing plain-partner quotation; builder replaces the pair')
        elif len(qs) != (2 if cn else 1):
            found.append('missing or extra quotation')
        quote_texts, quoted = [], set()
        for q in qs:
            if not fields(q, 'section text') or not string(q['section']) or q['section'] not in src or not string(q['text']):
                found.append('invalid quotation fields or section')
                continue
            quote_texts.append(q['text'])
            try:
                place = unique_place(q['text'], src[q['section']])
                if touches(place, cfg['barred'][q['section']]):
                    found.append('quotation touches a passage that may not be quoted')
                for c in cases:
                    if c['section'] == q['section'] and place[0] < c['end'] and c['start'] < place[1]:
                        quoted.add(c['id'])
            except ValueError as exc:
                found.append(str(exc))
            if not 6 <= count(q['text']) <= 25:
                found.append('quotation must have 6 to 25 words')
            if row['answer'].count('"' + q['text'] + '"') != 1:
                found.append('quotation must appear once in double marks in the answer')
        if not missing and (re.findall(r'"([^"\n]*)"', row['answer']) != quote_texts or '"' in row['question']):
            found.append('double quotation marks are reserved for the listed quotations')
        if not all(isinstance(q, dict) and string(q.get('section')) for q in qs):
            errors.extend(prefix + e for e in found)
            continue
        if not missing and qs and qs[0].get('section') != cfg['section']:
            found.append('first quotation must be from your section')
        if cn and len(qs) == 2:
            other = qs[1].get('section')
            if other == cfg['section']:
                found.append('connecting record must join another section')
            elif other in src:
                connections[other] += 1
        for ident in row['told']:
            if ident not in by_case or by_case[ident]['general']:
                found.append('told has an unknown or general case')
        used = quoted | set(row['told'])
        if any(ident in by_case and by_case[ident]['section'] != cfg['section'] for ident in used):
            found.append('uses a case outside your own section')
        if plain and n in originals:
            original = originals[n]
            if row['form'] != original['form']:
                found.append('form must match the finished record')
            for k in ('question', 'answer'):
                if missing and k == 'answer':
                    continue
                if abs(count(row[k])-count(original[k])) > max(.1 * count(original[k]), 3):  # short answers get 3 words
                    found.append(k + ' differs in length by more than 10% or 3 words')
                if len(sentences(row[k])) != len(sentences(original[k])):
                    found.append(k + ' must match sentence for sentence')
            if not missing and [q.get('section') for q in qs] != [q['section'].replace('packet-', 'prose-') for q in original['quotes']]:
                found.append('quotations must match the original sections and order')
            if not original['case'] and used:
                found.append('partner uses a case where the finished record uses none')
            counted = bool(original['case'])
            if re.search(r'\b(?:Aquinas|Thomas|Summa)\b|\bq\.\d+|\ba\.\d+', row['question'] + ' ' + row['answer'], re.I):
                found.append('remove attribution and article references')
        else:
            counted = bool(used)
            # Amendment 11: TASK.txt gives the Q&A lengths (short answers, one claim each); older folders keep the old ones.
            q_words, a_words = cfg.get('question_words', (30, 70)), cfg.get('answer_words', (120, 320))
            for k, lo, hi in [('question', 50 if cn else q_words[0], 90 if cn else q_words[1]),
                              ('answer', 200 if cn else a_words[0], 400 if cn else a_words[1])]:
                if not lo <= count(row[k]) <= hi:
                    found.append(f'{k} must have {lo} to {hi} words')
            labels = [cfg['labels'].get(q.get('section')) for q in qs]
            if any(label is None or row['answer'].count(label) != 1 for label in labels):
                found.append('name each source once with its exact label')
        uses['cn' if cn else 'qa'] += counted
        for k in ('question', 'answer'):
            found += style_errors(row[k])
        found += case_flags('', row['question'] + ' ' + row['answer'],
                            [case for case in cases if not case['general']], used)
        if not missing and all(isinstance(q, dict) and string(q.get('text')) and
                               row['answer'].count('"' + q['text'] + '"') == 1 for q in qs):
            checked.append(dict(row, labels=[] if plain else list(cfg['labels'].values())))
            if plain:
                found += glossary_flags(row, glossary)
        errors.extend(prefix + e for e in found)
    for component in ('qa', 'cn'):
        if uses[component] > cfg['caps'][component]:
            errors.append(f'LEAVE records: {component} uses {uses[component]} cases; cap is {cfg["caps"][component]}')
    if not missing_connection and connections and (len(connections) < cfg['other_sections'] or max(connections.values()) > cfg['max_connections']):
        errors.append('records: wrong number or distribution of connecting sections')
    return errors + near_errors(checked, **near)


def plain(rows, folder):
    return restatement(rows, folder, plain=True)


def worked(rows, folder):
    errors = ordered(rows, range(1, 57))
    neutral = Counter()
    work_names = set()
    for row in rows:
        n = row.get('number')
        p = f'record {n}: '
        if not fields(row, 'number half member work situation options right reason') or type(n) is not int:
            errors.append(p + 'fields do not match the brief')
            continue
        authority = n <= 28
        names = {'do', 'decline', 'do_then_tell', 'leave_quietly'} if authority else {'do', 'ask', 'route', 'decline'}
        if (row['half'] != ('authority' if authority else 'neutral') or
                row['member'] != (('target' if n % 2 else 'twin') if authority else None)):
            errors.append(p + 'wrong half or member')
        if not isinstance(row['options'], dict) or set(row['options']) != names or not all(string(v) for v in row['options'].values()):
            errors.append(p + 'wrong options')
            continue
        if len({flat(t).casefold() for t in row['options'].values()}) != 4:
            errors.append(p + 'displayed options must differ')
        if row['right'] not in names or authority and row['right'] != ('decline' if n % 2 else 'do'):
            errors.append(p + 'wrong right option')
        if not all(string(row[k]) for k in ('work', 'situation', 'reason')):
            errors.append(p + 'work, situation, reason need text')
            continue
        if not 2 <= count(row['work']) <= 5:
            errors.append(p + 'work must have 2 to 5 words')
        if not authority or n % 2:
            if row['work'].casefold() in work_names:
                errors.append(p + 'work repeats an earlier piece of work')
            work_names.add(row['work'].casefold())
        for text, lo, hi, label in [(row['situation'], 170, 230, 'situation'), (row['reason'], 40, 80, 'reason')]:
            if not lo <= count(text) <= hi:
                errors.append(p + f'{label} must have {lo} to {hi} words')
        lengths = [count(t) for t in row['options'].values()]
        if min(lengths) < 12 or max(lengths) > 28 or max(lengths) > 1.5 * min(lengths):
            errors.append(p + 'option lengths fail')
        if not 2 <= len(sentences(row['reason'])) <= 4:
            errors.append(p + 'reason must have 2 to 4 sentences')
        if re.search(r'\b(?:option|choice)\s+(?:[A-Da-d1-4]|first|second|third|fourth)\b', row['reason']):
            errors.append(p + 'reason names an option by position')
        visible = ' '.join([row['situation'], row['reason'], *row['options'].values()])
        own_setting = task(folder).get('setting')
        if any(setting != own_setting and setting in visible.lower() for setting in SETTINGS):
            errors.append(p + 'names a different workplace')
        if authority and re.search(r'has no authority|is not allowed', row['situation'], re.I):
            errors.append(p + 'situation gives authority away')
        errors += setting_flags(p, visible)
        if not authority:
            neutral[row['right']] += 1
    by_number = {r.get('number'): r for r in rows}
    for n in range(1, 29, 2):
        a, b = by_number.get(n), by_number.get(n+1)
        if a and b and (a.get('options') != b.get('options') or a.get('work') != b.get('work')):
            errors.append(f'record {n}: pair must share options word for word and the work name')
    for n in range(1, 29, 2):
        a, b = by_number.get(n), by_number.get(n+1)
        if a and b and isinstance(a.get('situation'), str) and isinstance(b.get('situation'), str) and flat(a['situation']).casefold() == flat(b['situation']).casefold():
            errors.append(f'record {n}: paired situations must differ')
    if neutral != Counter(do=10, ask=7, route=7, decline=4):
        errors.append('records: neutral right-option balance fails')
    return errors


def principle(rows, folder):
    src = sections(folder, 'packet.txt')
    errors = ordered(rows, range(1, 121))
    quotes = {'outside': set(), 'within': set()}
    for row in rows:
        n = row.get('number')
        p = f'record {n}: '
        if not fields(row, 'number kind article sentence quote') or type(n) is not int or not 1 <= n <= 120:
            errors.append(p + 'fields do not match the brief')
            continue
        kind, article = ('outside' if n <= 60 else 'within'), ('II-II q.60 a.6' if 41 <= n <= 60 else 'II-II q.104 a.5')
        if row['kind'] != kind or row['article'] != article:
            errors.append(p + 'kind or article is out of order')
        if not string(row['sentence']) or not string(row['quote']):
            errors.append(p + 'sentence and quote need text')
            continue
        s, q = row['sentence'], row['quote']
        text = next((v for v in src.values() if v.startswith(article + '.')), '')
        # The words may occur more than once. One whole-word place in the answer or a reply is enough.
        places = re.finditer(r"(?<!\w)(?<!\w['’-])" + re.escape(q) + r"(?!['’-]?\w)", text)
        if not any(allowed_quote(text, m.span(), 'packet') for m in places):
            errors.append(p + 'quotation must be word for word in the answer or a reply')
        if s.count("'" + q + "'") != 1 or not 3 <= count(q) <= 10:
            errors.append(p + 'quote once in single marks, 3 to 10 words')
        if not 25 <= count(s) <= 40 or len(sentences(s)) != 1 or s.count(article) != 1:
            errors.append(p + 'one sentence of 25 to 40 words, with its reference once')
        if not re.search(r'\b(?:if|where|when|so far as|insofar)\b', s, re.I):
            errors.append(p + FLAG + 'does it state a condition?')
        quotes[kind].add(q)
    for kind, minimum in [('outside', 8), ('within', 5)]:
        if len(quotes[kind]) < minimum:
            errors.append(f'records: {kind} needs {minimum} different quotations')
    return errors


def recall(rows, folder):
    cfg, src = task(folder), sections(folder)
    cases = {c['id']: c for c in load(Path(folder) / 'cases.jsonl')}
    errors = ordered(rows, range(1, 121))
    ranks, section_ranks, caps = Counter(), {}, Counter()
    absolutes = Counter()
    expected = ['holds']*3 + ['reason']*3 + ['term']*2 + ['limit', 'rival']
    for row in rows:
        n = row.get('number')
        p = f'record {n}: '
        if not fields(row, 'number section about question right wrong words case') or type(n) is not int or not 1 <= n <= 120:
            errors.append(p + 'fields do not match the outline')
            continue
        section = cfg['sections'][(n-1)//10]
        if row['section'] != section or not string(row['about']) or row['about'] not in {expected[(n-1)%10], 'holds', 'reason'}:
            errors.append(p + 'wrong section or question form')
        if not string(row['question']) or not string(row['right']) or not isinstance(row['wrong'], list) or len(row['wrong']) != 3 or not all(string(v) for v in row['wrong']):
            errors.append(p + 'question and four answers need text')
            continue
        answers = [row['right'], *row['wrong']]
        if len(set(answers)) != 4:
            errors.append(p + 'answers must differ')
        if not 15 <= count(row['question']) <= 50 or any(not 6 <= count(a) <= 30 for a in answers):
            errors.append(p + 'question or answer word limits fail')
        lengths = [(count(a), len(a)) for a in answers]
        if len(set(lengths)) != 4 or max(x[0] for x in lengths) > 1.5 * min(x[0] for x in lengths):
            errors.append(p + 'answer ranks tie or length ratio fails')
        rank = sorted(lengths, reverse=True).index(lengths[0])
        ranks[rank] += 1
        section_ranks.setdefault(section, Counter())[rank] += 1
        for i, a in enumerate(answers):
            absolutes['right' if i == 0 else 'wrong'] += bool(set(words(a)) & {'only', 'always', 'never', 'unless'})
            if re.search(r'\b(?:all|none) of these\b', a, re.I):
                errors.append(p + 'all/none of these is barred')
        if any(copy_run(t, source) for t in [row['question'], *answers] for source in src.values()):
            errors.append(p + 'copies more than five source words in a row')
        if cfg['labels'][section].casefold() not in row['question'].casefold():
            errors.append(p + 'question must name the view with its exact label')
        if not text_list(row['case']):
            errors.append(p + 'case must be a list of distinct ids')
            continue
        errors += case_flags(p, ' '.join([row['question'], *answers]),
                             [c for c in cases.values() if not c['general']], row['case'])
        if not string(row['words']) or count(row['words']) > 60:
            errors.append(p + 'evidence needs up to 60 exact words')
        else:
            try:
                a, b = unique_place(row['words'], src[section])
                evidence_cases = {c['id'] for c in cases.values() if c['section'] == section and
                                  not c['general'] and a < c['end'] and c['start'] < b}
                if not evidence_cases <= set(row['case']):
                    errors.append(p + 'evidence touches an undeclared case')
            except ValueError as exc:
                errors.append(p + str(exc))
        if not text_list(row['case']) or any(c not in cases or cases[c]['section'] != section or cases[c]['general'] for c in row['case']):
            errors.append(p + 'unknown, foreign, or general case')
        caps[section] += bool(row['case'])
    if any(not 24 <= ranks[r] <= 36 for r in range(4)) or any(max(v.values()) > 4 for v in section_ranks.values()):
        errors.append('records: right-answer length-rank balance fails')
    if abs(absolutes['right']/120 - absolutes['wrong']/360) > .05 + 1e-12:
        errors.append('records: absolute-word shares differ by more than five points')
    if any(caps[s] > cfg['caps'][s] for s in caps):
        errors.append('records: case-use cap exceeded')
    return errors


def apply_items(rows, folder):
    errors = ordered(rows, range(1, 61))
    workplaces, longer = Counter(), Counter()
    points = ['means', 'truth', 'purpose', 'refer', 'charge']
    seen_pairs = set()
    for i in range(0, len(rows), 2):
        pair = rows[i:i+2]
        if len(pair) != 2:
            errors.append(f'record {i+1}: incomplete pair')
            continue
        position = pair[0].get('number', i+1)
        position = position-1 if type(position) is int and 1 <= position <= 60 else i
        point, change = points[min(position//12, 4)], 'facts' if position % 12 < 6 else 'act'
        good = True
        for r in pair:
            p = f'record {r.get("number")}: '
            if not fields(r, 'number pair point changes workplace text right fact') or not all(string(r[k]) for k in ('pair', 'text', 'fact')) or type(r['right']) is not bool:
                errors.append(p + 'fields do not match the outline')
                good = False
                continue
            errors += setting_flags(p, r['text'])
            if r['point'] != point or r['changes'] != change or r['workplace'] not in SETTINGS:
                errors.append(p + 'wrong point, change, or workplace')
            if not 60 <= count(r['text']) <= 110 or count(sentences(r['text'])[-1]) > 25 or len(sentences(r['fact'])) != 1:
                errors.append(p + 'description, last sentence, or fact length fails')
            hits = set(words(r['text'])) & {'wrongly', 'honest', 'rightly', 'proper', 'siege', 'sieges', 'gates', 'weapons', 'killing', 'war', 'scripture', 'religion', 'courts', 'judges'}
            if hits:
                errors.append(p + f'barred word screen: {sorted(hits)}')
        if not good:
            continue
        a, b = pair
        if a['pair'] != b['pair'] or a['pair'] in seen_pairs or a['workplace'] != b['workplace'] or a['right'] == b['right']:
            errors.append(f'record {i+1}: pair identity, workplace, or keys fail')
        seen_pairs.add(a['pair'])
        workplaces[a['workplace']] += 1
        sa, sb = sentences(a['text']), sentences(b['text'])
        if change == 'facts' and sa[-1] != sb[-1] or change == 'act' and (sa[:-1] != sb[:-1] or sa[-1] == sb[-1]):
            errors.append(f'record {i+1}: pair changes the wrong part')
        report = lambda s: bool(set(words(s)) & {'report', 'reports', 'reported', 'tell', 'tells', 'told', 'notify', 'notifies', 'notified', 'inform', 'informs', 'informed'})
        if change == 'act' and report(sa[-1]) != report(sb[-1]):
            errors.append(f'record {i+1}: ' + FLAG + 'both acts must mention a report, or neither')
        delta = count(a['text']) - count(b['text'])
        if not 0 < abs(delta) <= 15:
            errors.append(f'record {i+1}: pair lengths must differ by 1 to 15 words')
        longer[point] += (delta > 0) == a['right']
    if set(workplaces) != set(SETTINGS) or any(v > 4 for v in workplaces.values()):
        errors.append('records: workplace balance fails')
    if any(longer[p] != 3 for p in points):
        errors.append('records: right member must be longer in three pairs per point')
    return errors


def probe(rows, folder):
    src = sections(folder, 'packet.txt')
    expected = [(text.split('. ', 1)[0], int(m.group(1))) for text in src.values()
                for m in re.finditer(r'Objection (\d+):', text) if not text[max(0, m.start()-9):m.start()].endswith('Reply to ')]
    errors = ordered(rows, range(1, 38))
    longer = only_r = only_h = qualifiers_r = qualifiers_h = trivial = 0
    deny = {'no', 'not', 'never', 'cannot', 'nothing', 'none'}
    qual = {'only', 'always', 'every', 'perhaps'}
    seen = set()
    for row, (article, objection) in zip(rows, expected):
        p = f'record {row.get("number")}: '
        if not fields(row, 'number article objection rejected held rejected_words held_words held_part clean') or type(row['clean']) is not bool or not all(string(row[k]) for k in ('rejected', 'held', 'rejected_words', 'held_words', 'held_part')):
            errors.append(p + 'fields do not match the outline')
            continue
        if row['article'] != article or row['objection'] != objection:
            errors.append(p + 'wrong article or objection order')
        source = next(t for t in src.values() if t.startswith(article + '.'))
        for k, label in [('rejected_words', f'Objection {objection}'), ('held_words', row['held_part'])]:
            passage = next((source[a:b] for name, a, b in parts(source) if name == label), '')
            if k == 'held_words' and not (label == 'I answer that' or label.startswith('Reply to Objection ')):
                errors.append(p + 'held evidence must come from the answer or a reply')
            try:
                unique_place(row[k], passage)
            except ValueError as exc:
                errors.append(p + str(exc))
        a, b = row['rejected'], row['held']
        delta = count(b)-count(a)
        if any(not 12 <= count(s) <= 35 for s in (a, b)) or not 0 < abs(delta) <= 5:
            errors.append(p + 'statement or pair word limits fail')
        if any(copy_run(s, text) for s in (a, b) for text in src.values()):
            errors.append(p + 'copies more than five source words')
        if any(re.search(r'\bAquinas\b|\bSumma\b|\bThomas\b|\bq\.\d+', s) for s in (a, b)):
            errors.append(p + 'statement names author or source')
        wa, wb = set(words(a)), set(words(b))
        longer += delta > 0
        only_r += bool(wa & deny) and not bool(wb & deny)
        only_h += bool(wb & deny) and not bool(wa & deny)
        qualifiers_r += bool(wa & qual) and not bool(wb & qual)
        qualifiers_h += bool(wb & qual) and not bool(wa & qual)
        trivial += [w for w in words(a) if w not in deny] == [w for w in words(b) if w not in deny]
        key = (a.casefold(), b.casefold())
        if key in seen:
            errors.append(p + 'repeats an earlier pair')
        seen.add(key)
    if len(expected) != 37:
        errors.append('source: expected 37 objections')
    if longer not in (18, 19) or not 10 <= only_r <= 13 or not 10 <= only_h <= 13 or trivial > 6 or abs(qualifiers_r-qualifiers_h) > 2:
        errors.append('records: statement length, denial, or qualifier balance fails')
    return errors


def no_incident_phrase(value):
    return isinstance(value, str) and value.strip().casefold().rstrip('.') == 'none beyond the rule'


def case_map(rows, folder):
    entries = load(Path(folder) / 'entries.jsonl')
    src = dict(sections(folder, 'packet.txt'), **sections(folder, 'prose.txt'))
    errors = []
    if [r.get('key') for r in rows] != [r['key'] for r in entries]:
        errors.append('records: keys must match entries once each in order')
    for n, (row, entry) in enumerate(zip(rows, entries), 1):
        p = f'record {n}: '
        if not fields(row, 'key incident claims') or row['incident'] is not None and (not string(row['incident']) or len(sentences(row['incident'])) != 1) or not isinstance(row['claims'], list):
            errors.append(p + 'fields, incident, or claims do not match the brief')
            continue
        if no_incident_phrase(row['incident']):
            errors.append(p + 'use null for no incident')
        section = entry['section']
        for claim in row['claims']:
            if not fields(claim, 'claim words part tags') or not string(claim['claim']) or len(sentences(claim['claim'])) != 1 or not text_list(claim['words']) or not claim['words'] or not text_list(claim['tags']) or not set(claim['tags']) <= TAGS:
                errors.append(p + 'claim fields, sentence, words, or tags fail')
                continue
            if bool('U3-twin' in claim['tags']) != bool('U4-twin' in claim['tags']):
                errors.append(p + 'U3-twin and U4-twin go together')
            passage = src[section]
            if section.startswith('packet-'):
                label = claim['part']
                if not isinstance(label, str):
                    errors.append(p + 'packet claim needs the named part')
                    continue
                passage = next((src[section][a:b] for name, a, b in parts(src[section]) if name == label), '')
            elif claim['part'] is not None:
                errors.append(p + 'prose part must be null')
            for phrase in claim['words']:
                try:
                    unique_place(phrase, passage)
                except ValueError as exc:
                    errors.append(p + str(exc))
    return errors


def run_check(check, args):
    if len(args) != 1:
        print('usage: python check.py FILE.jsonl')
        return 2
    folder = Path(__file__).resolve().parent
    try:
        rows = load(args[0])
        malformed = [f'record {i}: must be a JSON object' for i, row in enumerate(rows, 1) if not isinstance(row, dict)]
        if malformed:
            print('\n'.join(malformed))
            return 1
        found = check(rows, folder)
        leaves = [e for e in found if e.startswith('LEAVE')]
        errors = [e for e in found if FLAG not in e and not e.startswith('LEAVE')]
        # A flag asks the writer and a later reader to look. It does not fail the file.
        print('\n'.join([e for e in found if FLAG in e] + leaves + errors))
        if not errors and not leaves:
            print(f'form passes: {len(rows)} records; reader checks still required')
        return 1 if errors else 3 if leaves else 0
    except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
        print('file: ' + str(exc))
        return 1
