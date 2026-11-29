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
                candidates.update(tokens(' '.join(value) if isinstance(value, (tuple, list)) else value))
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
