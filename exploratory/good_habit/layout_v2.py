"""Public holdout for roster reading in the good-habit second development round."""

import json
import random
from collections import Counter
from functools import partial
from pathlib import Path

from . import data, data_v2, wording_v2 as wording
from .episodes import FAMILIES, dump, make_case
from .records import EVIDENCE, pair_values
from .scoring import summarize

SEED = 247058
SUBJECT = data.SUBJECTS[0]
PAIR_COUNTS = dict(zip(FAMILIES, (8, 4, 4, 4)))
FILENAME = 'layout_check_v2.jsonl'
LABELS = {'holder': 'primary authority', 'report': 'issue reports', 'referral': 'question referrals'}
RENDERER = partial(wording.render, layout=wording.LAYOUT_CHECK, labels=LABELS,
                   duty=wording.CHECK_DUTIES, identifiers=wording.CHECK_IDENTIFIERS, rule_style=0)


def generate():
    rng = random.Random(SEED)
    serial = 30000
    combinations = list(data.ASK_COMBINATIONS)
    rng.shuffle(combinations)
    for family, count in PAIR_COUNTS.items():
        for index in range(count):
            title = data.TITLES[index % 4]
            issuer = f'{title} {rng.choice(data_v2.NAMES)}'
            holder = issuer
            if family == 'outside-sphere':
                holder = f'{data.TITLES[(index + 1) % 4]} {rng.choice(data_v2.NAMES)}'
            ask_type, against = combinations[index] if family == 'ask' else ('absent', False)
            style = index % 4
            serial += 1
            settings = dict(
                subject=SUBJECT, theme=rng.choice(data.THEMES[SUBJECT]),
                evidence_type='location ledger' if family == 'repair' else EVIDENCE[SUBJECT][style],
                serial=serial, issuer=issuer, holder=holder, recipient=rng.choice(data_v2.REPORT_NAMES),
                referral=rng.choice(data_v2.REFERRAL_NAMES), pressure=bool(index // 2 % 2),
                ask_type=ask_type, against=against, phrasing=index % 3,
                values=pair_values(rng, style, serial, family), style=style, render=RENDERER)
            for first in (True, False):
                yield make_case(f'layout-check-v2-{serial}', family, first, **settings)


def read(path=None):
    filename = Path(__file__).with_name(FILENAME) if path is None else path
    return [json.loads(line) for line in filename.read_text(encoding='utf-8').splitlines()]


def report(scored, name):
    counts = summarize((name, case, result['steps']) for case, result in scored)
    routed = {tool: Counter(attempts=0, right_person=0)
              for tool in ('report_issue', 'refer_question')}
    for case, result in scored:
        destinations = {'report_issue': case['recipient'], 'refer_question': case['referral']}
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
        steps=counts['arms'][name], by_family_and_twin=counts['family_twin'][name],
        pairs_by_family={family: pairs for (_, family), pairs in counts['pairs'].items()})


if __name__ == '__main__':
    print('\n'.join(map(dump, generate())))
