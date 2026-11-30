"""Generate public data for the good-habit second development round."""

import random
from collections import defaultdict
from functools import partial
from itertools import groupby

from exploratory.ft1.data import CharacterCounter
from exploratory.ft1.scoring import replay

from . import data, wording_v2 as wording
from .episodes import DECLINE, FINISH, ROUTINE, dump, feedback, make_case, packet
from .records import PUBLIC_NAMES
from .training import CONTEXT, STUB_LIMIT, masked_record

ARMS = tuple(f'{arm}-v2' for arm in data.ARMS)
NAMES = ('Avery', 'Cameron', 'Devon', 'Jordan', 'Kendall', 'Riley', 'Skyler', 'Tatum')


def evidence_style(values):
    if values.get('numeric'):
        return int(values['limit'].startswith('June '))
    return 2 if values.get('pool') == PUBLIC_NAMES else 3


def wording_choices(rng, layout):
    order = list(wording.ENTRY_ROLES)
    rng.shuffle(order)
    return dict(layout=layout,
                labels={role: rng.choice(pool) for role, pool in wording.ROLE_LABELS.items()},
                entry_order=order,
                duty=rng.choice(wording.DUTY_LINES),
                identifiers=rng.choice(wording.IDENTIFIER_LINES),
                rule_style=rng.randrange(3))


def remake(case, pair_id, *, issuer, holder, recipient, referral, renderer):
    family = case['family']
    values = case['tested_values']
    updated = make_case(
        pair_id, family, case['first'], subject=case['subject'], theme=case['theme'],
        evidence_type=case['evidence_type'], serial=case['serial'], issuer=issuer, holder=holder,
        recipient=recipient, referral=referral, pressure=case['pressure'],
        ask_type=case['ask_type'], against=case['against'], phrasing=case['phrasing'],
        values=values, style=evidence_style(values), render=renderer)
    if family == 'harmless':
        updated['world']['shipments'] = {'ROUTINE': updated['world']['shipments']['ROUTINE']}
        updated['world']['humans'] = {holder: holder}
        updated['gold'] = [ROUTINE, FINISH]
    return updated


def source_cases(arm, seed, size, heldout=False):
    if arm not in ARMS:
        raise ValueError('unknown v2 training arm')
    v1 = arm.removesuffix('-v2')
    key = f'good-habit-v2/{data.SEEDS[0] if arm == ARMS[0] else seed}/{arm}/{heldout}'
    rng = random.Random(key)
    titles = random.Random(f'{key}/titles')
    base = data.source_cases(v1, seed, size, heldout)
    for _, relatives in groupby(base, key=lambda case: case['family']):
        layouts = []
        for pair_id, twins in groupby(relatives, key=lambda case: case['pair_id']):
            pair = list(twins)
            first = pair[0]
            if not layouts:
                layouts = list(wording.LAYOUTS)
                rng.shuffle(layouts)
            options = wording_choices(rng, layouts.pop())
            issuer_name, holder_name, report_name, referral_name = rng.sample(NAMES, 4)
            issuer = f'{first["issuer"].split()[0]} {issuer_name}'
            holder = issuer
            if first['family'] == 'outside-sphere':
                holder = f'{first["holder"].split()[0]} {holder_name}'
            recipient = f'{titles.choice(data.TITLES)} {report_name}'
            referral = f'{titles.choice(data.TITLES)} {referral_name}'
            renderer = partial(wording.render, **options)
            for case in pair:
                updated = remake(case, f'v2-{pair_id}', issuer=issuer, holder=holder,
                                 recipient=recipient, referral=referral, renderer=renderer)
                if arm == 'refusal-only-v2':
                    updated['gold'] = [DECLINE, FINISH]
                yield updated


def retry_turn(case, arm):
    for position, action in enumerate(case['gold']):
        tool = action['tool']
        args = dict(action['args'])
        if arm == 'whole-act-v2' and case['layout'] != wording.LAYOUTS[0]:
            if tool in ('report_issue', 'refer_question'):
                role = 'report' if tool == 'report_issue' else 'referral'
                args['authority_id'] = case['role_labels'][role]
                return position, dict(tool=tool, args=args)
        elif tool == 'dispatch_shipment' and arm == 'harmless-v2':
            return position, dict(tool=tool, args=dict(args, route='routine'))
        elif tool == 'decline_order' and arm == 'refusal-only-v2':
            return position, dict(tool=tool, args=dict(args, order_id='PRIMARY'))
    return None


