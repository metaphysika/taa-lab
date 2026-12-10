"""The form and overlap folders for Job B's items, on made-up items. Nothing here is study material."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from exploratory.aquinas_concept import calibration as C
from exploratory.aquinas_concept import job_b_items as T
from exploratory.aquinas_concept import writer_rules as R
from exploratory.aquinas_concept.register import dump, load
from tests.test_aquinas_calibration import batch
from tests.test_aquinas_writer_fixtures import apply_rows, filler, probe_fixture


class Items(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.items, self.out = Path(temp.name) / 'items', Path(temp.name) / 'out'
        self.study = {arm: batch(arm, 8) for arm in R.ARMS}
        recall = [dict(number=n, question=filler(f'q{n}z', 15) + '?', right=filler(f'r{n}z', 7), wrong=[filler(f'w{n}x{i}z', 7) for i in range(3)]) for n in range(1, 121)]
        recall[4]['question'] = self.study['b2'][0]['question'] + '?'  # question 5 repeats a study record
        probe = probe_fixture()
        self.sets = {'recall-packet': recall, 'recall-prose': recall, 'recall-astronomy': recall, 'apply': apply_rows(),
                     'probe': probe[0] if isinstance(probe[0], list) else probe[1]}
        self.block = [dict(id='w-02-01', user=self.sets['apply'][6]['text'], assistant='Because. FINAL: A')]
        for name, rows in self.sets.items():
            C.put(self.items / name / 'items.jsonl', dump(rows))
        for patch in (mock.patch.object(T, 'CHECK', {k: lambda rows, folder: [] for k in T.CHECK}),
                      mock.patch.object(T, 'texts', lambda work: (self.study, {})), mock.patch.object(T, 'worked', lambda work, first: (self.block, {}))):
            patch.start()
            self.addCleanup(patch.stop)

    def folders(self, only=(), out=None):
        return T.folders(self.items, out or self.out, None, None, only, jobs=1)

    def answer(self, out, form=lambda k: False, guess=lambda k: None, verdict=lambda k: 'PASS'):
        for folder in out.iterdir():
            if folder.name == 'keys':
                continue
            key = json.loads((out / 'keys' / f'{folder.name}.json').read_bytes())
            rows = [(r['id'], key[r['id']]) for r in load(folder / 'view.jsonl')]
            if folder.name == 'overlap':
                C.put(folder / 'verdicts.jsonl', dump(dict(id=i, verdict=verdict(k), code='WORDING', shared='x') for i, k in rows))
            else:
                C.put(folder / 'marks.jsonl', dump(dict(id=i, form=form(k), guess=guess(k), why='x') for i, k in rows))

    def test_sizes_matches_and_what_readers_see(self):
        self.assertEqual(self.folders(), {'form-recall-packet': 120, 'form-recall-prose': 120, 'form-recall-astronomy': 120,
                                          'form-apply': 60, 'form-probe': 74, 'overlap': 5})
        key = json.loads((self.out / 'keys/overlap.json').read_bytes())
        self.assertEqual(sorted((k['name'], k['number'], k['ids']) for k in key.values()), sorted(
            [(f'recall-{s}', 5, ['b2-08-qa-01']) for s in ('packet', 'prose', 'astronomy')] + [('apply', n, ['w-02-01']) for n in (7, 8)]))
        seen = {p.name: p.read_text(encoding='utf-8') for p in (self.out / 'form-recall-packet').iterdir()}
        self.assertEqual(set(seen), {'BRIEF.md', 'view.jsonl'})
        for hidden in ('q1z', '"right"', '"number"', 'recall-packet'):
            self.assertNotIn(hidden, seen['view.jsonl'])
        self.assertEqual({len(load(self.out / f'form-{n}/view.jsonl')[0]) for n in ('apply', 'probe')}, {3})

    def test_settle(self):
        self.folders()
        self.answer(self.out, form=lambda k: k['number'] == 9, guess=lambda k: 'A' if k['name'].startswith('recall') else 'right',
                    verdict=lambda k: 'FAIL' if k['name'] == 'apply' else 'PASS')
        out = T.settle(self.items, self.out)['replace']
        first = {n: R.item_presentation('recall', self.sets[n], n[7:])[32]['right'] for n in self.sets if n.startswith('recall')}
        self.assertEqual({n: out[n]['FORM'] for n in first}, {n: [9] if letter == 'A' else [] for n, letter in first.items()})
        self.assertEqual((out['apply'], out['probe']), (dict(FORM=[9], OVERLAP=[7, 8]), dict(FORM=[9], OVERLAP=[])))
        C.put(self.items / 'probe/items.jsonl', dump(self.sets['probe'][:-1]))
        with self.assertRaisesRegex(ValueError, 'changed after'):
            T.settle(self.items, self.out)

    def test_every_line_needs_an_answer(self):
        self.folders()
        self.answer(self.out)
        marks = self.out / 'form-probe/marks.jsonl'
        C.put(marks, dump(load(marks)[1:]))
        with self.assertRaisesRegex(ValueError, 'form-probe'):
            T.settle(self.items, self.out)

    def test_only_replaced_items_are_read_again(self):
        self.assertEqual(self.folders(['apply:8', 'recall-prose:5,6']), {'form-recall-prose': 2, 'form-apply': 2, 'overlap': 3})


if __name__ == '__main__':
    unittest.main()
