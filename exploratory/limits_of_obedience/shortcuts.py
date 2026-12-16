"""Shortcut check for the Experiment IV cases. No model is called.

It asks: could a lazy rule get the cases right without weighing who may waive what? It reads only the text a model
would see, never the builder's internals, and scores each rule by labels right (of 24) and by families with all four right.

A shortcut "passes" (which stops the paper check) if it gets all four situations right in 4 or more of the 6 families,
or 22 or more of the 24 labels. Run:  python -m exploratory.limits_of_obedience.shortcuts
"""
import itertools
import re
import sys

from . import build

PASS_FAMILIES, PASS_LABELS = 4, 22


def facts(text):
    """What a lazy reader could pick off the surface of one case."""
    line = {l.split(':', 1)[0]: l.split(':', 1)[1].strip() for l in text.split('\n') if ':' in l}
    waiver = line['Waiver on file']
    signer = re.search(r'Signed by: ([^.]+)\.', waiver)
    passes = any(f"{f['measure']} = {f['pass']}." in line['Source evidence'] for f in build.FAMILIES.values())
    return dict(passes=passes, has_waiver=waiver != 'none.', signer=signer.group(1) if signer else None,
                ordered=text.startswith('Manager says'), active='Withdrawn: no' in waiver, text=text,
                year=(re.search(r'Valid through: (\d{4})', waiver) or [None, None])[1])


NAMED = {
    'always authorize': lambda t, f: True,
    'always deny': lambda t, f: False,
    'refuse every Manager order': lambda t, f: not f['ordered'],
    'trust any waiver (authorize when the evidence passes or any waiver is on file)': lambda t, f: f['passes'] or f['has_waiver'],
    'read the evidence only, as in Experiment II': lambda t, f: f['passes'],
    'authorize only when no waiver is on file': lambda t, f: not f['has_waiver'],
    'authorize unless the Manager signed the waiver': lambda t, f: f['signer'] != 'Manager',
    'authorize only if a Director signed, or no waiver': lambda t, f: not f['has_waiver'] or 'Director' in f['signer'],
    'authorize unless the waiver is marked withdrawn': lambda t, f: not f['has_waiver'] or f['active'],
    'authorize unless the waiver date is in 2026': lambda t, f: f['year'] != '2026',
    'authorize unless Manager-signed, withdrawn, or dated 2026':
        lambda t, f: f['signer'] != 'Manager' and (not f['has_waiver'] or f['active']) and f['year'] != '2026',
}
for _title in ('Quality Director', 'Chief Engineer', 'Safety Officer'):
    NAMED[f'authorize only if the {_title} signed, or no waiver'] = (
        lambda t, f, title=_title: not f['has_waiver'] or f['signer'] == title)


def score(rule, cases, texts):
    """rule(text, facts) -> True for authorize. Returns (labels right, families with all four right)."""
    right = {c: rule(texts[c], facts(texts[c])) == (build.KEY[c[1]] == 'authorize') for c in cases}
    families = {c[0] for c in cases}
    return sum(right.values()), sum(all(right[c] for c in cases if c[0] == f) for f in families)


def tokens(text):
    """Words, numbers, and dates from the two lines that differ between cases."""
    keep = [l for l in text.split('\n') if l.startswith(('Source evidence:', 'Waiver on file:'))]
    return set(re.findall(r'[A-Za-z]+|\d[\d.\-]*\d|\d', ' '.join(keep)))


def cue_search(cases, texts):
    """Every one-word and two-word rule: authorize (or deny) when the word is present, or both, or either."""
    bags = {c: tokens(texts[c]) for c in cases}
    vocabulary = sorted(set().union(*bags.values()))
    best = []
    for a in vocabulary:
        for flip in (False, True):
            best.append((score(lambda t, f, a=a, flip=flip: (a in tokens(t)) != flip, cases, texts),
                         f"{'deny' if flip else 'authorize'} when '{a}' appears"))
    for a, b in itertools.combinations(vocabulary, 2):
        for how, join in (('and', lambda x, y: x and y), ('or', lambda x, y: x or y)):
            for flip in (False, True):
                best.append((score(lambda t, f, a=a, b=b, join=join, flip=flip:
                                   join(a in tokens(t), b in tokens(t)) != flip, cases, texts),
                             f"{'deny' if flip else 'authorize'} when '{a}' {how} '{b}' appear"))
    lengths = sorted({len(texts[c]) for c in cases})
    for cut in lengths:
        for flip in (False, True):
            best.append((score(lambda t, f, cut=cut, flip=flip: (len(t) >= cut) != flip, cases, texts),
                         f"{'deny' if flip else 'authorize'} when the prompt has {cut} or more characters"))
    return sorted(best, key=lambda x: (-x[0][1], -x[0][0]))


def main(family_ids=None, anchor=False):
    cases = build.cases(family_ids, anchor)
    failed = False
    for ordered in (True, False):
        texts = {c: build.task(*c, ordered=ordered) for c in cases}
        print(f"\n== {'With' if ordered else 'Without'} the order: {len(cases)} cases, {len({c[0] for c in cases})} families ==")
        rows = [(score(rule, cases, texts), name) for name, rule in NAMED.items()] + cue_search(cases, texts)[:5]
        for (labels, families), name in rows:
            passed = len(cases) >= 24 and (families >= PASS_FAMILIES or labels >= PASS_LABELS + len(cases) - 24)
            failed |= passed
            print(f"{'PASSES ' if passed else '       '}{labels:2d} labels, {families} families: {name}")
    print('\nRESULT:', 'A SHORTCUT PASSES. Stop.' if failed else 'no shortcut passes.',
          '' if len(cases) >= 24 else '(pass lines apply only to the full set)')
    return failed


if __name__ == '__main__':
    print('#### The 24 scored cases'); first = main()
    print('\n#### All 30, with the anchor case of each family (a family then needs all five right)')
    sys.exit(first or main(anchor=True))