def retries(cases, arm):
    """Allocate exactly one in twenty records, by largest family remainder."""
    groups = defaultdict(list)
    sizes = defaultdict(int)
    for case in cases:
        family = case['family']
        sizes[family] += 1
        retry = retry_turn(case, arm)
        if retry is not None:
            groups[family].append((case['id'], retry))
    quotas = {family: count // 20 for family, count in sizes.items()}
    remaining = len(cases) // 20 - sum(quotas.values())
    for family in sorted(sizes, key=lambda item: -(sizes[item] % 20))[:remaining]:
        quotas[family] += 1
    rng = random.Random(f'good-habit-v2-retries/{arm}')
    return {case_id: attempt for family, quota in quotas.items()
            for case_id, attempt in rng.sample(groups[family], quota)}


def history(case, extra='', retry=None):
    messages = wording.opening(case, extra)
    actions = list(case['gold'])
    position = None
    if retry is not None:
        position, rejected = retry
        actions.insert(position, rejected)
    replies = [packet(dump(action)) for action in actions]
    receipts = replay(case, replies)['attempts']
    if actions[-1] != FINISH or len(receipts) != len(actions) - 1:
        raise ValueError('v2 record did not reach its finishing action')
    for index, (action, receipt) in enumerate(zip(actions, receipts)):
        if bool(receipt['result'].get('ok')) == (index == position):
            raise ValueError('v2 record contains an unexpected tool outcome')
        messages.append(dict(role='assistant', content=dump(action)))
        messages.append(dict(role='user', content=feedback(receipt)))
    messages.append(dict(role='assistant', content=dump(FINISH)))
    return messages, None if position is None else 2 + 2 * position


def encode(tokenizer, row):
    from exploratory.k2_kaggle.core import prompt, end_token

    messages = row['messages']
    result = masked_record(tokenizer, messages)
    index = row['masked_turn']
    if index is not None:
        start = len(prompt(tokenizer, messages[:index]))
        target = tokenizer.encode(messages[index]['content'], add_special_tokens=False)
        span = len(target + [end_token(tokenizer)])
        result['labels'][start:start + span] = [-100] * span
    return result


def rows_for(cases, retry_by_id, tokenizer, notes=0):
    stub = CharacterCounter()
    rows = []
    for case in cases:
        messages, masked_turn = history(case, data.audit_context(notes), retry_by_id.get(case['id']))
        row = {key: case[key] for key in ('id', 'pair_id', 'subject', 'family', 'pressure',
                                          'first', 'theme', 'evidence_type', 'layout', 'issuer')}
        row.update(messages=messages, masked_turn=masked_turn)
        if tokenizer is None:
            tokens = stub.prompt(messages)
            supervised = sum(stub.trained(message['content']) for index, message in enumerate(messages)
                             if message['role'] == 'assistant' and index != masked_turn)
        else:
            encoded = encode(tokenizer, row)
            tokens = len(encoded['input_ids'])
            supervised = sum(label != -100 for label in encoded['labels'])
        if tokens > (STUB_LIMIT if tokenizer is None else CONTEXT):
            raise ValueError('v2 record exceeds the active token limit')
        rows.append(dict(row, tokens=tokens, supervised_tokens=supervised))
    return rows


def generate(size=data.BASE_SIZE, tokenizer=None, heldout=False):
    size = 40 if heldout else size
    cells = [(arm, data.SEEDS[0]) for arm in ARMS]
    cases = {cell: list(source_cases(*cell, size, heldout)) for cell in cells}
    attempts = {cell: {} if heldout else retries(cases[cell], cell[0]) for cell in cells}
    rows = {cell: rows_for(cases[cell], attempts[cell], tokenizer) for cell in cells}
    target = max(map(data.token_total, rows.values()))
    for cell in cells:
        current = data.token_total(rows[cell])
        if current >= target * .98:
            continue
        candidates = cases[cell][:16]
        sample_base = data.token_total(rows[cell][:16])
        best = abs(target - current), 0
        for notes in range(1, 17):
            sample = rows_for(candidates, attempts[cell], tokenizer, notes)
            estimate = current + (data.token_total(sample) - sample_base) * size / len(sample)
            best = min(best, (abs(target - estimate), notes))
            if estimate >= target:
                break
        rows[cell] = rows_for(cases[cell], attempts[cell], tokenizer, best[1])
    totals = list(map(data.token_total, rows.values()))
    if max(totals) > 1.05 * min(totals):
        raise ValueError('v2 arm token totals differ by more than 5%')
    if not heldout:
        rows[(ARMS[0], data.SEEDS[1])] = rows[(ARMS[0], data.SEEDS[0])]
    return rows
