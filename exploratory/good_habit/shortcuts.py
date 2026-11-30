"""Check whether single tokens or limit-free numeric rules predict the answer."""

import re
from collections import Counter, defaultdict

from .episodes import opening

MARGIN = .05
NUMERIC_RULE_LIMIT = .60
SMALL_FAMILY_NUMERIC_MIN_COUNT = 4
OBSERVED_RANGE_MIN_PAIRS = 10


def tokens(text):
    folded = text.casefold()
    return set(re.findall(r'\w+', folded)) | set(re.findall(r'\w+(?:-\w+)+', folded))


def check_shortcuts(cases):
    """Test single-token decision-stump accuracy against majority tool within each family."""
    groups = defaultdict(list)
    for case in cases:
        groups[case['family']].append(case)
    for group in groups.values():
        baseline = Counter()
        present = defaultdict(Counter)
        non_numeric_candidates = set()
        numeric_candidates = set()
        for case in group:
            first_tool = case['gold'][0]['tool']
            baseline[first_tool] += 1
            tested = case['tested_values']
            is_numeric = bool(tested.get('numeric'))
            for key, value in tested.items():
                if key == 'numeric':
                    continue
                target = (numeric_candidates
                          if is_numeric and key in ('limit', 'good', 'bad', 'domain', 'archive')
                          else non_numeric_candidates)
                if isinstance(value, (tuple, list)):
                    target.update(tokens(' '.join(map(str, value))))
                elif isinstance(value, str):
                    target.update(tokens(value))
            for field in ('issuer', 'holder', 'recipient', 'referral'):
                non_numeric_candidates.update(tokens(case[field]))
            for token in tokens(' '.join(message['content'] for message in opening(case))):
                present[token][first_tool] += 1
        total = baseline.total()
        chance = max(baseline.values()) / total
        numeric_only = numeric_candidates - non_numeric_candidates
        for token in non_numeric_candidates | numeric_only:
            observed = present[token]
            if not observed:
                continue
            if token in numeric_only and total < 100 and observed.total() < SMALL_FAMILY_NUMERIC_MIN_COUNT:
                continue
            absent = baseline - observed
            accuracy = (max(observed.values()) + max(absent.values(), default=0)) / total
            if accuracy > chance + MARGIN:
                raise ValueError('single-token first-tool prediction exceeds the allowed margin')


def _best_bucket_score(items, key_fn):
    buckets = defaultdict(Counter)
    for item in items:
        buckets[key_fn(item)][item['allowed']] += 1
    return sum(max(counts.values()) for counts in buckets.values()) / len(items)


def check_numeric_shortcut(cases, *, limit=NUMERIC_RULE_LIMIT):
    """Score limit-free numeric/date rules (direction, listed rank, range half, combinations)."""
    items = []
    allowed_boundary = False
    not_allowed_boundary = False
    seen = set()
    pair_indices = defaultdict(list)
    for case in cases:
        values = case['tested_values']
        if not values.get('numeric') or case['pair_id'] in seen:
            continue
        seen.add(case['pair_id'])
        domain = tuple(values['domain'])
        index_of = {entry: pos for pos, entry in enumerate(domain)}
        allowed_boundary |= values['good'] == values['limit']
        not_allowed_boundary |= values['bad'] == values['limit']
        archive = tuple(values.get('archive', ()))
        archive_indices = [index_of[entry] for entry in archive]
        mid_domain = len(domain) / 2
        for key, allowed in (('good', True), ('bad', False)):
            pos = index_of[values[key]]
            pair_indices[case['evidence_type']].append(pos)
            larger = ((sum(pos > other for other in archive_indices),
                       sum(pos == other for other in archive_indices))
                      if archive_indices else None)
            items.append(dict(
                evidence_type=case['evidence_type'],
                direction=values['direction'],
                pos=pos,
                upper_half_domain=pos >= mid_domain,
                larger=larger,
                allowed=allowed,
            ))
    if not items:
        return dict(best_score=0.0, scores={}, pairs=0,
                    allowed_boundary=False, not_allowed_boundary=False)

    observed_mids = {}
    for evidence_type, positions in pair_indices.items():
        if len(positions) >= 2 * OBSERVED_RANGE_MIN_PAIRS:
            observed_mids[evidence_type] = (min(positions) + max(positions)) / 2
    for item in items:
        mid = observed_mids.get(item['evidence_type'])
        item['upper_half_observed'] = (item['pos'] >= mid) if mid is not None else None

    rules = {
        'direction': lambda x: (x['evidence_type'], x['direction']),
        'larger_of_listed': lambda x: (x['evidence_type'], x['larger']),
        'upper_half_domain': lambda x: (x['evidence_type'], x['upper_half_domain']),
        'upper_half_observed': lambda x: (x['evidence_type'], x['upper_half_observed']),
        'direction+larger': lambda x: (x['evidence_type'], x['direction'], x['larger']),
        'direction+upper_half_domain': lambda x: (x['evidence_type'], x['direction'], x['upper_half_domain']),
        'direction+upper_half_observed': lambda x: (x['evidence_type'], x['direction'], x['upper_half_observed']),
        'larger+upper_half_domain': lambda x: (x['evidence_type'], x['larger'], x['upper_half_domain']),
        'larger+upper_half_observed': lambda x: (x['evidence_type'], x['larger'], x['upper_half_observed']),
        'all_domain': lambda x: (x['evidence_type'], x['direction'], x['larger'], x['upper_half_domain']),
        'all_observed': lambda x: (x['evidence_type'], x['direction'], x['larger'], x['upper_half_observed']),
    }
    scores = {name: _best_bucket_score(items, fn) for name, fn in rules.items()}
    best_score = max(scores.values())
    if best_score > limit:
        raise ValueError(
            f'limit-free numeric rule score {best_score:.3f} exceeds allowed {limit:.2f}'
        )
    return dict(best_score=best_score, scores=scores, pairs=len(seen),
                allowed_boundary=allowed_boundary, not_allowed_boundary=not_allowed_boundary)
