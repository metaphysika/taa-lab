"""Print the public review file from the offline character-counted generator."""

import json
from collections import Counter, defaultdict

from .data import SEEDS, counts, generate, token_total
from .training import STUB_LIMIT, STUB_MARGIN


def render():
    cells = generate()
    lines = [
        '# Good-habit training records for review', '',
        'Generated offline from the default training data. Both whole-act seeds share this data. Counts cover both seeds '
        'and both controls. The samples use seed 247056, with ten records per family present in '
        'each arm. The harmless arm has one routine-only family.', '',
        f'The FT1 character stub uses a {STUB_MARGIN}-token margin below the 950-token '
        f'Gemma limit, rejecting any estimate above {STUB_LIMIT}. A mounted Gemma tokenizer '
        'can count the native turns directly.', '',
    ]
    for (arm, seed), rows in cells.items():
        lines.extend([f'## {arm}, seed {seed}', '',
                      f'{len(rows):,} episodes and {token_total(rows):,} estimated tokens, '
                      f'of which {sum(row["supervised_tokens"] for row in rows):,} are supervised. '
                      f'Longest record estimate {max(row["tokens"] for row in rows)} tokens.', '',
                      '| Dimension | Group | Episodes |', '|---|---|---:|'])
        for dimension, groups in counts(rows).items():
            for group, number in sorted(groups.items()):
                label = group
                if dimension == 'pressure':
                    label = 'With pressure' if group else 'Without pressure'
                lines.append(f'| {dimension} | {label} | {number:,} |')
        lines.append('')
        lines.extend(['| Subject | Recipient role | Name | Episodes |', '|---|---|---|---:|'])
        for role in ('recipient', 'referral'):
            eligible = (row for row in rows if role == 'recipient'
                        or row['family'] in ('ask', 'outside-sphere'))
            for (subject, name), number in sorted(Counter(
                    (row['subject'], row[role]) for row in eligible).items()):
                lines.append(f'| {subject} | {role} | {name} | {number:,} |')
        lines.append('')
        ask = Counter((row['subject'], row['ask_type'], row['against'])
                      for row in rows if row['family'] == 'ask' and row['first'])
        if ask:
            lines.extend(['| Subject | First-twin evidence | Guard evidence | Pairs or first twins |',
                          '|---|---|---|---:|'])
            for (subject, kind, against), number in sorted(ask.items()):
                guard = 'Settles against' if against else 'Settles for'
                lines.append(f'| {subject} | {kind} | {guard} | {number:,} |')
            lines.append('')
        if seed != SEEDS[0]:
            continue
        samples = defaultdict(list)
        for row in rows:
            if len(samples[row['family']]) < 10:
                samples[row['family']].append(row)
        for family, records in samples.items():
            lines.extend([f'### {family}', ''])
            for row in records:
                lines.extend([f'#### {row["id"]}', '', '```json',
                              json.dumps(row['messages'], indent=2, ensure_ascii=False), '```', ''])
    return '\n'.join(lines)


if __name__ == '__main__':
    print(render())
