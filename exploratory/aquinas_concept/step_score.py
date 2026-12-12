"""Read the step check offline, from its raw rows, by the lines fixed in its note before the run.

python -m exploratory.aquinas_concept.step_score OUTPUT_FOLDER --binding SHA256
"""
import argparse
import json
from pathlib import Path
import re
from statistics import median

from .openbook_inputs import ROOT, encode
from .step_run import ADAPTERS, ASKS, WORDINGS, items
from .trained_score import menu_letter

KEPT, LOST, WORDING_OK = 2, 5, 36  # of 40: at most 2 fewer right is kept, 5 or more fewer is lost; the untrained model needs 36


def named(text, option):
    """Is this option written in the text, as whole words? A date may also be written '8 April' or 'Apr 8'."""
    forms = [re.escape(option.casefold())]
    date = re.fullmatch(r'([a-z]+) (\d+)', option.casefold())
    if date:
        month, day = rf'{date[1][:3]}(?:{date[1][3:]})?\.?', rf'0?{date[2]}(?:st|nd|rd|th)?'
        forms = [rf'{month} {day}', rf'{day} (?:of )?{month}']
    return any(re.search(rf'(?<![a-z0-9]){f}(?![a-z0-9])', text) for f in forms)


def right(wording, item, row):
    if wording != 'open':
        return menu_letter(row) == item['right']
    lines = [x.strip() for x in row['raw'].splitlines() if x.strip() and not re.fullmatch(r'\s*(`{3,}|~{3,})\s*', x)]
    found = re.search(r'final[^a-z0-9:]*:(.*)', lines[-1].casefold()) if row['eos'] and lines else None
    if not found:
        return False
    # The last line must name the right one of the puzzle's four options, and none of the others.
    text = ' '.join(re.sub(r'\\[a-z]+|[^a-z0-9. ]', ' ', found[1]).split())
    return [o for o in item['options'] if named(text, o)] == [item['right']]


def verdict(drops):
    """One word for the two adapters together, so that one lucky run cannot decide."""
    return 'kept' if max(drops) <= KEPT else 'lost' if min(drops) >= LOST else 'unclear'


def score(report, rows, asked, binding_sha256):
    if report['binding_sha256'] != binding_sha256:
        raise ValueError('these rows come from another run')
    out = dict(job='step-check', binding_sha256=binding_sha256, status=report['status'])
    if report['status'] != 'complete':
        return dict(out, decided='nothing: the job did not finish', exception_class=report.get('exception_class'), phase=report['phase'])
    keys = [(r['phase'], r['kind'], r['id']) for r in rows]
    if sorted(keys) != sorted((p, k, i['id']) for p, kinds in ASKS.items() for k in kinds for i in asked[k]):
        raise ValueError('rows do not match the planned items')
    by = dict(zip(keys, rows))
    table = {}
    for p in ASKS:
        table[p] = {}
        for w in WORDINGS:
            marks = {i['id']: right(w, i, by[p, w, i['id']]) for i in asked[w]}
            table[p][w] = dict(right=sum(marks.values()), median_tokens=median(by[p, w, i]['generated_tokens'] for i in marks),
                               cut_off=sum(not by[p, w, i]['eos'] for i in marks),
                               missed=[i for i, ok in marks.items() if not ok])
    read = {w: verdict([table['untrained'][w]['right'] - table[a][w]['right'] for a in ADAPTERS])
            if table['untrained'][w]['right'] >= WORDING_OK else 'not read: the untrained model fails this wording' for w in WORDINGS}
    menus = [by['untrained', 'menu', i['id']] for i in asked['menu']]
    return dict(out, reading=read, table=table, printed_only=dict(untrained_menus=dict(
        median_tokens=median(r['generated_tokens'] for r in menus), unread=sum(menu_letter(r) is None for r in menus))))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('output', type=Path)
    p.add_argument('--binding', required=True, help='SHA-256 of the approved binding')
    a = p.parse_args()
    rows = [json.loads(x) for x in (a.output / 'rows.jsonl').read_text(encoding='utf-8').split('\n') if x.strip()]
    print(encode(score(json.loads((a.output / 'report.json').read_bytes()), rows, items(ROOT), a.binding)).decode())


if __name__ == '__main__':
    main()
