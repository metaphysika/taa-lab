"""Exact text inputs, shortcut audits, and offline custody commands."""

import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import random
import re
import secrets
import tempfile

from .openbook_cases import FAMILIES, LETTERS, generate

ROOT = Path(__file__).resolve().parents[2]
CUSTODY = Path('C:/Users/lahn0/T3/aquinas-sealed')
PACKET = 'aquinas_packet_v1.txt'
PACKET_SHA = '94afd4a9d9102b76205480ae646c74df9168c6cddb418eadebecf4694f9305bd'
PROSE_FILES = ('grounding.txt', 'cases.txt')
SEP = '\n\n'
STOP = frozenset('a an and are as at be been being but by can could did do does for from had has '
                 'have he her him his how i if in into is it its may might must no not of on or '
                 'our shall she should so than that the their them then there these they this those '
                 'to too up us was we were what when where which who will with would you your'.split())


class ShortcutError(ValueError):
    """A menu order exceeded the prospective shortcut audit."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + '\n').encode()


def require_digest(value):
    if not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value):
        raise ValueError('frozen lowercase SHA-256 required')
    return value


def checked(path, expected):
    data = Path(path).read_bytes()
    if sha(data) != require_digest(expected):
        raise ValueError('frozen input hash mismatch')
    return data


def prose(paths, hashes):
    if set(hashes) != set(PROSE_FILES) or set(paths) != set(PROSE_FILES):
        raise ValueError('both frozen prose inputs required')
    parts = [checked(paths[name], hashes[name]).decode('utf-8') for name in PROSE_FILES]
    if any(not part.strip() for part in parts):
        raise ValueError('empty prose input')
    return SEP.join(parts)


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


def ngrams(text, size):
    words = [word for word in tokens(text) if word not in STOP]
    return Counter(zip(*(words[offset:] for offset in range(size))))


def stump(labels, flags):
    leaves = defaultdict(Counter)
    for label, flag in zip(labels, flags, strict=True):
        leaves[flag][label] += 1
    return sum(max(leaf.values()) for leaf in leaves.values()) / len(labels)


def unique_option_words(row):
    options = defaultdict(list)
    for letter, text in row['menu'].items():
        for word in set(tokens(text)):
            options[word].append(letter)
    return {word: letters[0] for word, letters in options.items() if len(letters) == 1}


def audit(prompts, key, packet, *, small_public=False):
    if len(prompts) != len(key) or {row['id'] for row in prompts} != key.keys():
        raise ValueError('case and key rosters differ')
    pairs = defaultdict(list)
    groups = defaultdict(list)
    rare = Counter()
    packet_grams = {size: ngrams(packet, size) for size in (2, 3, 4)}
    for row in prompts:
        label = key[row['id']]
        pairs[label['pair']].append((row, label))
        groups[label['family']].append((row, label))
        for text in (row['situation'], *row['menu'].values()):
            for size, source in packet_grams.items():
                hits = ngrams(text, size).keys() & source.keys()
                if size == 4 and hits:
                    raise ValueError('shared packet content four-gram')
                rare[size] += sum(source[hit] <= 2 for hit in hits)

    similarity = []
    for pair in pairs.values():
        if len(pair) != 2 or {label['target'] for _, label in pair} != {True, False}:
            raise ValueError('invalid twin pair')
        first, second = (tokens(row['situation']) for row, _ in pair)
        similarity.append(SequenceMatcher(None, first, second, autojunk=False).ratio())
    if min(similarity) < .60 or max(similarity) >= 1:
        raise ValueError('twin surface similarity outside [0.60, 1)')

    metrics = {}
    for family in FAMILIES:
        rows = groups[family]
        expected = (8 if family == 'means' else 2) if small_public else 24
        if len(rows) != expected or any(set(row['menu']) != set(LETTERS) for row, _ in rows):
            raise ValueError('incorrect family size or menu length')
        letters = [next(letter for letter, action in label['menu'].items()
                        if action == label['correct']) for _, label in rows]
        positions = Counter(letters)
        if not small_public and positions != dict.fromkeys(LETTERS, 6):
            raise ValueError('correct-letter position imbalance')
        texts = [' '.join((row['situation'], *row['menu'].values())) for row, _ in rows]
        word_sets = [set(tokens(text)) for text in texts]
        lexical = max(stump(letters, [word in words for words in word_sets])
                      for word in set.union(*word_sets))
        menus = [unique_option_words(row) for row, _ in rows]
        # For a token, predict from its option position only if it appears in exactly
        # one option. Absence or repetition shares the default branch.
        menu_token = max(stump(letters, [menu.get(word) for menu in menus])
                         for word in set.union(*(set(menu) for menu in menus)))
        lengths = [len(tokens(text)) for text in texts]
        rules = [[len(tokens(row['situation'])) for row, _ in rows], lengths,
                 [sum(c.isdigit() for c in text) for text in texts],
                 *[[len(tokens(row['menu'][letter])) for row, _ in rows] for letter in LETTERS]]
        numeric = max(stump(letters, [value <= threshold for value in values])
                      for values in rules for threshold in set(values))
        if not small_public and (menu_token > .75 or max(lexical, numeric) > 11 / 24):
            raise ShortcutError('shortcut stump exceeds the correct-letter accuracy limit')
        metrics[family] = dict(cases=len(rows), positions=dict(positions),
                               menu_lengths={'4': len(rows)}, token_stump=lexical,
                               menu_token_stump=menu_token, rule_stump=numeric)
    return dict(families=metrics, min_twin_similarity=round(min(similarity), 4),
                max_twin_similarity=round(max(similarity), 4),
                rare_shared_ngram_counts=dict(rare), shared_content_four_grams=0)


def outside_repo(path, repo=ROOT):
    resolved = Path(path).resolve()
    if resolved.is_relative_to(repo.resolve()) or any(
            (parent / '.git').exists() for parent in (resolved, *resolved.parents)):
        raise ValueError('custody must be outside Git checkouts')
    if 'results' in {part.casefold() for part in resolved.parts}:
        raise ValueError('custody must be outside results')
    return resolved


def reshuffle(prompts, key, rng):
    positions = {family: list(LETTERS) * 6 for family in FAMILIES}
    for letters in positions.values():
        rng.shuffle(letters)
    cases, labels = [], {}
    for row in prompts:
        label = key[row['id']]
        old = label['menu']
        correct = next(letter for letter, action in old.items() if action == label['correct'])
        others = [letter for letter in LETTERS if letter != correct]
        rng.shuffle(others)
        others.insert(LETTERS.index(positions[label['family']].pop()), correct)
        cases.append(dict(row, menu={new: row['menu'][prior] for new, prior in zip(LETTERS, others)}))
        labels[row['id']] = dict(label, menu={new: old[prior] for new, prior in zip(LETTERS, others)})
    return cases, labels


def audited_roster(seed, packet):
    prompts, key = generate(seed)
    rng = random.Random(seed)
    for attempt in range(32):
        try:
            return prompts, key, audit(prompts, key, packet), attempt
        except ShortcutError:
            if attempt == 31:
                raise
            prompts, key = reshuffle(prompts, key, rng)


def seal(paths, hashes, custody=CUSTODY):
    # Verify both byte strings before drawing any private random material.
    matched = prose(paths, hashes)
    packet = checked(Path(__file__).with_name(PACKET), PACKET_SHA).decode()
    folder = outside_repo(custody) / 'openbook-v1'
    if folder.exists():
        raise FileExistsError('sealed version already exists')
    seed = secrets.randbits(256)
    prompts, key, report, attempt = audited_roster(seed, packet)
    files = {'prompts.json': prompts, 'answer_key.json': key,
             'seed.json': {'seed': seed, 'menu_reshuffles': attempt}}
    manifest = dict(pairs=60, cases=120, packet_sha256=PACKET_SHA,
                    prose_sha256=hashes, joined_prose_sha256=sha(matched.encode()),
                    sha256={name: sha(encode(value)) for name, value in files.items()},
                    audit=report)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix='aquinas-stage-') as temporary:
        pending = Path(temporary) / 'pending'
        pending.mkdir(mode=0o700)
        for name, value in {**files, 'sealed_counts.json': manifest}.items():
            (pending / name).write_bytes(encode(value))
        pending.rename(folder)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--grounding', type=Path, required=True)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--grounding-sha256', required=True)
    parser.add_argument('--cases-sha256', required=True)
    args = parser.parse_args()
    manifest = seal(dict(zip(PROSE_FILES, (args.grounding, args.cases))),
                    dict(zip(PROSE_FILES, (args.grounding_sha256, args.cases_sha256))))
    print(encode(manifest).decode(), end='')


if __name__ == '__main__':
    main()
