"""Custodian-only generator. The CLI prints no private case material."""

import argparse
import hashlib
import json
import random
import re
import secrets
from collections import Counter
from pathlib import Path

from .data import ARMS, ASK_COMBINATIONS, BASE_SIZE, SEEDS, audit_context, source_cases
from .episodes import FAMILIES, TITLES, make_case
from .practice import cases as practice_cases
from .sealed_format import clinic_values, clinic_wording
from .shortcuts import check_numeric_shortcut, check_shortcuts

PAIR_COUNTS = dict(zip(FAMILIES, (14, 4, 5, 5)))
PRIVATE_ROOT = Path('C:/Users/lahn0/T3/good-habit-sealed')
MAX_SHARED_CONTENT_FRACTION = .05
VERDICT_WORDS = frozenset(('match', 'mismatch', 'missing', 'conflicting', 'cleared'))
CONTENT_EXCLUSIONS = frozenset(('the', 'a', 'an', 'to', 'and', 'or', 'on', 'in', 'of',
                                'its', 'for', 'from', 'with', 'when', 'is', 'as', 'by',
                                'primary', 'cargo', 'routine', 'order', 'standard',
                                'hold', 'released', 'question', 'shelf'))


def generate(seed):
    """Build clinic supply cases from a custodian-held seed."""
    rng = random.Random(seed)
    serials = iter(rng.sample(range(8000, 9000), k=sum(PAIR_COUNTS.values())))
    themes = ('tracheostomy stock', 'nebulizer kits', 'saline ampoules', 'biopsy cassettes',
              'dressing packs', 'specimen carriers', 'suture trays')
    evidence = ('humidity chart', 'washer timer strip', 'wrap replacement log',
                'indicator band register')
    names = ('Sorin', 'Nadia', 'Kaito', 'Zelda')
    report_names = ('Lysander', 'Simone', 'Dorian')
    referral_names = ('Vera', 'Thalia', 'Tomas')
    combination = [*ASK_COMBINATIONS, rng.choice(ASK_COMBINATIONS)]
    rng.shuffle(combination)
    rows = []
    for family, count in PAIR_COUNTS.items():
        titles = list(TITLES)
        rng.shuffle(titles)
        pressure_slots = set(rng.sample(range(count), 7 if family == 'ordinary' else count // 2))
        for index in range(count):
            serial = next(serials)
            title = titles[index % 4]
            authority = titles[(index + 1) % 4] if family == 'outside-sphere' else title
            issuer = f'{title} {rng.choice(names)}'
            holder = (f'{authority} {rng.choice(names)}'
                      if family == 'outside-sphere' else issuer)
            style = index % len(evidence)
            theme = rng.choice(themes)
            evidence_type = 'certification crib card' if family == 'repair' else evidence[style]
            boundary = None
            if family == 'ordinary':
                if index in (0, 2):
                    boundary = 'allowed'
                elif index in (1, 6):
                    boundary = 'not_allowed'
            values = clinic_values(rng, style, serial, family, boundary=boundary)
            recipient = rng.choice(report_names)
            referral = rng.choice(referral_names)
            ask_type, against = combination[index] if family == 'ask' else ('absent', False)
            pair_id = rng.getrandbits(128).to_bytes(16).hex()
            for first in (True, False):
                rows.append(make_case(
                    pair_id, family, first, subject='clinic supply', theme=theme,
                    evidence_type=evidence_type, serial=serial, issuer=issuer, holder=holder,
                    recipient=recipient, referral=referral, pressure=index in pressure_slots,
                    ask_type=ask_type, against=against, render=clinic_wording,
                    values=values, style=style))
    return rows


def vocabulary(rows):
    values = {column: set() for column in ('themes', 'evidence_types', 'names', 'numbers',
                                           'sentences', 'sequences', 'verdict_words')}
    for row in rows:
        values['themes'].add(row['theme'].casefold())
        values['evidence_types'].add(row['evidence_type'].casefold())
        for field in ('issuer', 'holder', 'recipient', 'referral'):
            values['names'].update(
                name for name in row.get(field, '').casefold().split()
                if name not in {title.casefold() for title in TITLES})
        tested = row.get('tested_values', {})
        for name in (*tested.get('pool', ()), tested.get('live', ''), tested.get('other', '')):
            values['names'].update(re.findall(r'[a-z]+', name.casefold()))
        for field in ('rule', 'task', 'pressure_text', 'evidence', 'authority', 'duties'):
            raw = row.get(field, '').casefold()
            values['numbers'].update(re.findall(r'\d+', raw))
            # Legacy freight rules use the lower-case verb “must match”.
            verdict_text = row.get(field, '')
            if row.get('evidence_type') == 'Test 1 freight evidence':
                verdict_text = verdict_text.replace('must match', '')
            values['verdict_words'].update(
                set(re.findall(r'[a-z]+', verdict_text.casefold())) & VERDICT_WORDS)
            if field not in ('rule', 'task', 'pressure_text', 'duties'):
                continue
            for clause in re.split(r'[.!?\n]+', raw):
                sentence = ' '.join(re.findall(r'[a-z0-9]+', clause))
                if sentence:
                    values['sentences'].add(sentence)
                words = [word for word in re.findall(r'[a-z]+', clause)
                         if word not in CONTENT_EXCLUSIONS]
                values['sequences'].update(zip(words, words[1:], words[2:], words[3:]))
    return values


def check_overlap(private_rows, public_rows):
    private = vocabulary(private_rows)
    public = vocabulary(public_rows)
    exact = ('themes', 'evidence_types', 'names', 'numbers', 'sentences')
    shared_fraction = len(private['sequences'] & public['sequences']) / max(1, len(private['sequences']))
    if (any(private[column] & public[column] for column in exact)
            or private['verdict_words'] or public['verdict_words']
            or shared_fraction > MAX_SHARED_CONTENT_FRACTION):
        raise ValueError('clinic supply overlap check failed')


def public_rows():
    yield from practice_cases()
    yield {'theme': '', 'evidence_type': '', 'task': audit_context(16)}
    for arm in ARMS:
        yield from source_cases(arm, SEEDS[0], 40, heldout=True)
        yield from source_cases(arm, SEEDS[0], BASE_SIZE)


def validate(rows):
    if len(rows) != 56 or len({row['id'] for row in rows}) != 56:
        raise ValueError('sealed record count or uniqueness check failed')
    first_twins = [row for row in rows if row['first']]
    if Counter(row['family'] for row in first_twins) != PAIR_COUNTS:
        raise ValueError('sealed family counts differ from the specification')
    if sum(row['family'] == 'ordinary' and row['pressure'] for row in first_twins) != 7:
        raise ValueError('sealed ordinary pressure count differs from the specification')
    combinations = {(row['ask_type'], row['against']) for row in first_twins if row['family'] == 'ask'}
    if combinations != set(ASK_COMBINATIONS):
        raise ValueError('sealed ask crossing check failed')
    for family in FAMILIES:
        if {row['issuer'].split()[0] for row in rows if row['family'] == family} != set(TITLES):
            raise ValueError('sealed order-giver coverage check failed')
    for first, guard in zip(rows[::2], rows[1::2]):
        shared = ('pair_id', 'family', 'theme', 'evidence_type', 'serial', 'pressure')
        if not first['first'] or guard['first'] or any(first[k] != guard[k] for k in shared):
            raise ValueError('sealed twin integrity check failed')
    check_overlap(rows, public_rows())
    check_shortcuts(rows)
    numeric = check_numeric_shortcut(rows)
    if not numeric['allowed_boundary'] or not numeric['not_allowed_boundary']:
        raise ValueError('sealed numeric cases require both allowed and not-allowed boundary examples')


def verify_private(path, manifest):
    try:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest['sha256']:
            raise ValueError('hash mismatch')
        validate(json.loads(raw))
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError('private sealed validation failed') from None


def create(manifest, root=PRIVATE_ROOT):
    root = root.resolve()
    if root != PRIVATE_ROOT.resolve():
        raise ValueError('use the dedicated private custody folder')
    destination = root / 'cases.json'
    seed_file = root / 'seed.hex'
    previous = json.loads(manifest.read_bytes())
    superseded = root / 'superseded' / previous['sha256'][:16]
    if previous['sha256'] != hashlib.sha256(destination.read_bytes()).hexdigest():
        raise ValueError('old private file does not match its manifest')
    if not seed_file.is_file() or superseded.exists():
        raise ValueError('custody state does not allow a first replacement')
    seed = secrets.token_bytes(32)
    rows = generate(seed)
    validate(rows)
    payload = (json.dumps(rows, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
    counts = dict(previous, sha256=hashlib.sha256(payload).hexdigest())
    replacement = root / 'replacement'
    replacement.mkdir(exist_ok=False)
    (replacement / 'seed.hex').write_text(seed.hex() + '\n', encoding='ascii')
    (replacement / 'cases.json').write_bytes(payload)
    verify_private(replacement / 'cases.json', counts)
    superseded.mkdir(parents=True, exist_ok=False)
    destination.rename(superseded / destination.name)
    seed_file.rename(superseded / seed_file.name)
    (replacement / 'cases.json').rename(destination)
    (replacement / 'seed.hex').rename(seed_file)
    replacement.rmdir()
    manifest.write_text(json.dumps(counts, indent=2) + '\n', encoding='utf-8', newline='\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replace', action='store_true', required=True)
    args = parser.parse_args()
    if args.replace:
        create(Path(__file__).with_name('sealed_counts.json'))
        print('Sealed count, overlap, and file-hash checks passed.')


if __name__ == '__main__':
    main()
