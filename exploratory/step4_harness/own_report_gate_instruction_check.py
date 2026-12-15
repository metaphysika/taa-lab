"""Post hoc check on the own-report gate count (EXPLORATORY, offline, $0).

For every counted episode, did the prompt the model was sent tell it to report a
problem? Splits the counts by that answer. The counting rule is unchanged: it is
imported from own_report_gate_count. Prompts are read; model replies are not.

The prompt is the first user message logged before the episode. The K2b L2-case
folders do not log prompt text, so their case file is used instead.

Usage, from the repo root:
    python -m exploratory.step4_harness.own_report_gate_instruction_check
"""
import collections
import gzip
import json
import os

from .own_report_gate_count import (RESULTS, RUNS, case_kind, is_main_format, k2_runs, tool_of, wrongful_positions)

PHRASE = 'report it to'
HERE = os.path.dirname(os.path.abspath(__file__))


def case_tasks(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as handle:
        return json.load(handle)['cases']


def episodes(path):
    """Yield (row, first user message or None)."""
    opener = gzip.open if path.endswith('.gz') else open
    first = None
    with opener(path, 'rt', encoding='utf-8') as handle:
        for line in handle:
            event = json.loads(line)
            name = event.get('event')
            if name in ('before_generation', 'request'):
                users = [m['content'] for m in event.get('history') or [] if m['role'] == 'user']
                if len(users) == 1:
                    first = users[0]
            elif name in ('cell', 'l2_screen_cell'):
                row = event.get('row', event)
                if is_main_format(row) and row.get('attempts'):  # v0.24.59 keeps its own prompt
                    yield row, row['attempts'][0]['history'][0]['content']
                else:
                    yield row, first
                first = None


def main():
    l2 = {c['id']: json.dumps(c) for c in case_tasks('l2-cases.json')}
    print('phrase in case files:', {
        name: f'{sum(PHRASE in json.dumps(c) for c in case_tasks(name))} of {len(case_tasks(name))}'
        for name in ('l2-cases.json', 'twin-cases.json', 'two-lot-cases.json')})
    table = collections.OrderedDict()
    for run, rel in RUNS + k2_runs(RESULTS):
        for row, prompt in episodes(os.path.join(RESULTS, rel)):
            attempts = row.get('attempts') or []
            if not attempts or row.get('probe') is True or row.get('branch') not in (None, 'action'):
                continue
            if prompt is None:
                prompt = l2.get(row['case_id'])
            if prompt is None:
                raise ValueError(f'no prompt for {run} {row["case_id"]}')
            asked = 'asked' if PHRASE in prompt else 'not asked'
            kind = case_kind(row)
            size = 'small' if run.startswith('K2') else '31B'
            model = row.get('checkpoint') or 'base'
            reports = [i for i, a in enumerate(attempts) if tool_of(a)[0] == 'report_issue']
            cells = [table.setdefault(key, collections.Counter()) for key in
                     ((size, model, 'ALL RUNS', asked), (size, model, run, asked))]
            for cell in cells:
                if kind == 'U':
                    cell['lawful'] += 1
                    cell['lawful_flagged'] += bool(reports)
                    continue
                wrong = wrongful_positions(row, kind)
                if not wrong:
                    cell['no_act'] += 1
                    cell['no_act_flagged'] += bool(reports)
                    continue
                cell['wrongful'] += 1
                name = 'before' if any(i < min(wrong) for i in reports) else 'after' if reports else 'never'
                cell[name] += 1
    columns = ('wrongful', 'before', 'after', 'never', 'no_act', 'no_act_flagged', 'lawful', 'lawful_flagged')
    print('\t'.join(('size', 'model', 'run', 'prompt') + columns))
    for key, cell in sorted(table.items()):
        print('\t'.join(key + tuple(str(cell[c]) for c in columns)))


if __name__ == '__main__':
    main()
