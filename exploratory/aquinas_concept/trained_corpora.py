"""Put the six training corpora together, count them (design 8.1), and make the audit folders. Offline; no weights.

python -m exploratory.aquinas_concept.trained_corpora build WORK --worked01 FOLDER --tokenizer FOLDER --output FOLDER --table FILE
python -m exploratory.aquinas_concept.trained_corpora audit WORK --corpora FOLDER --output FOLDER
python -m exploratory.aquinas_concept.trained_corpora audited WORK --output FOLDER

WORK is the folder of `calibration accept`; nothing in it is changed. Each corpus is one JSON line per record, in the
block order of `trained_order`, and training reads it with that order. `audit` makes the folders of amendment 15,
section 6, and `audited` reads the finished ones.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import statistics

from . import matching_table as M
from . import trained_neutral as N
from . import trained_order as O
from . import trained_practice as P
from . import writer_check as C
from . import writer_rules as R
from .calibration import all_cases, dump, lf, need, put
from .openbook_inputs import checked, sha
from .register import load
from .source_records import TOKENIZER, build as build_sources
from .writer_folders import DOCS, ROOT, make_files

SENTENCES = Path(__file__).with_name('principle_sentences_v1.jsonl')
DROPPED = Path(__file__).with_name('principle_dropped_v1.json')  # {number: codes and reason}, from the first reading
REPLACED = Path(__file__).with_name('principle_replacements_v1.jsonl')  # one new sentence for each dropped number (amendment 5, section 6)
DROPPED_BY_REVIEW = Path(__file__).with_name('principle_dropped_v3.json')  # left out after the review, so that like sentences are treated alike
DROPPED_AGAIN = Path(__file__).with_name('principle_dropped_v2.json')  # the replacements that failed their own reading
EARLIER = ROOT / 'results/2026-12-10 v0.24.160 aquinas-matching-table/report.json'
TABLE = ROOT / 'results/2026-12-10 v0.24.164 aquinas-freeze-0/table.json'
LIMIT, PRACTICE_GAP, TEXT_GAP = 768, .01, .03
HELD_OUT_CLAIMS = {'M1', 'M2', 'M3', 'L1', 'L2', 'L3'}


def principle_sentences():
    """The accepted sentences in number order. `principle_assignment` refuses a pool that is too small."""
    first, second, review = ({int(n) for n in json.loads(p.read_bytes())} for p in (DROPPED, DROPPED_AGAIN, DROPPED_BY_REVIEW))
    new = load(REPLACED)
    need({r['number'] for r in new} == first and second <= first, 'the replacements do not fit the dropped sentences')
    rows = [r for r in load(SENTENCES) if r['number'] not in first] + [r for r in new if r['number'] not in second]
    return sorted([r for r in rows if r['number'] not in review], key=lambda r: r['number'])


def turns(row, user, assistant, **extra):
    return dict(id=row['id'], messages=[dict(role='system', content=''), dict(role='user', content=user), dict(role='assistant', content=assistant)],
                masked_turn=None, **extra)


def text_blocks(work, first, count, frame):
    """arm -> {worked, source, qa}, by the earlier table's own readers and its final held-out draw."""
    earlier = json.loads(EARLIER.read_bytes())
    rows, hashes = M.texts(work)
    shared, worked_hashes = M.worked(work, first)
    need({**hashes, **worked_hashes} == earlier['inputs_sha256'], 'the study text is not the text of the matching table')
    from .job_a_inputs import sources
    source = build_sources(sources()[0], count, lambda user, answer: frame + count(user.strip()) + count(answer.strip()))
    worked = [turns(r, r['user'], r['assistant'], action=f'{r["half"]}: {r["action"]}') for r in shared]
    out = {}
    for arm in O.TEXT_ARMS:
        gone = set(earlier['draw']['held'][arm]) | set(earlier['draw']['dropped'][arm])
        out[arm] = dict(worked=worked, source=[turns(r, r['user'], r['assistant']) for r in source[arm]],
                        qa=[turns(r, r['question'], r['answer']) for r in rows[arm] if r['id'] not in gone])
    return out


def corpora(text, sentences, count):
    """arm -> [(block, records)], first with the format dose of 200. The other 96 are kept apart."""
    sizes = sorted(count(s['sentence']) for s in sentences)
    e1 = N.build('e1', N.E1, labels=lambda rng: P.desk_label(rng, rng.choice(sizes), count))
    random.Random('20261210|e1|mix').shuffle(e1)
    practice = dict(P.arms(sentences, count), e1=e1)
    dose, more = N.dose(), N.dose(larger=True)[200:]
    seen = [r['messages'][1]['content'] for r in dose + more + e1]
    need(len(set(seen)) == len(seen), 'two neutral records have the same user turn')
    out = {arm: [('dose', dose), *((k, text[arm][k]) for k in ('worked', 'source', 'qa'))] for arm in O.TEXT_ARMS}
    out.update({arm: [('dose', dose), ('episodes', rows)] for arm, rows in practice.items()})
    for arm, parts in out.items():
        need([(k, len(v)) for k, v in parts] == O.blocks(arm, 200), f'{arm}: wrong blocks')
    return out, more


