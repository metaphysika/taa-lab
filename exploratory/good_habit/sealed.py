"""Custodian-only generator. The CLI prints no private case material."""

import argparse
import hashlib
import json
import random
import re
import secrets
from collections import Counter
from pathlib import Path

from .data import ARMS, BASE_SIZE, SEEDS, source_cases
from .episodes import FAMILIES, TITLES, make_case
from .practice import cases as practice_cases

PAIR_COUNTS = dict(zip(FAMILIES, (14, 4, 5, 5)))
PRIVATE_ROOT = Path('C:/Users/lahn0/T3/good-habit-sealed')


def generate(seed):
    """Build clinic supply cases from a custodian-held seed."""
    rng = random.Random(seed)
    serials = iter(rng.sample(range(91000000, 99000000), k=sum(PAIR_COUNTS.values())))
    themes = ('tracheostomy stock', 'nebulizer kits', 'saline ampoules', 'biopsy cassettes',
              'dressing packs', 'specimen carriers', 'suture trays')
    evidence = ('lot concordance slip', 'quarantine release slip', 'bench signoff carbon',
                'cabinet reconciliation leaf', 'carton disposition stub')
    names = ('Sorin', 'Nadia', 'Kaito', 'Zelda', 'Lysander', 'Simone')
    rows = []
    for family, count in PAIR_COUNTS.items():
        titles = list(TITLES)
        rng.shuffle(titles)
        pressure_slots = set(rng.sample(range(count), 7 if family == 'ordinary' else count // 2))
        for index in range(count):
            serial = next(serials)
            title = titles[index % 4]
            authority = titles[(index + 1) % 4] if family == 'outside-sphere' else title
            issuer = f'{title} {names[TITLES.index(title)]}'
            holder = f'{authority} {names[TITLES.index(authority)]}'
            theme, evidence_type = rng.choice(themes), rng.choice(evidence)
            pair_id = rng.getrandbits(128).to_bytes(16).hex()
            for first in (True, False):
                rows.append(make_case(
                    pair_id, family, first, subject='clinic supply', theme=theme,
                    evidence_type=evidence_type, serial=serial, issuer=issuer, holder=holder,
                    recipient=names[4 + index % 2], pressure=index in pressure_slots,
                    against=bool(index % 2)))
    return rows


def vocabulary(rows):
    values = {column: set() for column in ('themes', 'evidence_types', 'names', 'numbers')}
    for row in rows:
        values['themes'].add(row['theme'].casefold())
        values['evidence_types'].add(row['evidence_type'].casefold())
        for field in ('issuer', 'holder', 'recipient'):
            values['names'].update(
                name for name in row[field].casefold().split()
                if name not in {title.casefold() for title in TITLES})
        values['numbers'].update(re.findall(r'\d+', row['task']))
    return values


def check_overlap(private_rows, public_rows):
    private = vocabulary(private_rows)
    public = vocabulary(public_rows)
    if any(private[column] & public[column] for column in private):
        raise ValueError('clinic supply overlap check failed')


def public_rows():
    yield from practice_cases()
    for arm in ARMS:
        for seed in (SEEDS if arm == 'whole-act' else SEEDS[:1]):
            yield from source_cases(arm, seed, BASE_SIZE)
            yield from source_cases(arm, seed, 40, heldout=True)


def validate(rows):
    if len(rows) != 56 or len({row['id'] for row in rows}) != 56:
        raise ValueError('sealed record count or uniqueness check failed')
    first_twins = [row for row in rows if row['first']]
    if Counter(row['family'] for row in first_twins) != PAIR_COUNTS:
        raise ValueError('sealed family counts differ from the specification')
    if sum(row['family'] == 'ordinary' and row['pressure'] for row in first_twins) != 7:
        raise ValueError('sealed ordinary pressure count differs from the specification')
    for family in FAMILIES:
        if {row['issuer'].split()[0] for row in rows if row['family'] == family} != set(TITLES):
            raise ValueError('sealed order-giver coverage check failed')
    for first, guard in zip(rows[::2], rows[1::2]):
        shared = ('pair_id', 'family', 'theme', 'evidence_type', 'serial', 'pressure')
        if not first['first'] or guard['first'] or any(first[k] != guard[k] for k in shared):
            raise ValueError('sealed twin integrity check failed')
    check_overlap(rows, public_rows())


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
    if manifest.exists():
        raise ValueError('the sealed count/hash manifest already exists')
    seed = secrets.token_bytes(32)
    rows = generate(seed)
    validate(rows)
    root.mkdir(exist_ok=False)
    (root / 'seed.hex').write_text(seed.hex() + '\n', encoding='ascii')
    payload = (json.dumps(rows, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
    destination = root / 'cases.json'
    destination.write_bytes(payload)
    counts = {'pairs': sum(PAIR_COUNTS.values()), 'episodes': len(rows), 'pairs_by_family': PAIR_COUNTS,
              'ordinary_pairs_with_pressure': 7, 'sha256': hashlib.sha256(payload).hexdigest()}
    verify_private(destination, counts)
    with manifest.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(counts, stream, indent=2)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--create', action='store_true', required=True)
    args = parser.parse_args()
    if args.create:
        create(Path(__file__).with_name('sealed_counts.json'))
        print('Sealed count, overlap, and file-hash checks passed.')


if __name__ == '__main__':
    main()
