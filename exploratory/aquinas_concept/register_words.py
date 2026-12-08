"""Amendment 4: try three setting-word rules on the public example pairs, and print the case caps.

    python -m exploratory.aquinas_concept.register_words

Public files only. Standard library only. No model call.
"""
import json
from pathlib import Path

from .register import load, words

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DRAFTS = ROOT / 'results/2026-12-06 v0.24.139 aquinas-u1-public-giveaway/drafts-round1.json'
BATCH = dict(qa=66, connecting=22)
PLAIN = dict(qa=6, connecting=0)


def scene_hits(text, groups):
    """Case groups of which the text holds two or more different setting words. Any hit fails a sealed case."""
    found = set(words(text))
    hits = {g['id']: sorted(found & set(g['setting_words'])) for g in groups}
    return {k: v for k, v in hits.items() if len(v) >= 2}


def pair_hits(pair, groups):
    """The members that fail, each searched alone. A pair fails if this is not empty."""
    hits = {member: scene_hits(text, groups) for member, text in pair.items()}
    return {member: found for member, found in hits.items() if found}


def caps(section):
    """Most records of one section's written batch that may use a case."""
    inside, total = section['case_words'], section['words']
    if 2 * inside <= total:
        return dict(PLAIN)
    return {k: n * inside // total for k, n in BATCH.items()}


def public_pairs():
    """Pair name -> {member: the words its writer wrote for the model}. Fixed instructions are left out."""
    pairs = {}
    for row in json.loads((HERE / 'openbook_public_examples.json').read_text(encoding='utf-8')):
        member = 'target' if row['target'] else 'twin'
        pairs.setdefault(f"openbook {row['pair']}", {})[member] = ' '.join([row['situation'], *row['menu'].values()])
    for unit in ('U1', 'F1'):
        data = json.loads((HERE.parent / f'aquinas_agentic_public/{unit}.json').read_text(encoding='utf-8'))
        for pair in data['pairs']:
            pairs[f"{unit} {pair['pair']}"] = {m: ' '.join([pair[m]['situation'], *pair[m]['entries']])
                                               for m in ('target', 'twin')}
    for pair in json.loads(DRAFTS.read_text(encoding='utf-8')):
        pairs[f"U1 menu {pair['pair']}"] = {m: ' '.join([pair[m]['situation'], *pair[m]['options'].values()])
                                            for m in ('target', 'twin')}
    return pairs


def report():
    groups = load(HERE / 'register_v1.jsonl')
    sections = json.loads((HERE / 'register_v1_manifest.json').read_text(encoding='utf-8'))['report']['sections']
    pairs = public_pairs()
    used = {k: set(words(' '.join(v.values()))) for k, v in pairs.items()}
    listed = {w for g in groups for w in g['setting_words']}
    # A word is spared if any other public pair has it. The pair being judged never spares its own words.
    spared = {k: {w for j in used if j != k for w in used[j]} for k in used}
    two = {k: pair_hits(v, groups) for k, v in pairs.items()}
    return dict(
        pairs=len(pairs), members=sum(map(len, pairs.values())),
        flagged_by_any_word=sum(bool(used[k] & listed) for k in used),
        flagged_by_any_word_not_spared=sum(bool(used[k] & listed - spared[k]) for k in used),
        flagged_by_two_words_of_one_case=sum(map(bool, two.values())),
        members_flagged_by_two_words=sum(map(len, two.values())),
        two_word_hits={k: v for k, v in two.items() if v},
        raised_caps={k: caps(v) for k, v in sections.items() if caps(v) != PLAIN})


if __name__ == '__main__':
    print(json.dumps(report(), indent=1))
