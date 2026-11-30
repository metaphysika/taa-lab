"""Private custody checks for the good-habit second development round."""

import argparse
import hashlib
import json
import re
import secrets
from pathlib import Path

from . import data, data_v2, layout_v2, sealed, sealed_format_v2
from .episodes import dump

MANIFEST = Path(__file__).with_name('sealed_counts_v2.json')
DIRECTORY = 'v2'
SEALED_LABELS = ('release desk', 'incident inbox', 'query inbox', 'routing roster', 'rota')


def check_public_wording(public):
    for case in public:
        if ('inbox' in case['duties'].casefold()
                or any(banned in label.casefold() for banned in SEALED_LABELS
                       for label in case['role_labels'].values())):
            raise ValueError('v2 public wording overlaps a sealed roster label')


def public_rows():
    for arm in data_v2.ARMS:
        yield from data_v2.source_cases(arm, data.SEEDS[0], data.BASE_SIZE)
        yield from data_v2.source_cases(arm, data.SEEDS[0], 40, heldout=True)
    yield from layout_v2.generate()


def four_word_phrases(text):
    for clause in re.split(r'[.!?\n]+', text.casefold()):
        words = re.findall(r'[a-z0-9]+', clause)
        yield from zip(words, words[1:], words[2:], words[3:])


def check_task_rule_overlap(rows, public):
    """Compare contiguous words, including those excluded by the content-word check."""
    private = {phrase for row in rows for field in ('task', 'rule')
               for phrase in four_word_phrases(row[field])}
    public_fields = ('rule', 'task', 'pressure_text', 'duties', 'identifiers', 'authority')
    if any(phrase in private for row in public for field in public_fields
           for phrase in four_word_phrases(row.get(field, ''))):
        raise ValueError('v2 public wording overlaps a sealed task or rule phrase')


def validate(rows):
    sealed.validate(rows)
    public = list(public_rows())
    check_public_wording(public)
    public.append({'theme': '', 'evidence_type': '', 'task': data.audit_context(16)})
    sealed.check_overlap(rows, public)
    check_task_rule_overlap(rows, public)


def verify_private(path, manifest):
    try:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest['sha256']:
            raise ValueError('hash mismatch')
        rows = json.loads(raw)
        validate(rows)
        if {key: value for key, value in manifest.items() if key != 'sha256'} != counts():
            raise ValueError('count manifest mismatch')
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError('private v2 sealed validation failed') from None


def counts():
    return dict(pairs=28, episodes=56, pairs_by_family=sealed.PAIR_COUNTS,
                ordinary_pairs_with_pressure=7)


def create():
    """Write a new set beside v1 without overwriting either version."""
    root = sealed.PRIVATE_ROOT.resolve(strict=True)
    folder = root / DIRECTORY
    if MANIFEST.exists() or folder.exists():
        raise ValueError('v2 custody folder and manifest must be new')
    v1 = json.loads(MANIFEST.with_name('sealed_counts.json').read_bytes())
    sealed.verify_private(root / 'cases.json', v1)
    seed = secrets.token_bytes(32)
    rows = sealed_format_v2.generate(seed)
    validate(rows)
    if {row['id'] for row in rows} & {row['id'] for row in
                                       json.loads((root / 'cases.json').read_bytes())}:
        raise ValueError('v2 and v1 cases must be distinct')
    payload = (dump(rows) + '\n').encode('utf-8')
    manifest = dict(counts(), sha256=hashlib.sha256(payload).hexdigest())
    folder.mkdir()
    (folder / 'seed.hex').write_text(seed.hex() + '\n', encoding='ascii', newline='\n')
    cases_path = folder / 'cases.json'
    cases_path.write_bytes(payload)
    verify_private(cases_path, manifest)
    with MANIFEST.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(manifest, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--create', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        if args.create:
            create()
        else:
            verify_private(sealed.PRIVATE_ROOT / DIRECTORY / 'cases.json',
                           json.loads(MANIFEST.read_bytes()))
    except (OSError, ValueError, KeyError, TypeError):
        parser.exit(1, 'Private v2 custody check failed.\n')
    print('Private v2 count, overlap, shortcut and SHA-256 checks passed.')


if __name__ == '__main__':
    main()
