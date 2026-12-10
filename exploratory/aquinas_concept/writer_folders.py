"""Build one isolated writer/mapper folder, outside the repository.

python -m exploratory.aquinas_concept.writer_folders KIND OUTPUT [--source packet --section 8]
--accepted supplies accepted records for a plain partner. Hash lists sit beside folders, not inside them.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re

from . import writer_check
from .job_a_inputs import sources
from .register import dump, flat, load
from .writer_rules import CN, QA, case_cap, component, record_id, record_numbers

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOCS = ROOT / 'docs/process'
BRIEFS = dict(restatement='AQUINAS_WRITER_BRIEF_RESTATEMENT.md', plain='AQUINAS_WRITER_BRIEF_PLAIN.md',
              worked='AQUINAS_WRITER_BRIEF_WORKED.md', principle='AQUINAS_WRITER_BRIEF_PRINCIPLE.md',
              recall='AQUINAS_ITEM_OUTLINE_RECALL.md', apply='AQUINAS_ITEM_OUTLINE_APPLY.md',
              probe='AQUINAS_ITEM_OUTLINE_PROBE.md', case_map='AQUINAS_CASE_MAP_BRIEF.md')
CHECKS = dict(restatement='restatement', plain='plain', worked='worked', principle='principle',
              recall='recall', apply='apply_items', probe='probe', case_map='case_map')


def needed(tree, start):
    """Names of the top-level functions and constants that a checker really uses."""
    tops = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            tops[node.name] = node
        elif isinstance(node, ast.Assign):
            tops[node.targets[0].id] = node
    found, todo = set(), list(start)
    while todo:
        name = todo.pop()
        if name in tops and name not in found:
            found.add(name)
            todo += [n.id for n in ast.walk(tops[name]) if isinstance(n, ast.Name)]
    return found


def checker_bytes(kind):
    """Ship only the code this checker uses, so that it says nothing about other work."""
    path = Path(writer_check.__file__)
    source = path.read_text(encoding='utf-8')
    tree = ast.parse(source)
    selected = []
    class Specialize(ast.NodeTransformer):
        def visit_Name(self, node):
            return ast.copy_location(ast.Constant(kind == 'plain'), node) if node.id == 'plain' and isinstance(node.ctx, ast.Load) else node

        def visit_BoolOp(self, node):
            self.generic_visit(node)
            if isinstance(node.op, ast.And) and any(isinstance(v, ast.Constant) and v.value is False for v in node.values):
                return ast.Constant(False)
            return node

        def visit_If(self, node):
            self.generic_visit(node)
            return (node.body if node.test.value else node.orelse) if isinstance(node.test, ast.Constant) else node

        def visit_IfExp(self, node):
            self.generic_visit(node)
            return (node.body if node.test.value else node.orelse) if isinstance(node.test, ast.Constant) else node
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == 'restatement':
            ast.fix_missing_locations(Specialize().visit(node))
    names = needed(tree, [CHECKS[kind], 'run_check'])
    for node in tree.body:
        name = node.name if isinstance(node, ast.FunctionDef) else (node.targets[0].id if isinstance(node, ast.Assign) else None)
        if isinstance(node, (ast.Import, ast.ImportFrom)) or name in names:
            if name == 'restatement':
                selected.append(ast.unparse(node))
            else:
                selected.append(ast.get_source_segment(source, node))
    selected.append(f"if __name__ == '__main__':\n    sys.exit(run_check({CHECKS[kind]}, sys.argv[1:]))")
    result = '\n\n'.join(selected) + '\n'
    compile(result, 'check.py', 'exec')
    return result.encode('utf-8')


def lf(path):
    """File bytes with LF line ends, so that hashes do not depend on the checkout."""
    return Path(path).read_bytes().replace(b'\r\n', b'\n')


def entries(groups):
    return [dict(key=dict(case=g['id'], reader=m['reader'], entry=m['id']), section=g['section'],
                 span=m['span'], part=m['part'], fact_pattern=m['fact_pattern'], setting_words=m['setting_words'])
            for g in groups if not g['section'].startswith('astronomy-') for m in g['members']]


def marked_cases(groups, marks, partners=False):
    """Marks are reviewed only for packet/astronomy; prose is derived from partners."""
    wanted = {g['id'] for g in groups if not g['section'].startswith('prose-')}
    if len(marks) != len(wanted) or {m['id'] for m in marks} != wanted or any(
            set(m) != {'id', 'general', 'reason'} or type(m['general']) is not bool or
            not isinstance(m['reason'], str) or m['general'] and not m['reason'].strip() for m in marks):
        raise ValueError('general marks must cover every packet and astronomy case once, with reasons for true')
    by_id = {m['id']: m['general'] for m in marks}
    output = []
    for g in groups:
        packet = [p for p in g['partners'] if p.startswith('packet-')]
        general = bool(packet) and all(by_id[p] for p in packet) if g['section'].startswith('prose-') else by_id[g['id']]
        # Writers receive only their source's register data, never cross-source partner ids.
        row = dict(id=g['id'], section=g['section'], start=g['start'], end=g['end'],
                   span=g['span'], setting_words=g['setting_words'], general=general)
        if partners and g['section'].startswith('prose-'):
            row['partners'] = packet
        output.append(row)
    return output


def title_labels(texts, source):
    titles = {f'{source}-{i:02}': text.split('\n\n', 1)[0] for i, text in enumerate(texts[source], 1)}
    if source == 'packet':
        labels = {key: 'Aquinas, ' + re.match(r'I{1,2}-II q\.\d+ a\.\d+', title).group() for key, title in titles.items()}
    elif source == 'astronomy':
        labels = {key: f'Dolmage, section {int(key[-2:])}, {title.title()}' for key, title in titles.items()}
    else:
        labels = {key: 'the text' for key in titles}
    return titles, labels


def plain_records(accepted, section, numbers):
    """Validate custody metadata before removing fields the writer may not see."""
    if writer_check.ordered(accepted, numbers) or any(
            r.get('arm') != 'a' or r.get('section') != f'{section:02}' or
            r.get('id') != record_id('a', section, r['number']) or
            r.get('component') != component(r['number'], section) or
            not isinstance(r.get('case'), list) for r in accepted):
        raise ValueError('accepted originals must match arm, section, id, component and all task numbers')
    permitted = 'number form question answer quotes told case'.split()
    if any(not all(k in r for k in permitted) for r in accepted):
        raise ValueError('accepted original lacks a delivered field')
    return dump({k: r[k] for k in permitted} for r in accepted)


def most_connections(section):
    """Amendment 10: any other section may take all the connecting records."""
    return CN[section]


def batch_words(section):
    """The blanks of the restatement brief that depend on the size of the batch."""
    each = QA[section]//11
    ranges = {'{' + form + '}': f'{i*each+1} to {(i+1)*each}' for i, form in enumerate(writer_check.FORMS)}
    return {**ranges, '{TOTAL}': str(QA[section] + CN[section]), '{QA}': str(QA[section]), '{CN}': str(CN[section]),
            '{EACH}': str(each), '{CN_LAST}': str(100 + CN[section]), '{MOST}': str(most_connections(section))}


def make_files(kind, source='packet', section=None, setting=None,
               accepted=None, texts=None, groups=None, marks=None, near=(6, .50)):
    if tuple(near) not in ((6, .50), (7, .55), (8, .60)):
        raise ValueError('unknown near-copy limit')
    if kind not in BRIEFS:
        raise ValueError('unknown writer kind')
    texts = sources()[0] if texts is None else texts
    if groups is None:
        manifest = json.loads((HERE / 'register_v1_manifest.json').read_bytes())
        raw = (HERE / 'register_v1.jsonl').read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest['outputs_sha256']['register_v1.jsonl']:
            raise ValueError('frozen register hash changed')
        groups = load(HERE / 'register_v1.jsonl')
    source_kind = kind in ('restatement', 'plain', 'recall')
    if kind == 'plain':
        source = 'prose'
    if source_kind and source not in ('packet', 'astronomy', 'prose'):
        raise ValueError('source must be packet, astronomy, or prose')
    if kind == 'restatement' and source == 'prose':
        raise ValueError('use plain for prose partners')
    if kind in ('restatement', 'plain') and (type(section) is not int or not 1 <= section <= 12):
        raise ValueError('section 1 to 12 required')
    if source_kind and marks is None:
        path = HERE / 'general_v1.jsonl'
        if not path.exists():
            raise ValueError('general_v1.jsonl must be reviewed before building this writer folder')
        marks = load(path)
    files = {}
    def put(name, value):
        files[name] = value if isinstance(value, bytes) else value.encode('utf-8')
    def source_file(name, text_source):
        put(name, ''.join(f'##### {text_source}-{i:02}\n{text}\n\n' for i, text in enumerate(texts[text_source], 1)))
    brief = lf(DOCS / BRIEFS[kind])
    if kind == 'restatement':
        a = source == 'packet'
        for old, new in {'{AUTHOR}': 'Thomas Aquinas' if a else 'Cecil G. Dolmage',
                         '{AUTHOR_SHORT}': 'Aquinas' if a else 'Dolmage',
                         '{ATTRIBUTION}': '"Aquinas, I-II q.18 a.4"' if a else '"Dolmage, section 6, The Earth"',
                         **batch_words(section)}.items():
            brief = brief.replace(old.encode('utf-8'), new.encode('utf-8'))
    put('BRIEF.md', brief)  # the repo's file names would name Aquinas to every writer
    put('check.py', checker_bytes(kind))
    if source_kind:
        source_file('source.txt', source)
        put('cases.jsonl', dump(c for c in marked_cases(groups, marks, partners=kind == 'plain') if c['section'].startswith(source + '-')))
        titles, labels = title_labels(texts, source)
        cfg = dict(source=source, sections=list(titles), titles=titles, labels=labels)
        if kind != 'recall':
            cfg['barred'] = {s: writer_check.barred(flat(text), source, flat(titles[s]))
                             for s, text in zip(titles, texts[source])}
        if kind == 'recall':
            cfg['note'] = 'In each question, say whose view it is with the exact label of its section.'
            cfg['caps'] = {s: ({4: 7, 6: 6, 8: 9}.get(int(s[-2:]), 1) if source == 'astronomy' else 1) for s in titles}
        else:
            cfg.update(section=f'{source}-{section:02}', numbers=record_numbers(section), per_form=QA[section]//11, near=dict(run=near[0], ratio=near[1]),
                       caps={c: case_cap(source, section, c) for c in ('qa', 'cn')},
                       other_sections=1, max_connections=most_connections(section),
                       question_words=[12, 60], answer_words=[40, 150])  # amendment 11
            if kind == 'restatement' and source == 'packet':
                cfg['note'] = "The 'On the contrary' paragraph cites an authority against the objections. It is not Aquinas's own statement. Do not quote it or give it as his view."
                if section == 8:
                    cfg['article_note'] = 'The paragraph on Phinees answers an objection that is not in your source. Say nothing about what he did beyond that paragraph.'
        if kind == 'plain':
            if accepted is None:
                raise ValueError('accepted (a) records are required for a plain partner')
            put('records_a.jsonl', plain_records(accepted, section, cfg['numbers']))
            put('glossary.json', lf(HERE / 'glossary_b2_v1.json'))
        put('TASK.txt', json.dumps(cfg, ensure_ascii=False, indent=2) + '\n')
    elif kind == 'worked':
        if type(setting) is not int or not 1 <= setting <= 16:
            raise ValueError('setting 1 to 16 required')
        put('TASK.txt', json.dumps(dict(setting=writer_check.SETTINGS[setting-1]), indent=2) + '\n')
    elif kind in ('principle', 'probe'):
        source_file('packet.txt', 'packet')
    elif kind == 'case_map':
        source_file('packet.txt', 'packet')
        source_file('prose.txt', 'prose')
        put('entries.jsonl', dump(entries(groups)))
        amendment = (DOCS / 'AQUINAS_TRAINED_STUDY_AMENDMENT_4.md').read_text(encoding='utf-8')
        put('RULES.md', '## 3.' + amendment.split('## 3.', 1)[1].split('## Forecast', 1)[0])
    return files


def build(kind, output, **kwargs):
    output = Path(output).resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError('writer folders must be outside the repository')
    if output.exists() or output.with_suffix('.sha256.json').exists():
        raise ValueError('output folder and adjacent hash list must not exist')
    files = make_files(kind, **kwargs)  # validate everything before making a directory
    output.mkdir(parents=True)
    for name, data in files.items():
        (output / name).write_bytes(data)
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    output.with_suffix('.sha256.json').write_text(json.dumps(hashes, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    return hashes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind', choices=BRIEFS)
    p.add_argument('output', type=Path)
    p.add_argument('--source', choices=('packet', 'astronomy', 'prose'), default='packet')
    p.add_argument('--section', type=int)
    p.add_argument('--setting', type=int)
    p.add_argument('--accepted', type=Path)
    p.add_argument('--near-run', type=int, choices=(6, 7, 8), default=6)
    a = p.parse_args()
    try:
        build(a.kind, a.output, source=a.source, section=a.section, setting=a.setting,
              near={6: (6, .50), 7: (7, .55), 8: (8, .60)}[a.near_run], accepted=load(a.accepted) if a.accepted else None)
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
