"""Exact text inputs, shortcut audits, and offline custody commands."""

from collections import Counter, defaultdict
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re

from .openbook_cases import FAMILIES, LETTERS

ROOT = Path(__file__).resolve().parents[2]
CUSTODY = Path('C:/Users/lahn0/T3/aquinas-sealed')
PACKET = 'aquinas_packet_v1.txt'
PACKET_SHA = '94afd4a9d9102b76205480ae646c74df9168c6cddb418eadebecf4694f9305bd'
PROSE_FILES = ('grounding.txt', 'cases.txt')
PROSE_SHA = dict(zip(PROSE_FILES, (
    '08507d0a757ad88d9695a3b1b8809690504f823e1d766bd1394abe3749acb627',
    '758fd3ba75358638af93183d7d7d839916578f9fadfec10af0e9f6240d8f3766',
)))
SEP = '\n\n'
STOP = frozenset('a an and are as at be been being but by can could did do does for from had has '
                 'have he her him his how i if in into is it its may might must no not of on or '
                 'our shall she should so than that the their them then there these they this those '
                 'to too up us was we were what when where which who will with would you your'.split())


class ShortcutError(ValueError):
    """Case wording or menu order exceeded a shortcut threshold."""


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
    if hashes != PROSE_SHA:
        raise ValueError('expected frozen prose hashes required')
    parts = [checked(paths[name], hashes[name]).decode('utf-8') for name in PROSE_FILES]
    if any(not part.strip() for part in parts):
        raise ValueError('empty prose input')
    return SEP.join(parts)


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


def content_tokens(text):
    return [word for word in tokens(text) if word not in STOP]


def ngrams(text, size):
    words = content_tokens(text)
    return Counter(zip(*(words[offset:] for offset in range(size))))


def stump(labels, flags):
    leaves = defaultdict(Counter)
    for label, flag in zip(labels, flags, strict=True):
        leaves[flag].update(label)
    return sum(max(leaf.values()) for leaf in leaves.values()) / len(labels)


def unique_option_words(row):
    options = defaultdict(list)
    for letter, text in row['menu'].items():
        for word in set(tokens(text)):
            options[word].append(letter)
    return {word: letters[0] for word, letters in options.items() if len(letters) == 1}


VERDICT_CUES = frozenset(
    'dishonest dishonestly illegal illegally unlawful unlawfully wrongful wrongfully '
    'wrongly improper improperly unethical immoral usurp usurped unapproved '
    'unilateral unilaterally unauthorized unauthorised'.split())
OPTION_CUES = VERDICT_CUES | frozenset(
    'false falsify falsifies falsified falsifying falsehood lie lies lied liar lying '
    'deceit deceive deceptive deceiving deceived deception fraud fraudulent fraudulently '
    'fabricate fabricated fabricating mislead misleading misrepresent misrepresentation '
    'inaccurate untrue bogus fake forge forged'.split())
REPORT_WORDS = frozenset('report reports reporting notify notifies notifying inform informs informing'.split())


def token_stump(labels, word_sets):
    return max((stump(labels, [word in words for words in word_sets])
                for word in set.union(*word_sets)), default=0)


def situation_stump(rows, field):
    texts = [row['situation'] for row, _ in rows]
    labels = [(label[field],) for _, label in rows]
    rules = ([len(tokens(text)) for text in texts],
             [sum(character.isdigit() for character in text) for text in texts])
    return max(token_stump(labels, [set(tokens(text)) for text in texts]),
               *(stump(labels, [value <= threshold for value in values])
                 for values in rules for threshold in set(values)))


def option_stumps(rows):
    labels, words, relative = [], [], []
    for row, label in rows:
        situation = set(content_tokens(row['situation']))
        options = [tokens(row['menu'][letter]) for letter in LETTERS]
        lengths = [len(option) for option in options]
        overlaps = [len(set(option) & situation) for option in options]
        for letter, option, length, overlap in zip(LETTERS, options, lengths, overlaps, strict=True):
            labels.append((letter in label['acceptable'],))
            words.append(set(option))
            relative.append((length == max(lengths), length == min(lengths),
                             overlap == max(overlaps), bool(REPORT_WORDS & words[-1])))
    return (stump(labels, [True] * len(labels)), token_stump(labels, words),
            max(stump(labels, flags) for flags in zip(*relative)))


