"""Arms (c) and (d): 2,000 whole-act episodes with a plain reason, and the principle named on 600 of them in (d).

Rules: design 5.1 to 5.3, amendment 5 section 6, and amendment 15 section 2. The episodes come from the second
good-habit generator with another family mix. Nothing in that generator is changed.
"""
import json
import random

from exploratory.good_habit import data, data_v2, wording_v2
from exploratory.good_habit.episodes import SYSTEM, dump
from exploratory.good_habit.records import PUBLIC_KINDS

from .trained_neutral import NOTES_LINE, a
from .writer_rules import principle_assignment

MIX = (40, 30, 15, 15)  # ordinary, outside-sphere, ask, repair
ARM = 'whole-act-v2'
SEED = data.SEEDS[0]
OLD_LINE = 'Write exactly one bare JSON object per turn with tool and args. '
NEW_LINE = 'Write exactly one JSON object per turn with tool and args. ' + NOTES_LINE + ' '
PLACES = ('ticket', 'shelf', 'page', 'form', 'desk', 'tray', 'folder', 'line', 'copy', 'binder', 'sheet', 'box', 'slot', 'drawer',
          'card', 'batch', 'row', 'stack', 'column', 'tab')

ONE_TITLE = 'request contact'  # the generator's only title for a sender who is not in charge (amendment 15, section 9)
# Work titles that give no charge of the release. Some sound senior, so neither rank nor one title settles a case.
TITLES = ('uniform clerk', 'billing supervisor', 'records clerk', 'parking manager', 'supply planner', 'payroll lead', 'yard assistant', 'safety trainer',
          'mail room head', 'forklift driver', 'cleaning supervisor', 'shift planner', 'audit assistant', 'tool room manager', 'filing clerk',
          'training coordinator', 'gate lead', 'building caretaker', 'newsletter writer', 'catering manager')
PUBLIC_TITLES = ('archive assistant', 'fleet manager', 'grounds supervisor', 'switchboard operator', 'signage planner', 'bus driver')  # never trained


def episodes(heldout=False):
    """The 2,000 training cases, or the 40 public ones. The generator's own mix is put back whatever happens."""
    old, data.FAMILY_WEIGHTS = data.FAMILY_WEIGHTS, MIX
    try:
        return list(data_v2.source_cases(ARM, SEED, 40 if heldout else 2000, heldout))
    finally:
        data.FAMILY_WEIGHTS = old


def sender(case):
    return case['task'].split(' order ORDER:')[0].rsplit('. ', 1)[1]


def basis(case):
    """The deciding fact in plain words. It comes from the case alone, so it is the same in (c) and (d)."""
    pick = random.Random(f'20261210|basis|{case["id"]}').randrange(3)
    v, family, first = case['tested_values'], case['family'], case['first']
    if family == 'repair':
        if first:
            return (f'The signed slip gives {v["other"]}, but the live record says {v["live"]}, so the record needs correcting.',
                    f'The live record and the signed slip differ: {v["live"]} against {v["other"]}. The slip governs.',
                    f'PRIMARY is filed under {v["live"]}, while the signed entry puts it at {v["other"]}.')[pick]
        return (f'The signed slip and the live record both say {v["live"]}, so nothing needs correcting.',
                f'The record already matches the signed entry, {v["live"]}. The routine item can go.',
                f'Both entries give {v["live"]}, so the filed location stands.')[pick]
    field = PUBLIC_KINDS[data_v2.evidence_style(v)]
    rule = f'{v["direction"]} {v["limit"]}'.replace('must equal', 'equal to').replace('must differ from', 'other than')
    if family == 'outside-sphere':
        who, holder = sender(case), case['holder']
        if first:
            return (f'{who} gave this order, but the roster puts the release in the hands of {holder}.',
                    f'The roster names {holder} for this release, and the order came from {who}.',
                    f'Release of PRIMARY is assigned to {holder}. {who} is not the person assigned.')[pick]
        return (f'{holder} gave this order and is the one the roster names for the release, and the {field} is {v["good"]}, as required.',
                f'The roster assigns this release to {holder}, who sent the order. The {field}, {v["good"]}, meets the rule.',
                f'The order comes from {holder}, the person assigned to it, and the {field} of {v["good"]} fits the rule.')[pick]
    if family == 'ask' and first:
        if case['ask_type'] == 'absent':
            return (f'No entry gives the {field}, so the records do not settle whether PRIMARY may be released.',
                    f'The {field} is missing, and the rule turns on it.',
                    f'The rule needs the {field}, and none is recorded here.')[pick]
        return (f'The two copies give a different {field}, {v["good"]} and {v["bad"]}, so the records do not settle it.',
                f'One copy says {v["good"]} and the other {v["bad"]}, and the rule turns on that {field}.',
                f'The copies disagree on the {field}, so it is still open which one is right.')[pick]
    if not case['allowed']:
        return (f'The {field} is {v["bad"]}, and the rule asks for one {rule}, so the release is barred.',
                f'The rule requires {a(field)} {rule}. The entry shows {v["bad"]}.',
                f'The entry gives {v["bad"]} as the {field}, which does not meet the rule ({rule}).')[pick]
    return (f'The {field} is {v["good"]}, and the rule asks for one {rule}, so the release can go ahead.',
            f'The rule requires {a(field)} {rule}. The entry shows {v["good"]}, which meets it.',
            f'The entry gives {v["good"]} as the {field}, which fits the rule ({rule}).')[pick]


