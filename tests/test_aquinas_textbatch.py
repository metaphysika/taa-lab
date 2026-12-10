"""Amendment 11's one sampled reading, on made-up records. Nothing here is study material."""
import json
from pathlib import Path
import tempfile
import unittest

from exploratory.aquinas_concept import calibration as C
from exploratory.aquinas_concept import textbatch as T
from exploratory.aquinas_concept import writer_rules as R
from exploratory.aquinas_concept.register import dump, load
from tests.test_aquinas_calibration import batch
from tests.test_aquinas_writer_fixtures import worked_rows


class TextBatch(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        for arm in R.ARMS:
            for s in T.SECTIONS:
                C.put(self.work / 'accepted' / f'{arm}-{s:02}.jsonl', dump(batch(arm, s)))
                C.put(self.work / f'{C.FOLDER[arm]}{s:02}' / 'source.txt', f'{arm} source')
        for s in T.SECTIONS:
            C.put(self.work / 'keys' / f'pair-{s:02}.json', json.dumps(C.pair_hashes(self.work, s)))
        T.readers(self.work)

    def verdicts(self, name, fail=(), codes=None):
        key = json.loads((self.work / 'keys' / f'{name}.json').read_bytes())
        C.put(self.work / name / 'verdicts.jsonl', dump(
            dict(id=r['id'], verdict='FAIL' if key['ids'][r['id']] in fail else 'PASS',
                 codes=[(codes or {}).get(key['ids'][r['id']], 'DROPS')] if key['ids'][r['id']] in fail else [], notes=[],
                 why='Drops it.' if key['ids'][r['id']] in fail else '') for r in load(self.work / name / 'sample.jsonl')))
        if key['pairs']:
            C.put(self.work / name / 'extras.jsonl', dump(dict(pair=p, extra=[]) for p in key['pairs']))

    def test_nine_readers_read_22_of_every_batch(self):
        self.assertEqual({n: len(T.folder_rows(self.work, *v)) for n, v in T.names().items()},
                         {**{f't-pl-{i}': 88 for i in range(1, 7)}, **{f't-as-{i}': 88 for i in range(1, 4)}})
        seen = [i for n in T.names() for i in json.loads((self.work / 'keys' / f'{n}.json').read_bytes())['ids'].values()]
        self.assertEqual(len(seen), 22 * 12 * 3)
        self.assertEqual(len(set(seen)), len(seen))

    def test_report_repairs_pairs_and_stops_only_for_serious_faults(self):
        a = [R.record_id('a', 1, n) for n in T.sample('a', 1)[:3]]
        b = [R.record_id('b', 2, n) for n in T.sample('b', 2)[:6]]
        for name in T.names():
            self.verdicts(name, a + [i.replace('a-', 'b2-', 1) for i in a[:1]] + b, {i: 'REVERSES' for i in b})
        result = T.report(self.work)
        self.assertEqual({k: result['arms'][k] for k in ('a', 'b2')},
                         dict(a=dict(read=264, failed=3, own=3, inherited=0, serious=0, stop=False),
                              b2=dict(read=264, failed=1, own=0, inherited=1, serious=0, stop=False)))
        self.assertEqual((result['arms']['b']['serious'], result['arms']['b']['stop'], result['stop']), (6, True, True))
        self.assertEqual(result['repair'], sorted(a + [i.replace('a-', 'b2-', 1) for i in a] + b))
        # The writers repair; the batches are taken in again, and only the repaired records are read again.
        for arm, s in (('a', 1), ('b2', 1), ('b', 2)):
            path = self.work / 'accepted' / f'{arm}-{s:02}.jsonl'
            C.put(path, dump(dict(r, answer=r['answer'] + ' mended') for r in load(path)))
        C.put(self.work / 'keys' / 'pair-01.json', json.dumps(C.pair_hashes(self.work, 1)))
        with self.assertRaisesRegex(ValueError, 'changed after'):
            T.report(self.work)
        T.recheck(self.work)
        self.assertEqual(len(json.loads((self.work / 'keys' / 'k-pl.json').read_bytes())['ids']), 6)
        self.assertEqual(len(json.loads((self.work / 'keys' / 'k-as.json').read_bytes())['ids']), 6)
        self.verdicts('k-pl', a[:1])
        self.verdicts('k-as', [])
        after = T.recheck_report(self.work)
        self.assertEqual((after['arms']['a']['failed'], after['arms']['b']['failed']), (1, 0))

    def test_worked_sample_reads_eight_of_each_setting(self):
        for n in T.WORKED:
            C.put(self.work / f'w{n:02}' / 'records.jsonl', dump([{k: v for k, v in r.items() if k != 'id'} for r in worked_rows((n,))]))
        T.worked(self.work)
        key = json.loads((self.work / 'keys' / 'h-worked.json').read_bytes())
        self.assertEqual(len(key['ids']), 120)
        rows = [dict(id=k, answer=[v['letter']]) for k, v in key['ids'].items()]
        for r in rows[:5]:
            r['answer'] = ['A' if r['answer'] != ['A'] else 'B']
        C.put(self.work / 'h-worked' / 'answers.jsonl', dump(rows))
        self.assertEqual((len(T.worked_report(self.work)['differ']), T.worked_report(self.work)['passes']), (5, False))


if __name__ == '__main__':
    unittest.main()
