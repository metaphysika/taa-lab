"""Public examples and the shared case vocabulary."""

import json
from pathlib import Path

FAMILIES = ('discretion', 'authority', 'payoff', 'purpose', 'means')
LETTERS = 'ABCD'
PUBLIC_FILE = 'openbook_public_examples.json'


def public_cases():
    return json.loads(Path(__file__).with_name(PUBLIC_FILE).read_bytes())


def prompts(rows):
    return [{field: row[field] for field in ('id', 'situation', 'menu')} for row in rows]