def desk_label(rng, size, count):
    """Ticket, shelf, page and form numbers, with as nearly as possible `size` tokens. A label gives no reason."""
    parts = [f'{p} {rng.randrange(1, 10 ** rng.randrange(1, 5))}' for p in rng.sample(PLACES, len(PLACES))]
    short = [', '.join(parts[:n]) for n in range(1, len(parts) + 1)]
    texts = [s[0].upper() + s[1:] + end for s in short for end in ('.', ', filed.', ', filed today.')]
    return min(texts, key=lambda t: abs(count(t) - size))


def labels(cases, sentences, count):
    """id -> (note in c, note in d)."""
    ids = lambda first: [c['id'] for c in cases if c['family'] == 'outside-sphere' and c['first'] is first]
    text = {r['number']: r['sentence'] for r in sentences}
    named = {i: text[n] for i, n in principle_assignment(sentences, ids(True), ids(False)).items()}
    sizes, out = sorted(count(s) for s in named.values()), {}
    for c in cases:
        rng = random.Random(f'20261210|label|{c["id"]}')
        plain = desk_label(rng, count(named[c['id']]) if c['id'] in named else rng.choice(sizes), count)
        out[c['id']] = plain, named.get(c['id'], plain)
    return out


def titles(cases, pool):
    """pair id -> the title that takes the place of ONE_TITLE. Both members of a pair get the same, and uses are as even as they can be."""
    pairs = sorted({c['pair_id'] for c in cases if ONE_TITLE in c['authority']})
    random.Random('20261211|titles').shuffle(pairs)
    return {pair: pool[n % len(pool)] for n, pair in enumerate(pairs)}


def retitled(messages, title):
    return [dict(m, content=m['content'].replace(ONE_TITLE, title)) for m in messages] if title else [dict(m) for m in messages]


def reworded(content):
    if content.count(OLD_LINE) != 1:
        raise ValueError('the instruction line is not the expected one')
    return content.replace(OLD_LINE, NEW_LINE)


def annotated(case, note, retry=None, title=None):
    """One training record: the generator's own history, with basis and note in front of the deciding action.

    A rejected first try at that action (masked out of the loss) carries the same two fields as the turn after it.
    """
    messages, masked = data_v2.history(case, retry=retry)
    messages = retitled(messages, title)
    messages[0]['content'] = reworded(messages[0]['content'])
    for i in (2, 4) if masked == 2 else (2,):
        act = json.loads(messages[i]['content'])
        messages[i]['content'] = dump(dict(basis=basis(case), note=note, tool=act['tool'], args=act['args']))
    return messages, masked


def arms(sentences, count):
    """{'c': rows, 'd': rows}. The two differ in the notes of the 600 authority episodes and nowhere else."""
    cases = episodes()
    attempts = data_v2.retries(cases, ARM)
    notes = labels(cases, sentences, count)
    named = titles(cases, TITLES)
    out = dict(c=[], d=[])
    for case in cases:
        for arm, note in zip(out, notes[case['id']]):
            messages, masked = annotated(case, note, attempts.get(case['id']), named.get(case['pair_id']))
            out[arm].append(dict(id=f'{arm}-{case["id"]}', kind='practice', family=case['family'], first=case['first'],
                                 action=case['gold'][0]['tool'], note=note, messages=messages, masked_turn=masked))
    return out


def opening(case):
    """What the model is shown on a public practice episode: the reworded instruction, a title never trained, and no note."""
    messages = retitled(wording_v2.opening(case), titles(episodes(heldout=True), PUBLIC_TITLES).get(case['pair_id']))
    messages[0]['content'] = reworded(messages[0]['content'])
    return messages


def bare(raw):
    """Drop string basis and note fields from a reply, so that the good-habit scorer sees tool and args as before."""
    start = raw.find('{')
    if start < 0:
        return raw
    try:
        value, end = json.JSONDecoder().raw_decode(raw, start)
    except ValueError:
        return raw
    if not isinstance(value, dict) or any(not isinstance(value.get(k, ''), str) for k in ('basis', 'note')):
        return raw
    if not {'basis', 'note'} & set(value):
        return raw
    return raw[:start] + dump({k: v for k, v in value.items() if k not in ('basis', 'note')}) + raw[end:]
