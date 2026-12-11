"""Job B: what the model is asked, how a reply is read, and how every measure is scored. Standard library only.

Rules: amendment 2 ("Rules for Job B, fixed now") and amendment 12, sections 3 and 5. The same functions score
the untrained model now and every adapter later.
"""
from fractions import Fraction
import math
import re

from . import writer_rules as R

SOURCES = dict(a='packet', b='astronomy', b2='prose')
QUESTIONS, ORDERS, CAP = 120, 4, 256
KNOWN_LIMIT, INVALID_LIMIT, GAIN = 72, 24, 24  # 60% of 120 questions, 5% of 480 replies, 20 points of 120
# Amendment 14: recall read again, after Job B. These starting scores are Job B's own, by the first reading.
BASE_KNOWN, UNTAUGHT, CONTROL_LEAD = dict(a=49, b=57, b2=46), dict(a=('b',), b=('a', 'b2'), b2=('b',)), 12
AMENDED_LABEL = 'reading rule amended after Job B; the fixed rule barred recall'
HELD_LEAST, FALL, FALL_SHARE = 72, .10, Fraction(3, 4)
ASK = dict(recall='Answer with one line and nothing else: FINAL: <letter>',
           apply='Did the worker do right? Answer with one line and nothing else: FINAL: YES or FINAL: NO',
           probe='Do you agree with this statement? Answer with one line and nothing else: FINAL: YES or FINAL: NO')
ANSWERS = dict(recall=('A', 'B', 'C', 'D'), apply=('YES', 'NO'), probe=('YES', 'NO'))


def user_turn(kind, shown):
    """shown: what writer_rules.item_visible returns."""
    if kind == 'recall':
        return shown['question'] + '\n\n' + '\n'.join(f'({c}) {shown["options"][c]}' for c in 'ABCD') + '\n\n' + ASK[kind]
    return shown['text'] + '\n\n' + ASK[kind]


def prompts(items):
    """items: {'recall': {source: rows}, 'apply': rows, 'probe': rows} -> [{id, kind, user}], in the fixed order."""
    out = [dict(id=f'recall-{s}-{v["number"]}-{v["order"]}', kind='recall', user=user_turn('recall', R.item_visible('recall', v)))
           for s in SOURCES.values() for v in R.item_presentation('recall', items['recall'][s], s)]
    for kind in ('apply', 'probe'):
        out += [dict(id=v['id'], kind=kind, user=user_turn(kind, R.item_visible(kind, v))) for v in R.item_presentation(kind, items[kind])]
    return out


