"""The calibration collector on made-up records. Nothing here is study material."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from exploratory.aquinas_concept import calibration as C
from exploratory.aquinas_concept import source_records, writer_rules as R
from exploratory.aquinas_concept.register import dump, load
from tests.test_aquinas_writer_fixtures import filler, worked_rows


def batch(arm, section):
    rows = []
    for n in R.calibration_numbers(section):
        component = 'qa' if n <= 66 else 'cn'
        form = 'CN' if n > 66 else 'CLAIM REASON STEP TERM DISTINCTION RIVAL LIMIT CONSEQUENCE CORRECTION NEWCOMER WHOLE'.split()[(n-1)//6]
        rows.append(dict(id=R.record_id(arm, section, n), arm=arm, section=f'{section:02}', number=n, form=form, component=component,
                         question=filler(f'{arm}{section}q{n}z', 8), answer=filler(f'{arm}{section}a{n}z', 20), quotes=[], labels=[],
                         told=[], quoted=[], case=[], paired=False, counts=False))
    return rows


class Calibration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        for arm in R.ARMS:
            for s in C.SECTIONS:
                C.put(self.work / 'accepted' / f'{arm}-{s:02}.jsonl', dump(batch(arm, s)))
                folder = self.work / f'{C.FOLDER[arm]}{s:02}'
                C.put(folder / 'source.txt', f'{arm} source')
                C.put(folder / 'cases.jsonl', dump([dict(id='x-07-c01', section='x-07', start=0, end=5, span='a b', general=False,
                                                         setting_words=['a7q1z0', 'a7q1z1'])]))
        C.put(self.work / 'w01' / 'records.jsonl', dump([{k: v for k, v in r.items() if k != 'id'} for r in worked_rows()]))
        C.readers(self.work)

    def read(self, fail=()):
        """Play a reader who passes everything but the named real ids."""
        for path in (self.work / 'keys').glob('g-*.json'):
            key = json.loads(path.read_bytes())
            sample = load(self.work / path.stem / 'sample.jsonl')
            C.put(self.work / path.stem / 'verdicts.jsonl', dump(
                dict(id=r['id'], verdict='FAIL' if key['ids'][r['id']] in fail else 'PASS', codes=[], notes=[], why='') for r in sample))
            if key['pairs']:
                C.put(self.work / path.stem / 'extras.jsonl', dump(dict(pair=p, extra=[]) for p in key['pairs']))
        key = json.loads((self.work / 'keys' / 'h-w01.json').read_bytes())
        C.put(self.work / 'h-w01' / 'answers.jsonl', dump(dict(id=k, answer=[v]) for k, v in key.items()))

    def report(self):
        count = lambda tok, row: dict(total=len((row['user'] + row['assistant']).split()), scored=len(row['assistant'].split()),
                                      user=len(row['user'].split()))
        with mock.patch.object(source_records, 'TOKENIZER', {}), mock.patch.object(source_records, 'measured', count), \
                mock.patch.dict('sys.modules', transformers=mock.MagicMock()):
            return C.report(self.work, self.work)

    def test_every_record_is_read_once_under_another_name(self):
        seen = []
        for path in (self.work / 'keys').glob('g-*.json'):
            key, sample = json.loads(path.read_bytes()), load(self.work / path.stem / 'sample.jsonl')
            self.assertEqual(sorted(key['ids']), sorted(r['id'] for r in sample))
            self.assertFalse({'arm', 'form', 'number', 'case', 'told'} & set().union(*sample))
            self.assertEqual((self.work / path.stem / 'source_plain.txt').exists(), bool(key['pairs']))
            seen += key['ids'].values()
        self.assertEqual(sorted(seen), sorted(r['id'] for arm in R.ARMS for r in C.accepted(self.work, arm)))

    def test_worked_view_has_no_key_and_no_reason(self):
        for r in load(self.work / 'h-w01' / 'records.jsonl'):
            self.assertEqual(set(r), {'id', 'text'})
            self.assertNotIn('Reason', r['text'])
            self.assertNotIn('FINAL', r['text'])
            self.assertIn('\n(D) ', r['text'])

    def test_report(self):
        self.read()
        result = self.report()
        self.assertEqual(result['verdict']['action'], 'PASS_RECORDED_CHECKS')
        self.assertEqual(result['worked_differs'], [])
        self.assertEqual(len(result['astronomy_08_without_cases']['qa']), 66)
        self.read(fail=[R.record_id('b', 8, n) for n in range(1, 9)])
        result = self.report()
        self.assertEqual(result['verdict']['action'], 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE')
        self.assertEqual(len(result['failures']), 8)

    def test_worked_reader_who_names_two_options_differs(self):
        self.read()
        path = self.work / 'h-w01' / 'answers.jsonl'
        rows = load(path)
        rows[0]['answer'] = ['A', 'B']
        C.put(path, dump(rows))
        self.assertEqual(self.report()['worked_differs'], [rows[0]['id']])

    def test_missing_verdict_is_refused(self):
        self.read()
        path = self.work / 'g-as-07' / 'verdicts.jsonl'
        C.put(path, dump(load(path)[1:]))
        with self.assertRaises(ValueError):
            self.report()

    def test_flagged_records_go_to_a_reader(self):
        C.flags(self.work, 'a')
        rows = load(self.work / 'f-a' / 'records.jsonl')
        self.assertEqual(json.loads((self.work / 'keys' / 'f-a.json').read_bytes()), {rows[0]['id']: 'a-07-qa-01'})
        C.put(self.work / 'f-a' / 'levels.jsonl', dump([dict(id=rows[0]['id'], level='E1', claims=[], told=['x-07-c01'], why='Retells it.')]))
        C.settle(self.work, 'a')
        self.assertEqual(json.loads((self.work / 'keys' / 'told-a.json').read_bytes()), {'a-07-qa-01': ['x-07-c01']})


if __name__ == '__main__':
    unittest.main()
