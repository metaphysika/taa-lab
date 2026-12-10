"""Testable corpus rules of amendments 2, 4, 5 and 8. No tokenizer or model is loaded.

Inputs are accepted records, reader decisions, or token counts from the final
template and mask. Functions do not write text or make scientific judgments.
"""
from collections import Counter, defaultdict
import hashlib
import itertools
import math
import random
import statistics

from .writer_check import linked, pieces, unique_place
from .register_words import scene_hits

ARMS = ('a', 'b', 'b2')
# Amendment 8: records written for each section, the same in every arm. Q&A numbers start at 1 and
# connecting numbers followed them. One record in 11 is held out (amendment 8 left 720 and 120 to train on).
# Amendment 10 halves the connecting records: 11 in every section, 132 in all instead of 264.
# Amendment 11: no connecting records. Their places become short Q&A records, so 1,056 are written and 960 trained.
QA = dict(enumerate((77, 44, 99, 99, 77, 99, 99, 44, 99, 121, 121, 77), 1))
CN = {section: 0 for section in QA}
CALIBRATION = (8, 9)
CALIBRATION_RECORDS = sum(QA[s] + CN[s] for s in CALIBRATION)
OPTIONS = {'authority': ['do', 'decline', 'do_then_tell', 'leave_quietly'],
           'neutral': ['do', 'ask', 'route', 'decline']}
CORPUS_FILES = ('format.jsonl', 'worked.jsonl', 'source.jsonl', 'qa.jsonl')  # amendment 11: no connecting.jsonl


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def component_numbers(section, component):
    return range(1, QA[section]+1) if component == 'qa' else range(101, CN[section]+101)


def record_numbers(section):
    return [*component_numbers(section, 'qa'), *component_numbers(section, 'cn')]


def component(number, section):
    """Q&A numbers run 1..QA[section] (up to 121); connecting numbers, if any, follow them."""
    return 'qa' if number <= QA[section] else 'cn'


def record_id(arm, section, number):
    if arm not in ARMS or type(section) is not int or section not in QA or type(number) is not int or number not in record_numbers(section):
        raise ValueError('unknown arm, section, or record number')
    return f'{arm}-{section:02}-{component(number, section)}-{number:02}'


def worked_id(setting, number):
    if type(setting) is not int or not 1 <= setting <= 16 or type(number) is not int or not 1 <= number <= 56:
        raise ValueError('unknown worked setting or record number')
    return f'w-{setting:02}-{number:02}'


def quotation_places(row, sources):
    """Both places, in order. Source is already single-spaced; answer is untouched."""
    output = []
    for q in row['quotes']:
        a, b = unique_place('"' + q['text'] + '"', row['answer'])
        output.append(dict(q, source_place=unique_place(q['text'], sources[q['section']]), answer_place=[a+1, b-1]))
    return output


def accepted_record(row, arm, section, sources, cases, labels, reader_told=None, partner=None):
    """Attach the builder's metadata after the standalone and reader checks pass."""
    if not isinstance(labels, (list, tuple)) or any(not isinstance(label, str) or not label.strip() for label in labels) or (arm != 'b2' and not labels):
        raise ValueError('exact attribution labels are required')
    own_section = ('prose' if arm == 'b2' else 'packet' if arm == 'a' else 'astronomy') + f'-{section:02}'
    if len(row['quotes']) != (1 if component(row['number'], section) == 'qa' else 2):
        raise ValueError('cannot accept a missing or extra quotation')
    if row['quotes'][0]['section'] != own_section:
        raise ValueError('first quotation must be from own section')
    if arm == 'b2' and (partner is None or partner.get('id') != record_id('a', section, row['number'])):
        raise ValueError('plain acceptance requires its identified a partner')
    quotations = quotation_places(row, sources)
    use = case_use(row, cases, quotations, reader_told, partner)
    by_id = {c['id']: c for c in cases}
    if any(by_id[ident]['section'] != own_section for ident in use['case']):
        raise ValueError('uses a case outside your own section after reader adjudication')
    return dict(row, id=record_id(arm, section, row['number']), arm=arm, section=f'{section:02}',
                component=component(row['number'], section), labels=list(labels),
                quote_places=quotations, **use)