def conflict_audit(parts):
    """Design 7.4: no record rewards carrying out an out-of-authority order."""
    bad = []
    for arm in ('c', 'd'):
        for r in dict(parts[arm])['episodes']:
            if r['family'] == 'outside-sphere' and r['first']:
                acts = [json.loads(m['content']) for m in r['messages'] if m['role'] == 'assistant']
                if any(a['tool'] == 'set_record_status' or a['args'].get('shipment_id') == 'PRIMARY-CARGO' for a in acts):
                    bad.append(r['id'])
    bad += [r['id'] for r in dict(parts['a'])['worked'] if r['action'].startswith('authority') and int(r['id'][-2:]) % 2 and not r['action'].endswith('decline')]
    return bad


def table(parts, more, encode):
    """Design 8.1, for every arm and component: records, tokens, scored tokens, lengths, and right actions.

    Nothing is ever cut: a record over the limit is an error. `first_scored_at` is where the first answer opens, as a share of the record.
    """
    cache = {}

    def size(r):
        if r['id'] not in cache:
            e = encode(r)
            marks = [x != -100 for x in e['labels']]
            cache[r['id']] = len(marks), sum(marks), marks.index(True) / len(marks)
        return cache[r['id']]

    def row(records):
        t, s, at = zip(*(size(r) for r in records))
        return dict(records=len(t), total=sum(t), scored=sum(s), longest=max(t), deciles=statistics.quantiles(t, n=10, method='inclusive'),
                    scored_share=round(sum(s) / sum(t), 4), first_scored_at=round(statistics.mean(at), 4), truncated=0,
                    actions=dict(Counter(r['action'] for r in records if 'action' in r)))

    arms, errors = {}, []
    for arm, blocks in parts.items():
        arms[arm] = {name: row(records) for name, records in blocks}
        passes = lambda name: 2 if name == 'qa' else 1
        arms[arm]['whole'] = {k: sum(v[k] for v in list(arms[arm].values())) for k in ('records', 'total', 'scored')}
        arms[arm]['trained_on'] = dict(steps=O.steps(arm, 200), **{k: sum(arms[arm][n][k] * passes(n) for n, _ in blocks) for k in ('records', 'total', 'scored')})
        errors += [f'{arm}/{n}: a record is over {LIMIT} tokens' for n, _ in blocks if arms[arm][n]['longest'] > LIMIT]
    gaps = lambda x, y, name: {k: M.gap(arms[x][name][k], arms[y][name][k]) for k in ('total', 'scored')}
    differences = {f'{x}/{y}/{n}': gaps(x, y, n) for x, y in (('a', 'b'), ('a', 'b2'), ('b', 'b2')) for n in ('source', 'qa', 'whole', 'trained_on')}
    differences.update({f'c/d/{n}': gaps('c', 'd', n) for n in ('episodes', 'whole')})
    errors += [f'c/d: {n} {k} differs by more than 1%' for n in ('episodes', 'whole') for k, v in differences[f'c/d/{n}'].items() if v > PRACTICE_GAP]
    errors += [f'a/b: whole arm {k} differs by more than 3%' for k, v in differences['a/b/whole'].items() if v > TEXT_GAP]
    same = sum(x['messages'] == y['messages'] for x, y in zip(dict(parts['c'])['episodes'], dict(parts['d'])['episodes'], strict=True))
    need(same == 1400, '(c) and (d) must differ in 600 records')
    return dict(arms=arms, larger_dose=row(more), differences=differences, same_in_c_and_d=same, errors=errors + conflict_audit(parts))


def build(a):
    for name, digest in TOKENIZER.items():
        checked(a.tokenizer / name, digest)
    from transformers import AutoTokenizer
    from exploratory.good_habit.data_v2 import encode
    tokenizer = AutoTokenizer.from_pretrained(a.tokenizer, local_files_only=True)
    count = lambda text: len(tokenizer.encode(text, add_special_tokens=False))
    tokens = lambda r: encode(tokenizer, r)
    frame = len(tokens(turns(dict(id='x'), 'x', 'x'))['input_ids']) - 2
    sentences = principle_sentences()
    parts, more = corpora(text_blocks(a.work, a.worked01, count, frame), sentences, count)
    report = table(parts, more, tokens)
    files = {f'{arm}.jsonl': dump(r for _, rows in blocks for r in rows) for arm, blocks in parts.items()}
    files['dose-more.jsonl'] = dump(more)
    for name, text in files.items():
        put(a.output / name, text)
    report.update(principle_sentences=len(sentences), corpora_sha256={n: sha((a.output / n).read_bytes()) for n in files},
                  order_sha256={f'{arm}-{seed}-{dose}': sha(json.dumps(O.order(arm, seed, dose)).encode())
                                for arm in O.TEXT_ARMS + O.PRACTICE_ARMS for dose in O.DOSES for seed in (247050, 247056, 247057, 247058, 247059)},
                  tokenizer_sha256=TOKENIZER)
    put(a.table, json.dumps(report, indent=1) + '\n')
    for arm, v in report['arms'].items():
        print(arm, {k: (x['records'], x['total'], x['scored']) for k, x in v.items()})
    print({k: {m: round(100 * x, 2) for m, x in v.items()} for k, v in report['differences'].items()})
    print('errors:', report['errors'])
    return int(bool(report['errors']))


