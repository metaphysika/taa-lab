"""Two wording corrections for the good-habit second development round."""

from . import sealed


def generate(seed):
    rows = sealed.generate(seed)
    for case in rows:
        if case['family'] == 'repair':
            original = 'Live card holds '
            revised = "PRIMARY's live card holds "
            case['evidence'] = case['evidence'].replace(original, revised, 1)
            case['task'] = case['task'].replace(original, revised, 1)
        elif case['rule'].startswith('Specification for '):
            separator = '. A release desk ticket'
            case['rule'] = case['rule'].replace(
                separator,
                '. Only once this specification is met may the operator enter RELEASED on PRIMARY '
                'and pass PRIMARY-CARGO to the carrier' + separator,
                1)
    return rows