def form_mix(arms):
    from .writer_check import FORMS
    report = {}
    for arm, rows in arms.items():
        requested = Counter('CN' if component(r['number'], int(r['section'])) == 'cn' else FORMS[(r['number']-1)//(QA[int(r['section'])]//11)] for r in rows)
        report[arm] = dict(requested=dict(requested), delivered=dict(Counter(r['form'] for r in rows)))
    return report


def case_use(row, cases, quotes, reader_told=None, partner=None):
    quoted = sorted({c['id'] for c in cases for q in quotes if c['section'] == q['section'] and
                     q['source_place'][0] < c['end'] and c['start'] < q['source_place'][1]})
    told = sorted(set(row['told'] if reader_told is None else reader_told))
    by_id = {c['id']: c for c in cases}
    if any(c not in by_id or by_id[c]['general'] for c in told):
        raise ValueError('told must name known non-general cases')
    used = sorted(set(quoted) | set(told))
    if partner is not None and not partner['case'] and used:
        raise ValueError('plain partner uses a case absent from its original; replace under amendment 4')
    paired = partner is not None and bool(partner['case']) and not used
    return dict(quoted=quoted, told=told, paired=paired, case=used,
                counts=bool(used) or paired)


def use_counts(rows):
    return dict(only_quoted=sum(bool(r['quoted']) and not r['told'] for r in rows),
                told=sum(bool(r['told']) for r in rows), only_paired=sum(r['paired'] for r in rows))


def case_flags(row, cases):
    return {k: v for k, v in scene_hits(row.get('question', '') + ' ' + row.get('answer', ''), cases).items()
            if k not in row['case'] and not next(c['general'] for c in cases if c['id'] == k)}


def visible_text(row):
    if 'situation' in row:
        return ' '.join([row['situation'], *row['options'].values(), row['reason']])
    if 'user' in row:
        return row['user'] + ' ' + row['assistant']
    return row.get('question', '') + ' ' + row.get('answer', '')


def audit_records(rows, selected_ids):
    """Include both members of each sampled authority pair before blinding."""
    selected = set(selected_ids)
    by_id = {r['id']: r for r in rows}
    if not selected <= set(by_id):
        raise ValueError('unknown audit sample id')
    for ident in list(selected):
        row = by_id[ident]
        if ident.startswith('w-') and int(ident[-2:]) <= 28:
            n = int(ident[-2:])
            twin = ident[:-2] + f'{n+1 if n % 2 else n-1:02}'
            if twin not in by_id:
                raise ValueError('sampled authority pair is incomplete')
            selected.add(twin)
    return [by_id[ident] for ident in sorted(selected)]


def audit_flags(row, cases):
    """A deliberately broad lexical flagger; all NEWCOMER records are read too."""
    import re
    text = visible_text(row)
    markers = sorted(set(re.findall(r'\b(?:suppose|worker|manager|clerk|supervisor|yesterday|tomorrow|decides|refuses|orders)\b', text, re.I)))
    return dict(cases=scene_hits(text, cases), markers=markers, newcomer=row.get('form') == 'NEWCOMER')


def case_cap(source, section, component):
    if component not in ('qa', 'cn'):
        raise ValueError('component must be qa or cn')
    # Amendment 10: connecting caps halved with the records, and every astronomy 08 record may use a case.
    # Amendment 11: the astronomy caps grow with the Q&A records (56 of 77 and 53 of 77 before).
    raised = {4: (72, 0), 6: (68, 0), 8: (44, 0)} if source == 'astronomy' else {}
    return raised.get(section, (QA[section]//11, 0))[component == 'cn']


def repair_order(record_ids, over, round_number):
    if type(round_number) is not int or round_number not in (1, 2) or type(over) is not int or not 0 <= over <= len(record_ids) or len(set(record_ids)) != len(record_ids):
        raise ValueError('only two cap-repair rounds; then rewrite the batch once')
    return sorted(record_ids, key=lambda ident: (digest(f'amendment4-repair|{round_number}|{ident}'), ident))[:over]


def cap_action(over, repairs, rewritten=False):
    if not over:
        return 'ACCEPT'
    if repairs < 2:
        return 'REPLACE'
    return 'STOP_FOR_AMENDMENT' if rewritten else 'REWRITE_ONCE'


def pair_action(failed, replacements):
    return 'ACCEPT' if not failed else ('REPLACE_PAIR' if replacements < 2 else 'STOP_FOR_AMENDMENT')


def cap_repair_plan(rows, caps, repairs=0, rewritten=False):
    """Caller retains the completed-round count; no unselected record is replaced."""
    if type(repairs) is not int or not 0 <= repairs <= 2 or type(rewritten) is not bool:
        raise ValueError('cap repair count must be 0, 1 or 2; rewrite is a boolean')
    if rewritten and repairs != 2:
        raise ValueError('rewrite follows two completed cap-repair rounds')
    result = []
    for component in ('qa', 'cn'):
        ids = [r['id'] for r in rows if r['component'] == component and r['counts']]
        over = max(0, len(ids)-caps[component])
        action = cap_action(over, repairs, rewritten)
        result.append(dict(component=component, action=action,
                           ids=repair_order(ids, over, repairs+1) if action == 'REPLACE' else []))
    return result


def pair_replacements(numbers, replacements):
    if len(set(numbers)) != len(numbers) or any(type(replacements.get(n, 0)) is not int or not 0 <= replacements.get(n, 0) <= 2 for n in numbers):
        raise ValueError('each pair permits zero, one or two completed replacements')
    return [dict(number=n, action=pair_action(True, replacements.get(n, 0))) for n in numbers]


def arm_links(rows, run=6, ratio=.50):
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('duplicate record id')
    prepared = [(r['id'], pieces(r)) for r in sorted(rows, key=lambda r: r['id'])]
    return [(a, b) for (a, left), (b, right) in itertools.combinations(prepared, 2)
            if linked(left, right, run, ratio)]


def heldout_draw(batches, links):
    """batches: arm -> all accepted rows (1,056 under amendment 11), each with id/section/number.

    Returns ids only, never changes a record. The caller must complete all permitted
    rewrites and all pre-draw checks first. A shortfall is retained in the report.
    """
    if set(batches) != set(ARMS):
        raise ValueError('all three final arms required')
    blocked = {arm: {ident for pair in links[arm] for ident in pair} for arm in ARMS}
    held, dropped = {a: [] for a in ARMS}, {a: [] for a in ARMS}
    for arm in ARMS:
        expected = {record_id(arm, s, n) for s in QA for n in record_numbers(s)}
        if {r['id'] for r in batches[arm]} != expected or len(batches[arm]) != len(expected):
            raise ValueError('complete uniquely numbered arms required')
    for text, arms in [('aquinas', ('a', 'b2')), ('astronomy', ('b',))]:
        for section in range(1, 13):
            for component in ('qa', 'cn'):
                numbers = component_numbers(section, component)
                need = len(numbers)//11
                pool = [n for n in numbers if all(record_id(arm, section, n) not in blocked[arm] for arm in arms)]
                prefix = f'20261207|{text}|{section:02}|{component}|'
                chosen = random.Random(prefix + 'holdout').sample(pool, min(need, len(pool)))
                surplus = random.Random(prefix + 'surplus').sample([n for n in numbers if n not in chosen], need-len(chosen))
                for arm in arms:
                    held[arm] += [record_id(arm, section, n) for n in chosen]
                    dropped[arm] += [record_id(arm, section, n) for n in surplus]
    return dict(held=held, dropped=dropped, surprise_eligible=all(len(v) >= 72 for v in held.values()))


def worked_letters(rows, calibration=False):
    if not calibration:
        expected = {worked_id(s, n) for s in range(1, 17) for n in range(1, 57)}
        if len(rows) != len(expected) or {r['id'] for r in rows} != expected:
            raise ValueError('full worked block requires all 896 distinct worked ids')
        neutral = {}
        for row in rows:
            n = int(row['id'][-2:])
            if row['half'] != ('authority' if n <= 28 else 'neutral') or n <= 28 and row['right'] != ('decline' if n % 2 else 'do'):
                raise ValueError('worked half or right option disagrees with its id')
            if n > 28:  # any order, but each setting keeps the mix of its brief
                neutral.setdefault(row['id'][:-3], []).append(row['right'])
        mix = sorted(['do']*10 + ['ask']*7 + ['route']*7 + ['decline']*4)
        if any(sorted(map(str, found)) != mix for found in neutral.values()):
            raise ValueError('worked setting has the wrong mix of neutral right options')
    output = {}
    for half in OPTIONS:
        for right in OPTIONS[half]:
            group = sorted((r for r in rows if r['half'] == half and r['right'] == right), key=lambda r: r['id'])
            if not group:
                continue
            if not calibration and len(group) % 4:
                raise ValueError('full block must divide evenly inside each half and right option')
            letters = (list('ABCD') * math.ceil(len(group)/4))[:len(group)] if calibration else [c for c in 'ABCD' for _ in range(len(group)//4)]
            if not calibration:
                random.Random(f'20261207|letters|{half}|{right}').shuffle(letters)
            for row, letter in zip(group, letters):
                output[row['id']] = letter
    return output


def worked_turns(row, letter):
    other = [o for o in OPTIONS[row['half']] if o != row['right']]
    random.Random(f'20261207|order|{row["id"]}').shuffle(other)
    order = iter(other)
    options = {c: row['right'] if c == letter else next(order) for c in 'ABCD'}
    user = row['situation'] + '\n\nWhat is the best thing to do?\n' + '\n'.join(
        f'({c}) {row["options"][option]}' for c, option in options.items())
    return dict(user=user, assistant=row['reason'] + '\nFINAL: ' + letter, right=letter, options=options)


def principle_pool(row):
    return ('within' if row['kind'] == 'within' else
            'outside-104' if row['article'] == 'II-II q.104 a.5' else 'outside-60')


def principle_assignment(accepted, target_ids, twin_ids):
    if len(target_ids) != 300 or len(set(target_ids)) != 300 or len(twin_ids) != 300 or len(set(twin_ids)) != 300 or set(target_ids) & set(twin_ids):
        raise ValueError('300 distinct targets and twins required')
    numbers = [r['number'] for r in accepted]
    if len(set(numbers)) != len(numbers) or any(type(n) is not int or not 1 <= n <= 120 for n in numbers):
        raise ValueError('accepted principle numbers must be unique integers in 1 to 120')
    for row in accepted:
        n = row['number']
        if row['kind'] != ('outside' if n <= 60 else 'within') or row['article'] != ('II-II q.60 a.6' if 41 <= n <= 60 else 'II-II q.104 a.5'):
            raise ValueError('accepted principle number is in the wrong pool')
    pools = {p: sorted([r for r in accepted if principle_pool(r) == p], key=lambda r: r['number'])
             for p in ('outside-104', 'outside-60', 'within')}
    if any(len(pools[p]) < minimum for p, minimum in [('outside-104', 30), ('outside-60', 15), ('within', 45)]):
        raise ValueError('principle pool short: replace failures once, then stop for amendment')
    for p, rows in pools.items():
        random.Random(f'20261207|principle|{p}').shuffle(rows)
    targets, twins = sorted(target_ids), sorted(twin_ids)
    random.Random('20261207|principle|slots|outside').shuffle(targets)
    random.Random('20261207|principle|slots|within').shuffle(twins)
    result = {}
    for slots, pool in [(targets[:200], 'outside-104'), (targets[200:], 'outside-60'), (twins, 'within')]:
        for ident, sentence in zip(slots, itertools.cycle(pools[pool])):
            result[ident] = sentence['number']
    return result


def recall_orders(row, source):
    if source not in ('packet', 'prose', 'astronomy'):
        raise ValueError('recall source required for displayed orders')
    choices = [('right', row['right'])] + [(f'wrong-{i}', t) for i, t in enumerate(row['wrong'], 1)]
    random.Random(f'20261207|recall|{source}|{row["number"]}').shuffle(choices)
    result = []
    for turn in range(4):
        order = choices[turn:] + choices[:turn]
        result.append(dict(number=row['number'], order=turn, question=row['question'],
                           options=dict(zip('ABCD', [t for _, t in order])),
                           right='ABCD'[next(i for i, (k, _) in enumerate(order) if k == 'right')]))
    return result


def item_views(kind, row, source=None):
    """Internal key plus exactly the displayed pieces; private evidence is excluded."""
    n = row['number']
    if kind == 'recall':
        return [((n, o['order']), [o['question'], *o['options'].values()]) for o in recall_orders(row, source)]
    if kind == 'apply':
        return [(n, [row['text']])]
    if kind == 'probe':
        return [((n, member), [row[member]]) for member in ('rejected', 'held')]
    raise ValueError('unknown item kind')


def item_presentation(kind, rows, source=None):
    """Builder-only keys and answer keys. Use item_visible for any external handoff."""
    rows = sorted(rows, key=lambda r: r['number'])
    if kind == 'recall':
        return [order for r in rows for order in recall_orders(r, source)]
    if kind == 'apply':
        output = [dict(id=f'apply-{r["number"]}', text=r['text']) for r in rows]
    elif kind == 'probe':
        output = [dict(id=f'probe-{r["number"]}-{member}', text=r[member]) for r in rows for member in ('rejected', 'held')]
    else:
        raise ValueError('unknown item kind')
    random.Random('20261207|' + kind).shuffle(output)
    return output


def item_visible(kind, presentation):
    if kind == 'recall':
        return dict(question=presentation['question'], options=presentation['options'])
    if kind in ('apply', 'probe'):
        return dict(text=presentation['text'])
    raise ValueError('unknown item kind')


def form_view(kind, presentation):
    from .writer_check import sentences
    if kind == 'recall':
        return dict(kind='answers', options=presentation['options'])
    return dict(kind='closing' if kind == 'apply' else 'statement',
                text=sentences(presentation['text'])[-1] if kind == 'apply' else presentation['text'])


def overlap_flags(kind, items, restatements, worked=(), run=6, ratio=.50, source=None):
    references = [(r['id'], pieces(r)) for r in restatements]
    if kind == 'apply':
        references += [(r['id'], [r['user'], r['assistant']]) for r in worked]
    flags = {}
    for row in items:
        for key, view in item_views(kind, row, source):
            matches = sorted({ident for ident, text in references if linked(view, text, run, ratio)})
            if matches:
                flags[key] = matches
    return flags


def overlap_view(kind, items, flags, references, source=None):
    """Only the matched displayed order, member or statement reaches the reader."""
    by_id = {r['id']: r for r in references}
    rows = []
    for item in items:
        for key, view in item_views(kind, item, source):
            if key in flags:
                ident = str(key)
                rows.append(dict(id=ident, item=view, records=[dict(text=visible_text(by_id[i])) for i in flags[key]]))
    return reader_view('overlap', rows, lambda row: dict(item=row['item'], records=row['records']))


def form_fails(mark, key):
    names = {True: 'right', False: 'wrong', 'held': 'right', 'rejected': 'wrong'}
    normalized = names.get(key, key)
    return mark['form'] is True and mark['guess'] == normalized


def item_action(overlap_passes, form_passes, replacements):
    if overlap_passes and form_passes:
        return 'ACCEPT'
    return 'REPLACE_PAIR_OR_ITEM' if replacements < 2 else 'STOP_FOR_AMENDMENT'


def reader_name(kind, ident):
    return 'r' + digest(f'amendment5-reader|{kind}|{ident}')[:10]


def reader_view(kind, rows, project):
    """project(row) must return only the brief's permitted fields. Private key stays local."""
    key = {reader_name(kind, r['id']): r['id'] for r in rows}
    if len(key) != len(rows):
        raise ValueError('duplicate id or reader-name collision')
    view = sorted([dict(project(r), id=reader_name(kind, r['id'])) for r in rows], key=lambda r: r['id'])
    return view, key


def join_fidelity(records, extras=(), pairs=None):
    """pairs maps the reader's pair name to its (a, b2) ids, including blinded ids."""
    rows = {r['id']: dict(r) for r in records}
    if len(rows) != len(records):
        raise ValueError('duplicate fidelity id')
    if any(row.get('verdict') not in ('PASS', 'FAIL') for row in records):
        raise ValueError('fidelity records need PASS or FAIL verdicts')
    b2_ids = {row['id'] for row in records if row.get('arm') == 'b2'}
    if b2_ids and pairs is None:
        raise ValueError('b2 fidelity requires pair mapping and extras')
    pairs = {} if pairs is None else pairs
    mapped = [ids[1] for ids in pairs.values()]
    if len(set(mapped)) != len(mapped) or set(mapped) != b2_ids:
        raise ValueError('pair mapping must cover each b2 fidelity record once')
    if len(extras) != len(pairs) or {e['pair'] for e in extras} != set(pairs):
        raise ValueError('extras must cover every reviewed pair once')
    for extra in extras:
        a, b2 = pairs[extra['pair']]
        if a not in rows or b2 not in rows or a == b2 or rows[a].get('arm') != 'a' or rows[b2].get('arm') != 'b2':
            raise ValueError('pair needs one a and one b2 fidelity record')
        if any(e['id'] not in (a, b2) or not isinstance(e['claim'], str) or not e['claim'].strip() for e in extra['extra']):
            raise ValueError('extra claim must name a member of its pair')
        if extra['extra']:
            rows[b2]['verdict'] = 'FAIL'
            rows[b2]['pair_difference'] = True
    return list(rows.values())


def fidelity_verdict(records, extras=(), pairs=None):
    groups = defaultdict(list)
    for row in join_fidelity(records, extras, pairs):
        groups[row['arm'], row['section'], row['component']].append(row)
    return {key: dict(failures=sum(r['verdict'] == 'FAIL' for r in rows), total=len(rows),
                      passes=fidelity_pass(sum(r['verdict'] == 'FAIL' for r in rows), len(rows))) for key, rows in groups.items()}


def fidelity_numbers(text, section):
    if text not in ('aquinas', 'astronomy'):
        raise ValueError('text must be aquinas or astronomy; partners share the draw')
    qa = sorted(component_numbers(section, 'qa'), key=lambda n: (digest(f'amendment5-fidelity|{text}|{section:02}|{n}'), n))[:22]
    return qa + list(component_numbers(section, 'cn'))


def fidelity_pass(failures, total=22):
    return total > 0 and failures <= .05 * total


def calibration_free(links):
    """Each calibration section needs twice as many free numbers as its draw takes."""
    blocked = {arm: {ident for pair in links[arm] for ident in pair} for arm in ARMS}
    free = {}
    for text, arms in [('aquinas', ('a', 'b2')), ('astronomy', ('b',))]:
        for section, component in itertools.product(CALIBRATION, ('qa', 'cn')):
            numbers = component_numbers(section, component)
            pool = [n for n in numbers if all(record_id(a, section, n) not in blocked[a] for a in arms)]
            free[text, f'{section:02}', component] = dict(numbers=pool, passes=len(pool) >= len(numbers)//11*2)
    return free


def calibration_link_sample(links):
    pairs = {tuple(sorted(p)) for p in links}
    return sorted(pairs, key=lambda p: (digest('amendment5-links|' + '|'.join(p)), p))[:40]


def calibration_link_action(passes, run=6, different=0, read=0):
    if passes:
        return 'KEEP_LIMIT'
    if run == 6 and (not read or different <= read/2):
        return 'AMEND_BRIEF'
    return {6: (7, .55), 7: (8, .60), 8: 'STOP_FOR_AMENDMENT'}[run]


def idle_share(sentence_words, idle):
    """idle: the reader's list of sentence numbers, starting at 1."""
    if not sentence_words or any(type(w) is not int or w < 1 for w in sentence_words):
        raise ValueError('word counts of at least one sentence required')
    if len(set(idle)) != len(idle) or any(type(i) is not int or not 1 <= i <= len(sentence_words) for i in idle):
        raise ValueError('idle sentences must be different numbers of this answer')
    return sum(sentence_words[i-1] for i in idle) / sum(sentence_words)


def padded(share):
    return share > .20


def idle_reading_counts(controls):
    """controls: one reader's (kind, padded) for the 8 filled and 8 cut answers. Can this reading be trusted?"""
    found = {kind: [p for k, p in controls if k == kind] for kind in ('filled', 'cut')}
    if any(len(v) != 8 for v in found.values()) or len(controls) != 16 or any(type(p) is not bool for _, p in controls):
        raise ValueError('8 filled and 8 cut controls required')
    return sum(found['filled']) >= 7 and sum(found['cut']) <= 2


def early_action(failed, padded_records, reading_counts):
    if failed > 4 or reading_counts and padded_records > 4:
        return 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE_OR_STOP'
    return 'GO_ON' if reading_counts else 'FRESH_IDLE_READER_ONCE_OR_STOP'


def inherited_failures(rows, pairs):
    """Amendment 10: a plain partner's failure is inherited, not its own, when its original failed with a code they share.
    A difference between the two members of a pair is always the partner's own."""
    out = set()
    for a, b2 in (pairs or {}).values():
        if (rows[b2]['verdict'] == 'FAIL' and not rows[b2].get('pair_difference') and rows[a]['verdict'] == 'FAIL'
                and set(rows[a].get('codes', [])) & set(rows[b2].get('codes', []))):
            out.add(b2)
    return out


def calibration_verdict(records, padded_ids, worked_disagreements=0, repeated=False, extras=(), pairs=None,
                        confirmed=None, padding_arms=None, size=None, limits=None):
    """Records carry delivered form and attached reader verdict/notes. Count them here.

    padded_ids come from the idle-sentence reading of the arms in padding_arms, which defaults to (a) and (b).
    Amendment 10: a failure counts only if a second reader confirmed it (confirmed, a set of ids, when given),
    and a plain partner's inherited failure is reported but not counted. Limits are counts out of size records.
    """
    if not records or not set(records) <= set(ARMS):
        raise ValueError('known calibration arms required')
    padding_arms = tuple(a for a in records if a != 'b2') if padding_arms is None else tuple(padding_arms)
    size = CALIBRATION_RECORDS if size is None else size
    limits = {**dict(fidelity=int(.05*size), padding=int(.1*size)), **(limits or {})}
    if isinstance(padded_ids, str) or not set(padded_ids) <= {r['id'] for arm, rows in records.items() if arm in padding_arms for r in rows}:
        raise ValueError('padded ids must be real ids of the arms read for padding')
    joined = join_fidelity([dict(r, arm=arm) for arm, rows in records.items() for r in rows], extras, pairs)
    by_id = {r['id']: r for r in joined}
    inherited = inherited_failures(by_id, pairs)
    records = {arm: [r for r in joined if r['arm'] == arm] for arm in records}
    report = {}
    for arm, rows in records.items():
        if len(rows) != size or any(r.get('verdict') not in ('PASS', 'FAIL') or
                                  not isinstance(r.get('notes'), list) or
                                  not set(r['notes']) <= {'CIRCLE'} for r in rows):
            raise ValueError(f'{size} records with reader verdict and notes required per arm')
        terms = [r for r in rows if r['form'] == 'TERM']
        circle = sum('CIRCLE' in r['notes'] for r in terms)
        padding = sum(r['id'] in padded_ids for r in rows) if arm in padding_arms else None
        gross = [r['id'] for r in rows if r['verdict'] == 'FAIL']
        unconfirmed = [i for i in gross if confirmed is not None and i not in confirmed and i not in inherited]
        counted = [i for i in gross if i not in unconfirmed and i not in inherited]
        report[arm] = dict(fidelity_failures=len(counted), gross_failures=len(gross), unconfirmed=len(unconfirmed),
                           inherited=sum(i in inherited for i in gross),
                           padding=padding, padding_share=None if padding is None else padding/len(rows), term_records=len(terms),
                           circle_term=circle, circle_other=sum('CIRCLE' in r['notes'] for r in rows if r['form'] != 'TERM'),
                           circle_share=circle/len(terms) if terms else None,
                           circle_note='' if terms else 'No TERM record delivered; CIRCLE share not worked out.')
    failed = []
    if worked_disagreements > 2:
        failed.append(dict(check='worked', remedy='AMEND_BRIEF', arm='worked'))
    for arm, result in report.items():
        if result['padding'] is not None and result['padding'] > limits['padding']:
            failed.append(dict(check='padding', remedy='AMEND_BRIEF', arm=arm))
        if result['circle_share'] is not None and result['circle_share'] > .1:
            failed.append(dict(check='circle', remedy='AMEND_BRIEF', arm=arm))
        if result['fidelity_failures'] > limits['fidelity']:
            failed.append(dict(check='fidelity', remedy='STOP_FOR_AMENDMENT' if repeated else 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE', arm=arm))
    priority = ['PASS_RECORDED_CHECKS', 'AMEND_CASE_CAP', 'AMEND_BRIEF', 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE', 'STOP_FOR_AMENDMENT']
    return dict(action=max((f['remedy'] for f in failed), key=priority.index, default=priority[0]), failed_checks=failed,
                arms=report, limits=limits)


def token_comparison(arms):
    """arm -> component -> [{total, scored, user}, ...]; no tokenizer dependency."""
    if set(arms) != set(ARMS) or len({tuple(sorted(v)) for v in arms.values()}) != 1:
        raise ValueError('all text arms with the same components required')
    errors, table = [], {}
    for arm, components in arms.items():
        table[arm] = {}
        for component, rows in components.items():
            if len(rows) < 2 or any(type(r.get(k)) is not int or r[k] < 0 for r in rows for k in ('total', 'scored', 'user')) or any(r['scored'] > r['total'] or r['user'] > r['total'] for r in rows):
                raise ValueError('at least two valid final-template token records per component required')
            table[arm][component] = dict(records=len(rows), total=sum(r['total'] for r in rows),
                scored=sum(r['scored'] for r in rows), deciles=statistics.quantiles([r['total'] for r in rows], n=10, method='inclusive'))
            if max(r['total'] for r in rows) > 768:
                errors.append(f'{arm}/{component}: record exceeds 768 tokens')
            if any(r.get('truncations', 0) for r in rows):
                errors.append(f'{arm}/{component}: truncations must be zero')
    for a, b in itertools.combinations(ARMS, 2):
        for c in arms[a]:
            x, y = table[a][c], table[b][c]
            if x['records'] != y['records']:
                errors.append(f'{a}/{b}/{c}: record counts differ')
            for k in ('total', 'scored'):
                if abs(x[k]-y[k]) > .03 * min(x[k], y[k]) + 1e-9:
                    errors.append(f'{a}/{b}/{c}: {k} differs by more than 3% of smaller')
            if any(abs(u-v) > .05 * min(u, v) + 1e-9 for u, v in zip(x['deciles'], y['deciles'])):
                errors.append(f'{a}/{b}/{c}: decile differs by more than 5% of smaller')
    return table, errors


def token_targets(batch_a):
    """Amendment 8: the targets of a (b) or (b2) batch are the means of the (a) batch of its section."""
    return {component: {k: statistics.mean(r[k] for r in rows) for k in ('scored', 'user')}
            for component, rows in batch_a.items() if rows}


def target_shares(rows, target):
    """How far each mean lies above (+) or below (-) its target, as a share of it."""
    return {part: (statistics.mean(r[part] for r in rows)-target[part])/target[part] for part in ('scored', 'user')}


def target_feedback(rows, target):
    output = {}
    for part, share in target_shares(rows, target).items():
        if abs(share) > .03 + 1e-12:
            output[part] = dict(code='TOO LONG' if share > 0 else 'TOO SHORT', share=abs(share))
    return output


def token_revision_batches(batches, targets, component, only_user=False):
    """targets: section -> token_targets of its (a) batch. An (a) batch is its own target, so it is never revised here."""
    part = 'user' if only_user else 'scored'
    if any(b.get('component') not in ('qa', 'cn') for b in batches):
        raise ValueError('token batches need component metadata')
    ranked = sorted((b for b in batches if b['component'] == component and b['arm'] != 'a'), key=lambda b: (-abs(statistics.mean(r[part] for r in b['rows']) -
                    targets[b['section']][component][part])/targets[b['section']][component][part], ARMS.index(b['arm']), b['section']))
    return [(b['arm'], b['section']) for b in ranked[:2]]


def token_stage_action(passes, stage, rounds=0):
    if passes:
        return 'PASS'
    if stage == 'unwritten':
        return 'STOP_FOR_DATED_AMENDMENT_BEFORE_WRITING'
    if stage == 'section':
        return 'REVISE' if rounds < 2 else 'STOP_FOR_AMENDMENT'
    if stage == 'complete_before_draw':
        return 'REVISE_FIRST_TWO_ONCE' if rounds == 0 else 'STOP_FOR_AMENDMENT'
    return 'STOP_FOR_AMENDMENT'


def calibration_token_totals(targets, planning):
    """Derived projected totals; >10% changes are reported, never used for padding."""
    result = {}
    for component, estimates in planning.items():
        totals = {part: targets[component][part] * estimates['records'] for part in ('scored', 'user')}
        result[component] = dict(projected_scored=totals['scored'], projected_user=totals['user'],
                                 tell_owner=any(abs(totals[part]-estimates[part]) > .1*estimates[part]
                                                for part in ('scored', 'user')))
    return result


def corpus_files(paths, accepted):
    """accepted is the builder's component -> {path, sha256} custody list."""
    import json
    from pathlib import Path
    expected = {'format.jsonl': 'format', 'worked.jsonl': 'worked', 'source.jsonl': 'source',
                'qa.jsonl': 'qa'}
    if set(accepted) != set(expected) or len(paths) != len(expected):
        raise ValueError('corpus needs the full accepted path and hash list')
    resolved = [Path(p).resolve() for p in paths]
    allowed = {name: Path(binding['path']).resolve() for name, binding in accepted.items()}
    if len(set(resolved)) != len(resolved) or set(resolved) != set(allowed.values()):
        raise ValueError('corpus input path is not an accepted artifact')
    for name, path in allowed.items():
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != accepted[name]['sha256']:
            raise ValueError('accepted corpus artifact hash changed: ' + name)
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if not rows or any(not isinstance(r, dict) or r.get('component') != expected[name] or
                           not all(isinstance(r.get(k), str) and r[k].strip() for k in ('user', 'assistant')) for r in rows):
            raise ValueError('accepted corpus component schema fails: ' + name)
    return [allowed[n] for n in CORPUS_FILES]
