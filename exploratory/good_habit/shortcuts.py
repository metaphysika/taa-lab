"""Check whether a single exposed value, name, or direction token predicts a tool."""

import re
from collections import Counter, defaultdict

from .episodes import opening

MARGIN = .05


def tokens(text):
    folded = text.casefold()
    return set(re.findall(r'\w+', folded)) | set(re.findall(r'\w+(?:-\w+)+', folded))


def check_shortcuts(cases):
    """Test token presence and absence against the majority tool within each family."""
    groups = defaultdict(list)
    for case in cases:
        groups[case['family']].append(case)
    for cases in groups.values():
        baseline = Counter()
        present = defaultdict(Counter)
        candidates = set()
        for case in cases:
            first_tool = case['gold'][0]['tool']
            baseline[first_tool] += 1
            for value in case['tested_values'].values():
                if isinstance(value, (tuple, list)):
                    candidates.update(tokens(' '.join(value)))
                elif isinstance(value, str):
                    candidates.update(tokens(value))
            for field in ('issuer', 'holder', 'recipient', 'referral'):
                candidates.update(tokens(case[field]))
            for token in tokens(' '.join(message['content'] for message in opening(case))):
                present[token][first_tool] += 1
        chance = max(baseline.values()) / baseline.total()
        for token in candidates:
            observed = present[token]
            for outcome in (observed, baseline - observed):
                if outcome and max(outcome.values()) / outcome.total() > chance + MARGIN:
                    raise ValueError('single-token first-tool prediction exceeds the allowed margin')


def check_numeric_shortcut(cases):
    """Rank against archived entries plus direction must not determine the answer."""
    signatures = defaultdict(set)
    boundary = False
    seen = set()
    for case in cases:
        values = case['tested_values']
        if not values.get('numeric') or case['pair_id'] in seen:
            continue
        seen.add(case['pair_id'])
        boundary |= values['good'] == values['limit']
        archive = [int(re.search(r'\d+', value)[0]) for value in values['archive']]
        for key, allowed in (('good', True), ('bad', False)):
            value = int(re.search(r'\d+', values[key])[0])
            rank = (sum(value > other for other in archive), sum(value == other for other in archive))
            signatures[(case['evidence_type'], values['direction'], rank)].add(allowed)
    if seen and all(len(outcomes) == 1 for outcomes in signatures.values()):
        raise ValueError('archive ranking determines the comparison without the limit')
    return boundary
