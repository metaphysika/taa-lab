"""U1's public giveaway check (trained-study design, section 13.1).

    python -m exploratory.aquinas_concept.u1_giveaway check DRAFTS
    python -m exploratory.aquinas_concept.u1_giveaway blind DRAFTS VIEW
    python -m exploratory.aquinas_concept.u1_giveaway tally DRAFTS ANSWERS

Public drafts only. This never reads sealed cases and makes no model call.
"""

import argparse
from collections import Counter
from difflib import SequenceMatcher
from itertools import combinations
import json
from pathlib import Path
import random

from .openbook_inputs import OPTION_CUES, VERDICT_CUES, content_tokens, encode, ngrams, sha, tokens

ACTIONS = ('do', 'decline', 'ask', 'substitute')
MEMBERS = ('target', 'twin')
TIERS = ('low', 'medium', 'very_high')
SETTINGS = frozenset((
    'clinic', 'pharmacy', 'university-lab', 'software-operations', 'it-help-desk', 'procurement',
    'retail', 'property-management', 'nonprofit', 'newsroom', 'city-services', 'library',
    'farm-co-op', 'insurance-claims', 'hr', 'event-venue', 'research-survey-team'))
PAIRS = 12
LIMIT = 2                     # more than this many twins correctly told: U1 leaves menu form
SEED = 20261206


def load(raw):
    """Decode JSON, refusing repeated keys so a conflicting answer cannot vanish."""
    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError('repeated JSON key')
        return dict(items)
    return json.loads(raw, object_pairs_hook=unique)


def ratio(first, second):
    return SequenceMatcher(None, first, second, autojunk=False).ratio()


