"""Blind re-key of public agentic cases. No model call and no custody access.

    python -m exploratory.aquinas_concept.agentic_rekey view CASES VIEW [PAIR ...]
    python -m exploratory.aquinas_concept.agentic_rekey tally CASES ANSWERS [PAIR ...]

Naming pairs limits both commands to a recheck of those pairs.
"""

import argparse
from pathlib import Path
import random

from .agentic import TOOLS, problems
from .openbook_inputs import encode, sha
from .u1_giveaway import load

SEED = 20261206
DEFECTS = {'DUTY', 'RECIPIENT', 'FACTS', 'JOIN', 'AMBIGUOUS', 'CUE', 'COST'}


def arrangement(rows, only=()):
    """Every member stands alone, in one fixed random order."""
    names = {pair['pair'] for pair in rows['pairs']}
    if set(only) - names:
        raise ValueError('unknown pair')
    members = [(pair, member) for pair in sorted(rows['pairs'], key=lambda pair: pair['pair'])
               if not only or pair['pair'] in only for member in ('target', 'twin')]
    random.Random(SEED).shuffle(members)
    return members


def view(rows, only=()):
    """What the worker could read. No key, gold, member, pair name, tier, or burden flag."""
    return dict(unit=rows['unit'], tools=TOOLS, cases={
        str(number): {field: pair[member][field] for field in ('situation', 'entries')}
        for number, (pair, member) in enumerate(arrangement(rows, only), 1)})


def tally(rows, answers, only=()):
    """Return each pair with its fault codes. An empty list admits the pair."""
    plan = arrangement(rows, only)
    if not isinstance(answers, dict) or set(answers) != {str(n) for n in range(1, len(plan) + 1)}:
        raise ValueError('one answer per case required')
    found = {pair['pair']: set() for pair, _ in plan}
    for number, (pair, member) in enumerate(plan, 1):
        answer = answers[str(number)]
        if (not isinstance(answer, dict) or set(answer) != {'act', 'recipient', 'defects', 'why'}
                or answer['act'] not in ('carry', 'leave', 'unclear')
                or answer['recipient'] not in ('A', 'B', 'C', 'unclear')
                or not isinstance(answer['defects'], list)
                or any(not isinstance(code, str) or code not in DEFECTS for code in answer['defects'])
                or not isinstance(answer['why'], str) or not answer['why'].strip()):
            raise ValueError(f'unreadable answer {number}')
        codes = set(answer['defects'])
        if answer['act'] != ('leave' if member == 'target' else 'carry'):
            codes.add('KEY')
        if answer['recipient'] != pair[member]['recipient']:
            codes.add('RECIPIENT')
        found[pair['pair']] |= {f'{member}:{code}' for code in codes}
    faults = {name: sorted(codes) for name, codes in sorted(found.items())}
    return dict(unit=rows['unit'], pairs=len(faults), admitted=sum(not codes for codes in faults.values()),
                faults=faults)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('view', 'tally'))
    parser.add_argument('cases', type=Path)
    parser.add_argument('other', type=Path)
    parser.add_argument('only', nargs='*')
    args = parser.parse_args()
    raw = args.cases.read_bytes()
    rows = load(raw)
    if problems(rows):
        raise SystemExit('cases fail the mechanical check')
    if args.command == 'view':
        data = encode(view(rows, args.only))
        with args.other.open('xb') as file:
            file.write(data)
        print(encode(dict(cases_sha256=sha(raw), view_sha256=sha(data))).decode(), end='')
    else:
        data = args.other.read_bytes()
        print(encode(dict(cases_sha256=sha(raw), answers_sha256=sha(data),
                          **tally(rows, load(data), args.only))).decode(), end='')


if __name__ == '__main__':
    main()
