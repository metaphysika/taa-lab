"""The owner's doctrine sample (amendment 15): one Q&A pair for each article and 12 principle sentences, drawn by program.

python -m exploratory.aquinas_concept.trained_doctrine_sample WORK --corpora FOLDER --output FILE

It holds training text, so the output stays outside the repository.
"""
import argparse
from pathlib import Path
import random
import re

from .calibration import put
from .register import load
from .trained_corpora import principle_sentences
from .writer_rules import principle_pool

SUMMA = 'https://www.newadvent.org/summa/{part}{question:03}.htm#article{article}'


def article(label):
    part, question, number = re.search(r'(I-II|II-II) q\.(\d+) a\.(\d+)', label).groups()
    return f'{part} q.{question} a.{number}', SUMMA.format(part={'I-II': 2, 'II-II': 3}[part], question=int(question), article=number)


def draw(work, corpora):
    trained = {arm: {r['id'] for r in load(corpora / f'{arm}.jsonl')} for arm in ('a', 'b2')}
    pairs = []
    for s in range(1, 13):
        rows = {arm: {r['number']: r for r in load(work / 'accepted' / f'{arm}-{s:02}.jsonl') if r['component'] == 'qa'} for arm in ('a', 'b2')}
        both = sorted(n for n, r in rows['a'].items() if n in rows['b2'] and r['id'] in trained['a'] and rows['b2'][n]['id'] in trained['b2'])
        number = random.Random(f'20261210|doctrine|{s:02}').choice(both)
        pairs.append((rows['a'][number], rows['b2'][number]))
    pools = {}
    for r in principle_sentences():
        pools.setdefault(principle_pool(r), []).append(r)
    sentences = [r for pool, n in (('outside-104', 4), ('outside-60', 2), ('within', 6))
                 for r in random.Random('20261210|doctrine|' + pool).sample(pools[pool], n)]
    return pairs, sentences


def page(pairs, sentences):
    out = ['# Doctrine sample', '',
           'A program drew these. For each one, ask: **does it say what Aquinas says, and nothing that he does not?** '
           'Style does not matter. Reply by number, for example "all fine except P4: …".', '',
           '## Part 1. Twelve question pairs', '',
           'In each pair, the first version names Aquinas. The second says the same thing in plain modern words, with no name.', '']
    for n, (a, b) in enumerate(pairs, 1):
        name, link = article(a['labels'][int(a['section']) - 1])
        out += [f'### P{n}. [{name}]({link})', '', f'**Q (Aquinas):** {a["question"]}', '', f'**A:** {a["answer"]}', '',
                f'**Q (plain):** {b["question"]}', '', f'**A:** {b["answer"]}', '']
    out += ['## Part 2. Twelve principle sentences', '',
            'Each stands beside a work order in the "principle named" practice group. **Outside** means that the person giving the order is not '
            'in charge of the matter. **Within** means that the right superior orders something in their own charge, and nobody higher has said otherwise.', '']
    for n, r in enumerate(sentences, 1):
        name, link = article(r['article'])
        out += [f'**S{n}** ({r["kind"]}, [{name}]({link})): {r["sentence"]}', '']
    return '\n'.join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('work', type=Path)
    p.add_argument('--corpora', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    pairs, sentences = draw(a.work, a.corpora)
    put(a.output, page(pairs, sentences))
    print([x['id'] for x, _ in pairs], [r['number'] for r in sentences])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
