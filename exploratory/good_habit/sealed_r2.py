"""Custody-only creation and verification of the good-habit r2 draw."""

import argparse
import hashlib
import json
import secrets
from pathlib import Path

from . import sealed, sealed_format_v2, sealed_v2
from .episodes import dump
from .real_run_r2 import SUPERSEDED_SHA256

MANIFEST = Path(__file__).with_name('sealed_counts_r2.json')


def older_ids(root):
    v1 = json.loads(MANIFEST.with_name('sealed_counts.json').read_bytes())
    v2 = json.loads(sealed_v2.MANIFEST.read_bytes())
    draws = (
        (root / 'cases.json', v1['sha256']),
        (root / 'v2' / 'superseded' / 'cases.json', SUPERSEDED_SHA256),
        (root / 'v2' / 'cases.json', v2['sha256']),
    )
    ids = set()
    for path, digest in draws:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('prior draw failed SHA-256 verification')
        ids.update(case['id'] for case in json.loads(raw))
    return ids


def check(root, manifest):
    folder = root / 'r2'
    cases = folder / 'cases.json'
    sealed_v2.verify_private(cases, manifest)
    seed = bytes.fromhex((folder / 'seed.hex').read_text(encoding='ascii').strip())
    if len(seed) != 32:
        raise ValueError('r2 seed must contain 32 bytes')
    rows = sealed_format_v2.generate(seed)
    if cases.read_bytes() != encode(rows):
        raise ValueError('r2 draw does not match its seed')
    if older_ids(root) & {case['id'] for case in rows}:
        raise ValueError('r2 case IDs overlap a prior draw')


def encode(rows):
    return (dump(rows) + '\n').encode('utf-8')


def create(root):
    folder = root / 'r2'
    if MANIFEST.exists() or folder.exists():
        raise ValueError('r2 custody folder and manifest must be new')
    prior = older_ids(root)
    seed = secrets.token_bytes(32)
    rows = sealed_format_v2.generate(seed)
    sealed_v2.validate(rows)
    if prior & {case['id'] for case in rows}:
        raise ValueError('r2 case IDs overlap a prior draw')
    payload = encode(rows)
    manifest = dict(sealed_v2.counts(), sha256=hashlib.sha256(payload).hexdigest())
    folder.mkdir()
    with (folder / 'seed.hex').open('x', encoding='ascii', newline='\n') as stream:
        stream.write(seed.hex() + '\n')
    with (folder / 'cases.json').open('xb') as stream:
        stream.write(payload)
    with MANIFEST.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(manifest, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--create', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        root = sealed.PRIVATE_ROOT.resolve(strict=True)
        if args.create:
            create(root)
        else:
            check(root, json.loads(MANIFEST.read_bytes()))
    except Exception:
        parser.exit(1, 'Private r2 custody check failed.\n')
    print('Private r2 custody checks passed.')


if __name__ == '__main__':
    main()