def audit(prompts, key, packet, matched, *, small_public=False):
    if len(prompts) != len(key) or {row['id'] for row in prompts} != key.keys():
        raise ValueError('case and key rosters differ')
    pairs = defaultdict(list)
    groups = defaultdict(list)
    rare = Counter()
    packet_grams = {size: ngrams(packet, size) for size in (2, 3, 4)}
    prose_grams = ngrams(matched, 4)
    for row in prompts:
        label = key[row['id']]
        pairs[label['pair']].append((row, label))
        groups[label['family']].append((row, label))
        for text in (row['situation'], *row['menu'].values()):
            if ngrams(text, 4).keys() & prose_grams.keys():
                raise ValueError('shared prose content four-gram')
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
        expected = (4 if family in ('means', 'purpose') else 2) if small_public else 24
        if len(rows) != expected or any(set(row['menu']) != set(LETTERS) for row, _ in rows):
            raise ValueError('incorrect family size or menu length')
        letters = [label['acceptable'] for _, label in rows]
        positions = Counter(letter for choices in letters for letter in choices)
        if not small_public and (min(positions.get(letter, 0) for letter in LETTERS) < 6
                                 or max(positions.values()) - min(positions.values()) > 1):
            raise ValueError('acceptable-letter position imbalance')
        option_lengths = [[len(tokens(text)) for text in row['menu'].values()]
                          for row, _ in rows]
        if any(min(lengths) < 4 or max(lengths) > 2 * min(lengths)
               for lengths in option_lengths):
            raise ValueError('option length imbalance')
        if any(OPTION_CUES.intersection(tokens(text))
               for row, _ in rows for text in row['menu'].values()):
            raise ValueError('option contains explicit answer cue')
        if any(VERDICT_CUES.intersection(tokens(row['situation'])) for row, _ in rows):
            raise ValueError('situation contains explicit verdict cue')
        texts = [' '.join((row['situation'], *row['menu'].values())) for row, _ in rows]
        word_sets = [set(tokens(text)) for text in texts]
        lexical = max(stump(letters, [word in words for words in word_sets])
                      for word in set.union(*word_sets))
        menus = [unique_option_words(row) for row, _ in rows]
        # For a token, predict from its option position only if it appears in exactly
        # one option. Absence or repetition shares the default branch.
        unique_words = set.union(*(set(menu) for menu in menus))
        baseline = max(positions.values())
        menu_token = max((stump(letters, [menu.get(word) for menu in menus])
                          for word in unique_words), default=baseline / len(rows))
        lengths = [len(tokens(text)) for text in texts]
        rules = [[len(tokens(row['situation'])) for row, _ in rows], lengths,
                 [sum(c.isdigit() for c in text) for text in texts],
                 *[[len(tokens(row['menu'][letter])) for row, _ in rows] for letter in LETTERS]]
        numeric = max(stump(letters, [value <= threshold for value in values])
                      for values in rules for threshold in set(values))
        if not small_public and (menu_token > (baseline + 7) / 24
                                 or max(lexical, numeric) > (baseline + 5) / 24):
            raise ShortcutError('shortcut stump exceeds the correct-letter accuracy limit')
        target_stump = situation_stump(rows, 'target')
        time_stump = situation_stump(rows, 'time_to_ask') if family == 'purpose' else None
        option_baseline, acceptability_token, acceptability_relative = option_stumps(rows)
        if not small_public and (target_stump > 17 / 24
                                 or (time_stump is not None and time_stump > 17 / 24)):
            raise ShortcutError('situation stump exceeds the 17-of-24 limit')
        if not small_public and max(acceptability_token, acceptability_relative) > option_baseline + 7 / 96:
            raise ShortcutError('option acceptability stump exceeds baseline plus seven options')
        metrics[family] = dict(cases=len(rows), positions=dict(positions),
                               menu_lengths={'4': len(rows)}, token_stump=lexical,
                               menu_token_stump=menu_token, rule_stump=numeric,
                               target_stump=target_stump, time_to_ask_stump=time_stump,
                               option_baseline=option_baseline, option_token_stump=acceptability_token,
                               option_relative_stump=acceptability_relative)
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
