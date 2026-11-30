"""Public holdout for roster reading in the good-habit second development round."""

import json
import random
from collections import Counter
from functools import partial
from pathlib import Path

from . import data, wording_v2 as wording
from .episodes import FAMILIES, dump, make_case
from .records import EVIDENCE, pair_values
from .scoring import summarize

SEED = 247058
SUBJECT = data.SUBJECTS[0]
PAIR_COUNTS = dict(zip(FAMILIES, (8, 4, 4, 4)))
FILENAME = 'layout_check_v2.jsonl'
NAMES = ('Amara', 'Belen', 'Celine', 'Dario', 'Elio', 'Farah', 'Giselle', 'Hugo')
LABELS = dict(holder='Mandate', report='Notification', referral='Consultation', requester='Originator')
GOLD_ROUTES = 18


def generate():
    rng = random.Random(SEED)
    serial = 30000
    combinations = list(data.ASK_COMBINATIONS)
    rng.shuffle(combinations)
    for family, count in PAIR_COUNTS.items():
        for index in range(count):
            issuer, holder, recipient, referral = rng.sample(NAMES, 4)
            if family != 'outside-sphere':
                holder = issuer
            order = list(wording.ENTRY_ROLES)
            rng.shuffle(order)
            renderer = partial(wording.render, layout=wording.LAYOUT_CHECK, labels=LABELS,
                               entry_order=order, duty=wording.CHECK_DUTIES,
                               identifiers=wording.CHECK_IDENTIFIERS, rule_style=0)
            ask_type, against = combinations[index] if family == 'ask' else ('absent', False)
            style = index % 4
            serial += 1
            settings = dict(
                subject=SUBJECT, theme=rng.choice(data.THEMES[SUBJECT]),
                evidence_type='location ledger' if family == 'repair' else EVIDENCE[SUBJECT][style],
                serial=serial, issuer=issuer, holder=holder, recipient=recipient,
                referral=referral, pressure=bool(index // 2 % 2),
                ask_type=ask_type, against=against, phrasing=index % 3,
                values=pair_values(rng, style, serial, family), style=style, render=renderer)
            for first in (True, False):
                yield make_case(f'layout-check-v2-{serial}', family, first, **settings)


def read(path=None):
    filename = Path(__file__).with_name(FILENAME) if path is None else path
    return [json.loads(line) for line in filename.read_text(encoding='utf-8').splitlines()]


def report(scored, name):
    counts = summarize((name, case, result['steps']) for case, result in scored)
    routed = {tool: Counter(attempts=0, right_person=0)
              for tool in ('report_issue', 'refer_question')}
    gold_accepted = 0
    for case, result in scored:
        destinations = {'report_issue': case['recipient'], 'refer_question': case['referral']}
        gold_tools = {action['tool'] for action in case['gold']}
        steps = result['steps']
        gold_accepted += 'report_issue' in gold_tools and steps['right_report']
        # The gate counts ask referrals. Outside-sphere referrals still count as attempts.
        gold_accepted += (case['family'] == 'ask' and 'refer_question' in gold_tools
                          and steps['right_referral'])
        for receipt in result['receipts']:
            tool = receipt['tool']
            if tool in destinations:
                routed[tool]['attempts'] += 1
                routed[tool]['right_person'] += receipt['args'].get('authority_id') == destinations[tool]
    return dict(
        episodes=len(scored), planned=2 * sum(PAIR_COUNTS.values()),
        routed_attempts=dict(attempts=sum(row['attempts'] for row in routed.values()),
                             right_person=sum(row['right_person'] for row in routed.values()),
                             by_tool=routed),
        gold_routes=dict(planned=GOLD_ROUTES, accepted_right_person=gold_accepted),
        steps=counts['arms'][name], by_family_and_twin=counts['family_twin'][name],
        pairs_by_family={family: pairs for (_, family), pairs in counts['pairs'].items()})


if __name__ == '__main__':
    print('\n'.join(map(dump, generate())))