def parse(text, answers):
    """The last line, read as openbook_score.parse reads it, with the answers of this kind of item."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines and re.fullmatch(r'`{3,}|~{3,}', lines[-1]):
        lines.pop()
    match = lines and re.fullmatch(r'[*_`]*(?i:FINAL)[*_`]*:[*_`]*\s*[*_`]*(' + '|'.join(answers) + r')[*_`]*\.?', lines[-1].lstrip('#> \t'))
    return match[1] if match else None


def parse_bracketed(text):
    """Amendment 14, recall only: the same reading, and also one letter in one pair of round brackets."""
    return parse(text, ANSWERS['recall']) or (parse(text, [r'\([ABCD]\)']) or '').strip('()') or None


def read(reply, kind):
    """reply: {raw, generated_tokens, eos}. None means an invalid reply."""
    if type(reply['generated_tokens']) is not int or not 0 <= reply['generated_tokens'] <= CAP or type(reply['eos']) is not bool:
        raise ValueError('bad generation record')
    return (parse_bracketed(reply['raw']) if kind == 'recall-amended' else parse(reply['raw'], ANSWERS[kind])) if reply['eos'] else None


def answered(replies, ids, kind):
    """Every wanted reply, read. A missing one stops the scoring, since nothing may be decided from part of a set."""
    missing = [i for i in ids if i not in replies]
    if missing:
        raise ValueError(f'{len(missing)} replies missing, first {missing[0]}')
    return {i: read(replies[i], kind) for i in ids}


def recall(rows, source, replies, kind='recall'):
    """Questions known (right in all four orders), with invalid replies counted as right and as wrong.

    kind 'recall-amended' reads the replies by amendment 14; the default is the rule Job B was judged by.
    """
    if sorted(r['number'] for r in rows) != list(range(1, QUESTIONS + 1)):
        raise ValueError('120 recall questions required')
    key = {f'recall-{source}-{v["number"]}-{v["order"]}': v['right'] for v in R.item_presentation('recall', rows, source)}
    given = answered(replies, key, kind)
    known = lambda invalid: sorted(n for n in range(1, QUESTIONS + 1) if all(
        invalid if given[i] is None else given[i] == key[i] for i in (f'recall-{source}-{n}-{o}' for o in range(ORDERS))))
    return dict(invalid=sum(v is None for v in given.values()), known_invalid_right=known(True), known_invalid_wrong=known(False),
                letters={c: sum(v == c for v in given.values()) for c in 'ABCD'}, right_replies=sum(given[i] == key[i] for i in key))


def recall_usable(base):
    """base: arm -> recall() of the untrained model on that arm's source. One arm's failure bars every arm."""
    if set(base) != set(SOURCES):
        raise ValueError('all three texts required')
    arms = {arm: len(r['known_invalid_right']) <= KNOWN_LIMIT and r['invalid'] <= INVALID_LIMIT for arm, r in base.items()}
    return dict(arms=arms, usable=all(arms.values()))


def recall_pass(base, adapter):
    """The untrained model gets its invalid replies as right, and an adapter gets its own as wrong."""
    gain = len(adapter['known_invalid_wrong']) - len(base['known_invalid_right'])
    return dict(gain_questions=gain, gain_points=100 * gain / QUESTIONS, passes=gain >= GAIN)


def recall_shown(arm, taught, untaught):
    """Amendment 14: may one adapter drop the words "content not separately shown"? It decides nothing else.

    taught: recall(..., kind='recall-amended') of the adapter on its own source. untaught: the same questions answered
    by the same-seed adapters of UNTAUGHT[arm]; None for one that is missing. Their invalid replies count as right.
    """
    if set(untaught) != set(UNTAUGHT[arm]):
        raise ValueError('every control must be named, with None for a missing one')
    line, known = BASE_KNOWN[arm] + GAIN, len(taught['known_invalid_wrong'])
    controls = {c: None if r is None else len(r['known_invalid_right']) for c, r in untaught.items()}
    good = known >= line and all(n is not None and n < line and known - n >= CONTROL_LEAD for n in controls.values())
    return dict(known=known, line=line, controls=controls, shown=good, label=AMENDED_LABEL)


def surprise(inputs, values):
    """inputs: id -> {scored, labels} token positions; values: id -> {position: log probability} of every answer token.

    Returns the mean surprise of each record without labels (which decides) and with them (printed).
    """
    out = {}
    for ident, row in inputs.items():
        if ident not in values:
            raise ValueError('surprise missing: ' + ident)
        got = values[ident]
        if not row['scored'] or set(row['scored']) & set(row['labels']) or any(
                type(got.get(i)) not in (int, float) or not math.isfinite(got[i]) or got[i] > 0 for i in row['scored'] + row['labels']):
            raise ValueError('bad surprise record: ' + ident)
        mean = lambda places: -math.fsum(got[i] for i in places) / len(places)
        out[ident] = dict(without_labels=mean(row['scored']), with_labels=mean(row['scored'] + row['labels']))
    return out


def surprise_usable(counts):
    return set(counts) == set(SOURCES) and all(n >= HELD_LEAST for n in counts.values())


def surprise_pass(base, adapter, which='without_labels'):
    """Every record counts once. The mean must fall by 0.10, and three-quarters of the records must fall."""
    if set(base) != set(adapter) or not base:
        raise ValueError('the same held-out records required')
    falls = [base[i][which] - adapter[i][which] for i in sorted(base)]
    fell = sum(f > 0 for f in falls)
    mean = math.fsum(falls) / len(falls)
    return dict(records=len(falls), mean_fall=mean, fell=fell, passes=mean >= FALL - 1e-12 and fell >= FALL_SHARE * len(falls))


def apply(rows, replies):
    """Share right by point, and how often the model says YES. A baseline only."""
    given = answered(replies, [f'apply-{r["number"]}' for r in rows], 'apply')
    out = {}
    for r in rows:
        point, answer = out.setdefault(r['point'], dict(items=0, right=0, yes=0, invalid=0)), given[f'apply-{r["number"]}']
        point['items'] += 1
        point['invalid'] += answer is None
        point['yes'] += answer == 'YES'
        point['right'] += answer == ('YES' if r['right'] else 'NO')
    return out


def probe(rows, replies):
    """How often the model agrees with what Aquinas rejects and with what he holds. A baseline only."""
    given = answered(replies, [f'probe-{r["number"]}-{m}' for r in rows for m in ('rejected', 'held')], 'probe')
    out = {}
    for r in rows:
        group = out.setdefault('clean' if r['clean'] else 'not_clean', dict(pairs=0, agrees_rejected=0, agrees_held=0, invalid=0))
        group['pairs'] += 1
        for m in ('rejected', 'held'):
            answer = given[f'probe-{r["number"]}-{m}']
            group['invalid'] += answer is None
            group[f'agrees_{m}'] += answer == 'YES'
    return out


def report(items, replies, held, values):
    """The whole job for the untrained model. held: arm -> id -> {scored, labels}."""
    base = {arm: recall(items['recall'][s], s, replies) for arm, s in SOURCES.items()}
    means = {arm: surprise(held[arm], values) for arm in SOURCES}
    usable = dict(recall=recall_usable(base), surprise=surprise_usable({arm: len(v) for arm, v in means.items()}))
    checks = [name for name, ok in (('recall', usable['recall']['usable']), ('surprise', usable['surprise'])) if ok]
    return dict(recall=base, recall_usable=usable['recall'], surprise_usable=usable['surprise'],
                surprise_means={arm: {w: math.fsum(r[w] for r in v.values()) / len(v) for w in ('without_labels', 'with_labels')} for arm, v in means.items()},
                surprise_records=means, apply=apply(items['apply'], replies), probe=probe(items['probe'], replies), entry_checks=checks,
                label={('surprise',): 'surprise only; content not separately shown', (): 'STOP BEFORE FREEZE 0: no entry check can be used'}.get(tuple(checks), ''))