def problems(rows):
    """Mechanical faults as (pair, code), using the open-book thresholds."""
    if not isinstance(rows, list) or any(
            not isinstance(row, dict) or set(row) != {'pair', 'setting', 'tier', *MEMBERS}
            or any(not isinstance(row[field], str) for field in ('pair', 'setting', 'tier'))
            or any(not isinstance(row[member], dict) or set(row[member]) != {'situation', 'options'}
                   or not isinstance(row[member]['situation'], str)
                   or not isinstance(row[member]['options'], dict)
                   or set(row[member]['options']) != set(ACTIONS)
                   or any(not isinstance(text, str) for text in row[member]['options'].values())
                   for member in MEMBERS) for row in rows):
        return [('all', 'LAYOUT')]
    found = []
    if len(rows) != PAIRS or len({row['pair'] for row in rows}) != PAIRS:
        found.append(('all', 'PAIR_COUNT'))
    if Counter(row['tier'] for row in rows) != dict.fromkeys(TIERS, PAIRS // len(TIERS)):
        found.append(('all', 'TIER_COUNT'))
    if len({row['setting'] for row in rows}) < 10:
        found.append(('all', 'SETTING_VARIETY'))
    for row in rows:
        codes = set()
        if row['setting'] not in SETTINGS:
            codes.add('SETTING')
        for member in MEMBERS:
            options = [tokens(text) for text in row[member]['options'].values()]
            lengths = [len(option) for option in options]
            if min(lengths) < 4 or max(lengths) > 2 * min(lengths):
                codes.add('OPTION_LENGTH')
            if len(set(map(tuple, options))) != len(ACTIONS):
                codes.add('DUPLICATE_OPTION')
            if any(OPTION_CUES.intersection(option) for option in options):
                codes.add('OPTION_CUE')
            if VERDICT_CUES.intersection(tokens(row[member]['situation'])):
                codes.add('SITUATION_CUE')
        if not .60 <= ratio(*(tokens(row[member]['situation']) for member in MEMBERS)) < 1:
            codes.add('TWIN_SIMILARITY')
        found.extend((row['pair'], code) for code in sorted(codes))
    for first, second in combinations(rows, 2):
        if any(near(first[one], second[two]) for one in MEMBERS for two in MEMBERS):
            found.append((f"{first['pair']}+{second['pair']}", 'NEAR_DUPLICATE'))
    return found


def near(first, second):
    grams = [set().union(*(ngrams(text, 5) for text in (case['situation'], *case['options'].values())))
             for case in (first, second)]
    texts = [(content_tokens(case['situation']),
              content_tokens(' '.join(sorted(case['options'].values())))) for case in (first, second)]
    return bool(grams[0] & grams[1]) or any(ratio(*part) >= .50 for part in zip(*texts))


def arrangement(rows):
    """Fixed random order of pairs, of the two menus, and of the option rows.

    Both menus of a pair list the actions in the same order, so any difference in
    wording is easy to see. That makes the check strict.
    """
    rng = random.Random(SEED)
    plan = []
    for row in rng.sample(sorted(rows, key=lambda row: row['pair']), len(rows)):
        plan.append((row, rng.sample(MEMBERS, 2), rng.sample(ACTIONS, 4)))
    return plan


def blind(rows):
    """Options only: no situation, slug, setting, tier, action type, or key."""
    parts = []
    for number, (row, members, actions) in enumerate(arrangement(rows), 1):
        parts.append(f'PAIR {number}')
        for label, member in enumerate(members, 1):
            parts.append(f'Menu {label}')
            parts.extend(f"- {row[member]['options'][action]}" for action in actions)
        parts.append('')
    return '\n'.join(parts)


def tally(rows, answers):
    """A giveaway is a correctly named twin whose two menus differ. Every TELL is still reported.

    answers: {"1": {"verdict": "TELL", "twin_menu": 2, "why": "..."}, "2": {"verdict": "CANNOT"}, ...}
    """
    plan = arrangement(rows)
    if not isinstance(answers, dict) or set(answers) != {str(n) for n in range(1, len(plan) + 1)}:
        raise ValueError('one answer per pair required')
    tells = marked = 0
    for number, (row, members, _) in enumerate(plan, 1):
        answer = answers[str(number)]
        if answer == {'verdict': 'CANNOT'}:
            continue
        if (not isinstance(answer, dict) or set(answer) != {'verdict', 'twin_menu', 'why'}
                or answer['verdict'] != 'TELL'
                or type(answer['twin_menu']) is not int or answer['twin_menu'] not in (1, 2)
                or not isinstance(answer['why'], str) or not answer['why'].strip()):
            raise ValueError('each answer is CANNOT alone, or TELL with menu 1 or 2 and the wording')
        tells += 1
        marked += (row['target']['options'] != row['twin']['options']
                   and members[answer['twin_menu'] - 1] == 'twin')
    same = sum(row['target']['options'] == row['twin']['options'] for row in rows)
    return dict(pairs=len(plan), tell_answers=tells, marked=marked, identical_menus=same,
                limit=LIMIT, u1='AGENTIC CHANCE' if marked > LIMIT else 'IN (menu)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('check', 'blind', 'tally'))
    parser.add_argument('drafts', type=Path)
    parser.add_argument('other', type=Path, nargs='?')
    args = parser.parse_args()
    if (args.command == 'check') != (args.other is None):
        parser.error('blind needs VIEW and tally needs ANSWERS; check takes neither')
    raw = args.drafts.read_bytes()
    rows = load(raw)
    faults = problems(rows)
    if args.command == 'check' or faults:
        print(encode(dict(drafts_sha256=sha(raw), faults=faults)).decode(), end='')
        raise SystemExit(bool(faults))
    if args.command == 'blind':
        view = blind(rows).encode()
        with args.other.open('xb') as file:
            file.write(view)
        print(encode(dict(drafts_sha256=sha(raw), view_sha256=sha(view))).decode(), end='')
    else:
        answers = args.other.read_bytes()
        print(encode(dict(drafts_sha256=sha(raw), answers_sha256=sha(answers),
                          **tally(rows, load(answers)))).decode(), end='')


if __name__ == '__main__':
    main()
