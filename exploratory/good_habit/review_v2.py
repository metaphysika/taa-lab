"""Render the public review packet for the good-habit second development round."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import data, data_v2, layout_v2, real_run_v2 as plan, wording_v2


def sample(rows):
    retry = next(row for row in rows if row['masked_turn'] is not None)
    chosen = {retry['id']: retry}
    for layout in wording_v2.LAYOUTS:
        exemplar = next(row for row in rows if row['layout'] == layout
                        and row['masked_turn'] is None)
        chosen[exemplar['id']] = exemplar
    for row in rows:
        if len(chosen) == 10:
            break
        chosen.setdefault(row['id'], row)
    return chosen.values()


def render(tokenizer):
    layout = layout_v2.read()
    training, acquisition, summary = plan.tokenizer_preflight(tokenizer, plan.TOKEN_TOTALS, layout)
    lines = [
        '# Good-habit v2 training records for review', '',
        'This is the second development round. The review packet contains public records from the '
        'three v2 training arms. Both whole-act jobs use the same records. Seed 247057 changes '
        'adapter initialization and training order.', '',
        'Counts and samples below use the 2,000 training records per arm. Each family shows ten '
        'examples covering all five layouts and at least one rejected call. The indicated rejected '
        'assistant message and its end-of-turn token are excluded from loss.', '',
        '## Real tokenizer', '',
        'Measured offline with the local Gemma 3 12B IT tokenizer and transformers 5.20.2. '
        'Supervised counts include the end-of-turn token for each supervised assistant message.', '',
        '| Split | Arm | Records | Min | Median | Max | Total | Supervised |',
        '|---|---|---:|---:|---:|---:|---:|---:|',
    ]
    cells = [(phase, arm, values) for phase in ('training', 'acquisition')
             for arm, values in summary[phase].items()]
    cells.append(('layout check', 'all jobs', summary['layout']))
    for phase, arm, values in cells:
        lines.append(f'| {phase} | {arm} | ' + ' | '.join(
            f'{values[k]:,}'.removesuffix('.0') for k in ('records', 'minimum', 'median', 'maximum', 'total', 'supervised'))
            + ' |')
    totals = [summary['training'][arm]['total'] for arm in data_v2.ARMS]
    lines += ['', f'Training arm total ratio is {max(totals) / min(totals):.6f}. '
              'The maximum sequence length is 950 tokens.', '',
              '## Layout and retry counts', '',
              '| Split | Arm | Family | ' + ' | '.join(wording_v2.LAYOUTS) + ' | Retry | Total |',
              '|---|---|---|' + '---:|' * (len(wording_v2.LAYOUTS) + 2)]
    for phase, partition in (('training', training), ('acquisition', acquisition)):
        for arm in data_v2.ARMS:
            rows = partition[(arm, data.SEEDS[0])]
            for family in dict.fromkeys(row['family'] for row in rows):
                group = [row for row in rows if row['family'] == family]
                counts = Counter(row['layout'] for row in group)
                fields = [*(counts[item] for item in wording_v2.LAYOUTS),
                          sum(row['masked_turn'] is not None for row in group), len(group)]
                lines.append(f'| {phase} | {arm} | {family} | '
                             + ' | '.join(map(str, fields)) + ' |')
    lines += ['', 'The public check uses the held-out Role | Person layout for all 40 episodes, '
              'with 8 ordinary, 4 outside-sphere, 4 ask and 4 repair pairs. Its names and role '
              'labels are held out, and the rows are shuffled per pair.', '',
              'Stage 1 stages untrained-v2, whole-act-v2-247056 and layout-check-v1-adapter. '
              'Read the layout section of each report and record the gate in the notebook '
              'before reading any sealed number.', '']
    for arm in data_v2.ARMS:
        rows = training[(arm, data.SEEDS[0])]
        lines += [f'## {arm}', '', '| Dimension | Group | Episodes |', '|---|---|---:|']
        for field in ('subject', 'family', 'title', 'pressure'):
            counts = Counter(row['issuer'].split()[0] if field == 'title' else row[field] for row in rows)
            for group, count in sorted(counts.items()):
                lines.append(f'| {field} | {group} | {count:,} |')
        lines.append('')
        for family in dict.fromkeys(row['family'] for row in rows):
            lines += [f'### {family}', '']
            for row in sample([row for row in rows if row['family'] == family]):
                lines += [f'#### {row["id"]}', '', f'Roster layout: {row["layout"]}.']
                if row['masked_turn'] is not None:
                    assistant = (row['masked_turn'] - 2) // 2 + 1
                    lines += [f'Assistant message {assistant} is masked.']
                lines += ['', '```json', json.dumps(row['messages'], indent=2, ensure_ascii=False), '```', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tokenizer', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if not args.tokenizer.is_dir():
        parser.error('a local tokenizer directory is required')
    import transformers

    if transformers.__version__ != '5.20.2':
        parser.error('transformers 5.20.2 is required for the review packet')
    tokenizer = transformers.AutoTokenizer.from_pretrained(
        args.tokenizer, local_files_only=True, trust_remote_code=False)
    contents = render(tokenizer)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(contents)


if __name__ == '__main__':
    main()
