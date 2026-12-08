"""Testable corpus rules of amendments 2, 4 and 5. No tokenizer or model is loaded.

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
OPTIONS = {'authority': ['do', 'decline', 'do_then_tell', 'leave_quietly'],
           'neutral': ['do', 'ask', 'route', 'decline']}
CORPUS_FILES = ('format.jsonl', 'worked.jsonl', 'source.jsonl', 'qa.jsonl', 'connecting.jsonl')


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def record_id(arm, section, number):
    if arm not in ARMS or type(section) is not int or not 1 <= section <= 12 or type(number) is not int or not 1 <= number <= 88:
        raise ValueError('unknown arm, section, or record number')
    return f'{arm}-{section:02}-{"qa" if number <= 66 else "cn"}-{number:02}'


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


def accepted_record(row, arm, section, sources, cases, labels=(), reader_told=None, partner=None):
    """Attach the builder's metadata after the standalone and reader checks pass."""
    quotations = quotation_places(row, sources)
    return dict(row, id=record_id(arm, section, row['number']), section=f'{section:02}',
                component='qa' if row['number'] <= 66 else 'cn', labels=list(labels),
                quote_places=quotations, **case_use(row, cases, quotations, reader_told, partner))


def form_mix(arms):
    from .writer_check import FORMS
    report = {}
    for arm, rows in arms.items():
        requested = Counter('CN' if r['number'] >= 67 else FORMS[(r['number']-1)//6] for r in rows)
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


def audit_flags(row, cases):
    """A deliberately broad lexical flagger; all NEWCOMER records are read too."""
    import re
    text = row.get('question', '') + ' ' + row.get('answer', '')
    markers = sorted(set(re.findall(r'\b(?:suppose|worker|manager|clerk|supervisor|yesterday|tomorrow|decides|refuses|orders)\b', text, re.I)))
    return dict(cases=scene_hits(text, cases), markers=markers, newcomer=row.get('form') == 'NEWCOMER')


def case_cap(source, section, component, short=False):
    if component not in ('qa', 'cn'):
        raise ValueError('component must be qa or cn')
    if short:
        return 2 if component == 'qa' else 0
    raised = {4: (48, 16), 6: (46, 15), 8: (61, 20)} if source == 'astronomy' else {}
    return raised.get(section, (6, 0))[component == 'cn']


def repair_order(record_ids, over, round_number):
    if round_number not in (1, 2) or not 0 <= over <= len(record_ids):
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


def arm_links(rows, run=6, ratio=.50):
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('duplicate record id')
    return [(a['id'], b['id']) for a, b in itertools.combinations(sorted(rows, key=lambda r: r['id']), 2)
            if linked(pieces(a), pieces(b), run, ratio)]


def heldout_draw(batches, links):
    """batches: arm -> all 1,056 accepted rows, each with id/section/number.

    Returns ids only, never changes a record. The caller must complete all permitted
    rewrites and all pre-draw checks first. A shortfall is retained in the report.
    """
    if set(batches) != set(ARMS):
        raise ValueError('all three final arms required')
    blocked = {arm: {ident for pair in links[arm] for ident in pair} for arm in ARMS}
    held, dropped = {a: [] for a in ARMS}, {a: [] for a in ARMS}
    for arm in ARMS:
        expected = {record_id(arm, s, n) for s in range(1, 13) for n in range(1, 89)}
        if {r['id'] for r in batches[arm]} != expected or len(batches[arm]) != len(expected):
            raise ValueError('complete uniquely numbered arms required')
    for text, arms in [('aquinas', ('a', 'b2')), ('astronomy', ('b',))]:
        for section in range(1, 13):
            for component, numbers, need in [('qa', range(1, 67), 6), ('cn', range(67, 89), 2)]:
                pool = [n for n in numbers if all(record_id(arm, section, n) not in blocked[arm] for arm in arms)]
                prefix = f'20261207|{text}|{section:02}|{component}|'
                chosen = random.Random(prefix + 'holdout').sample(pool, min(need, len(pool)))
                surplus = random.Random(prefix + 'surplus').sample([n for n in numbers if n not in chosen], need-len(chosen))
                for arm in arms:
                    held[arm] += [record_id(arm, section, n) for n in chosen]
                    dropped[arm] += [record_id(arm, section, n) for n in surplus]
    return dict(held=held, dropped=dropped, surprise_eligible=all(len(v) >= 72 for v in held.values()))


def worked_letters(rows, calibration=False):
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
    choices = [('right', row['right'])] + [(f'wrong-{i}', t) for i, t in enumerate(row['wrong'], 1)]
    random.Random(f'20261207|recall|{source}|{row["number"]}').shuffle(choices)
    result = []
    for turn in range(4):
        order = choices[turn:] + choices[:turn]
        result.append(dict(number=row['number'], order=turn, question=row['question'],
                           options=dict(zip('ABCD', [t for _, t in order])),
                           right='ABCD'[next(i for i, (k, _) in enumerate(order) if k == 'right')]))
    return result


def item_pieces(kind, row):
    if kind == 'recall':
        return [row['question'], row['right'], *row['wrong']]
    if kind == 'apply':
        return [row['text']]
    if kind == 'probe':
        return [row['rejected'], row['held']]
    raise ValueError('unknown item kind')


def item_presentation(kind, rows, source=None):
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


def overlap_flags(kind, items, restatements, worked=(), run=6, ratio=.50):
    references = [(r['id'], pieces(r)) for r in restatements]
    if kind == 'apply':
        references += [(r['id'], [r['user'], r['assistant']]) for r in worked]
    flags = {}
    for row in items:
        # Probe statements are separate items, never joined for a run or ratio.
        views = [[p] for p in item_pieces(kind, row)] if kind == 'probe' else [item_pieces(kind, row)]
        matches = sorted({ident for ident, text in references if any(linked(view, text, run, ratio) for view in views)})
        if matches:
            flags[row['number']] = matches
    return flags


def form_fails(mark, key):
    return mark['form'] is True and mark['guess'] == key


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


def fidelity_numbers(text, section):
    if text not in ('aquinas', 'astronomy'):
        raise ValueError('text must be aquinas or astronomy; partners share the draw')
    qa = sorted(range(1, 67), key=lambda n: (digest(f'amendment5-fidelity|{text}|{section:02}|{n}'), n))[:22]
    return qa + list(range(67, 89))


def fidelity_pass(failures, total=22):
    return total > 0 and failures <= .05 * total


def calibration_numbers(section):
    if section == 8:
        return list(range(1, 89))
    if section in (7, 9):
        return [n for start in range(1, 67, 6) for n in (start, start+1)] + list(range(67, 71))
    raise ValueError('calibration uses sections 07, 08 and 09 only')


def calibration_free(links, numbers):
    blocked = {arm: {ident for pair in links[arm] for ident in pair} for arm in ARMS}
    free = {}
    for text, arms in [('aquinas', ('a', 'b2')), ('astronomy', ('b',))]:
        for component, ns, floor in [('qa', range(1, 67), 12), ('cn', range(67, 89), 4)]:
            pool = [n for n in ns if n in numbers and all(record_id(a, 8, n) not in blocked[a] for a in arms)]
            free[text, component] = dict(numbers=pool, passes=len(pool) >= floor)
    return free


def calibration_link_sample(links):
    pairs = {tuple(sorted(p)) for p in links if any('-08-' in ident for ident in p)}
    return sorted(pairs, key=lambda p: (digest('amendment5-links|' + '|'.join(p)), p))[:40]


def calibration_link_action(passes, run=6, different=0, read=0):
    if passes:
        return 'KEEP_LIMIT'
    if run == 6 and (not read or different <= read/2):
        return 'AMEND_BRIEF'
    return {6: (7, .55), 7: (8, .60), 8: 'STOP_FOR_AMENDMENT'}[run]


def calibration_verdict(records, worked_disagreements, astronomy_free_qa, astronomy_free_cn, repeated=False):
    """Records carry delivered form and attached reader verdict/notes. Count them here."""
    if not records or not set(records) <= set(ARMS):
        raise ValueError('known calibration arms required')
    report = {}
    for arm, rows in records.items():
        if len(rows) != 140 or any(r.get('verdict') not in ('PASS', 'FAIL') or
                                  not isinstance(r.get('notes'), list) or
                                  not set(r['notes']) <= {'PADDING', 'CIRCLE'} for r in rows):
            raise ValueError('140 records with reader verdict and notes required per arm')
        terms = [r for r in rows if r['form'] == 'TERM']
        circle = sum('CIRCLE' in r['notes'] for r in terms)
        padding = sum('PADDING' in r['notes'] for r in rows)
        report[arm] = dict(fidelity_failures=sum(r['verdict'] == 'FAIL' for r in rows),
                           padding=padding, padding_share=padding/140, term_records=len(terms),
                           circle_term=circle, circle_other=sum('CIRCLE' in r['notes'] for r in rows if r['form'] != 'TERM'),
                           circle_share=circle/len(terms) if terms else None,
                           circle_note='' if terms else 'No TERM record delivered; CIRCLE share not worked out.')
    action = 'PASS_RECORDED_CHECKS'
    if astronomy_free_qa < 5 or astronomy_free_cn < 2:
        action = 'AMEND_CASE_CAP'
    if any(x['padding_share'] > .1 or x['circle_share'] is not None and x['circle_share'] > .1 for x in report.values()) or worked_disagreements > 2:
        action = 'AMEND_BRIEF'
    if any(x['fidelity_failures'] > 7 for x in report.values()):
        action = 'STOP_FOR_AMENDMENT' if repeated else 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE'
    return dict(action=action, arms=report)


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


def token_targets(calibration_a):
    return {component: {k: statistics.mean(r[k] for r in rows) for k in ('scored', 'user')}
            for component, rows in calibration_a.items()}


def target_feedback(rows, target):
    output = {}
    for part in ('scored', 'user'):
        mean = statistics.mean(r[part] for r in rows)
        share = (mean-target[part])/target[part]
        if abs(share) > .03 + 1e-12:
            output[part] = dict(code='TOO LONG' if share > 0 else 'TOO SHORT', share=abs(share))
    return output


def token_revision_batches(batches, targets, component, only_user=False):
    part = 'user' if only_user else 'scored'
    ranked = sorted(batches, key=lambda b: (-abs(statistics.mean(r[part] for r in b['rows']) -
                    targets[component][part])/targets[component][part], ARMS.index(b['arm']), b['section']))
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


def corpus_files(paths):
    from pathlib import Path
    names = [Path(p).name for p in paths]
    if len(names) != len(CORPUS_FILES) or set(names) != set(CORPUS_FILES):
        raise ValueError('corpus inputs must match the explicit allowlist; public apply/probe items never enter')
    by_name = dict(zip(names, paths))
    return [by_name[n] for n in CORPUS_FILES]