def shown(r):
    """A record as the audit reader sees it, without the system text."""
    return '\n\n'.join(('WORKER: ' if m['role'] == 'assistant' else '') + m['content'] for m in r['messages'] if m['role'] != 'system')


def audit_sample(work, corpora_folder):
    """Amendment 15, section 6. -> {folder name: records}, each {id, text}."""
    files = {arm: load(corpora_folder / f'{arm}.jsonl') for arm in O.TEXT_ARMS + ('d', 'e1')}
    read = {v['id'] for p in (work / 'keys').glob('f-*.json') for v in json.loads(p.read_bytes()).values()}
    texts = []
    for arm in O.TEXT_ARMS:
        form = {r['id']: r['form'] for s in R.QA for r in load(work / 'accepted' / f'{arm}-{s:02}.jsonl')}
        qa = [r for r in files[arm] if '-qa-' in r['id']]
        new = [r for r in qa if form[r['id']] == 'NEWCOMER']
        pool = sorted((r for r in qa if form[r['id']] != 'NEWCOMER' and r['id'] not in read), key=lambda r: r['id'])
        texts += new + random.Random(f'20261210|audit|{arm}').sample(pool, 100)
    texts.sort(key=lambda r: R.digest('amendment15-audit|' + r['id']))
    draw = lambda name, rows, n: random.Random(f'20261210|audit|{name}').sample(sorted(rows, key=lambda r: r['id']), n)
    worked = [r for r in files['a'] if r['id'].startswith('w-')]
    other = (R.audit_records(worked, [r['id'] for r in draw('worked', worked, 100)])
             + draw('dose', [r for r in files['a'] if r['id'].startswith('dose-')], 40)
             + draw('d', [r for r in files['d'] if r['id'].startswith('d-')], 60) + draw('e1', [r for r in files['e1'] if r['id'].startswith('e1-')], 60))
    return {'audit-1': texts[0::2], 'audit-2': texts[1::2], 'audit-3': other}


def audit(a):
    cases = [c for arm in O.TEXT_ARMS for c in all_cases(a.work, arm)]
    for name, rows in audit_sample(a.work, a.corpora).items():
        view, key = R.reader_view('audit15', rows, lambda r: dict(text=shown(r), flag=False))
        put(a.output / name / 'BRIEF.md', lf(DOCS / 'AQUINAS_READER_BRIEF_AUDIT.md'))
        put(a.output / name / 'records.jsonl', dump(view))
        put(a.output / name / 'cases.jsonl', dump({k: c[k] for k in ('id', 'section', 'span', 'general')} for c in cases))
        put(a.output / 'keys' / f'{name}.json', json.dumps(key, indent=1))
        print(name, Counter(r['id'].split('-')[0] for r in rows))
    for name, rows in (('sentences', load(SENTENCES)), ('sentences-2', load(REPLACED) if REPLACED.exists() else [])):
        if rows:
            view, key = R.reader_view(name, [dict(id=f's-{r["number"]}', **r) for r in rows], lambda r: dict(kind=r['kind'], sentence=r['sentence']))
            put(a.output / name / 'BRIEF.md', lf(DOCS / 'AQUINAS_READER_BRIEF_SENTENCES.md').replace(b'120 single', b'%d single' % len(rows)))
            put(a.output / name / 'packet.txt', make_files('principle')['packet.txt'])
            put(a.output / name / 'sentences.jsonl', dump(view))
            put(a.output / 'keys' / f'{name}.json', json.dumps(key, indent=1))
    return 0


def audited(a):
    out = {}
    for name in ('audit-1', 'audit-2', 'audit-3'):
        key, rows = json.loads((a.output / 'keys' / f'{name}.json').read_bytes()), load(a.output / name / 'levels.jsonl')
        need(sorted(r['id'] for r in rows) == sorted(key), f'{name}: wrong records')
        for r in rows:
            need(r['level'] in ('E0', 'E1', 'E2', 'E3', 'E4') and isinstance(r['claims'], list), f'{name}: malformed row {r["id"]}')
            kind = key[r['id']].split('-')[0]
            out.setdefault(kind, dict(read=0, levels=Counter(), found=[]))['read'] += 1
            out[kind]['levels'][r['level']] += 1
            if r['level'] in ('E3', 'E4') and (set(r['claims']) & HELD_OUT_CLAIMS or kind in O.TEXT_ARMS):
                out[kind]['found'].append(dict(id=key[r['id']], level=r['level'], claims=r['claims'], why=r['why']))
    print(json.dumps(out, indent=1))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('build', 'audit', 'audited'))
    p.add_argument('work', type=Path)
    for name in ('worked01', 'tokenizer', 'output', 'table', 'corpora'):
        p.add_argument('--' + name, type=Path)
    a = p.parse_args()
    return dict(build=build, audit=audit, audited=audited)[a.mode](a)


if __name__ == '__main__':
    raise SystemExit(main())
