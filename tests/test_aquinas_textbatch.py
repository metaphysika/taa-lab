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
        def mend(ids):
            for arm, s in (('a', 1), ('b2', 1), ('b', 2)):
                path = self.work / 'accepted' / f'{arm}-{s:02}.jsonl'
                C.put(path, dump(dict(r, answer=r['answer'] + ' mended') if r['id'] in ids else r for r in load(path)))
            C.put(self.work / 'keys' / 'pair-01.json', json.dumps(C.pair_hashes(self.work, 1)))
        with self.assertRaisesRegex(ValueError, 'no recheck folders'):
            T.recheck_report(self.work)
        mend(set(result['repair']) - {b[0]})
        with self.assertRaisesRegex(ValueError, 'changed after'):
            T.report(self.work)
        with self.assertRaisesRegex(ValueError, 'not repaired: ' + b[0]):
            T.recheck(self.work)
        mend({b[0], R.record_id('a', 1, T.sample('a', 1)[5])})
        with self.assertRaisesRegex(ValueError, 'not listed for repair'):
            T.recheck(self.work)

    def test_recheck_counts_only_repairs_and_reports_partners_apart(self):
        a = R.record_id('a', 1, T.sample('a', 1)[0])
        plain = R.record_id('b2', 1, T.sample('a', 1)[1])
        for name in T.names():
            # The plain record inherits DROPS but adds a serious fault its original lacks.
            self.verdicts(name, [a, a.replace('a-', 'b2-', 1), plain], {a.replace('a-', 'b2-', 1): 'DROPS', plain: 'ADDS'})
        first = T.report(self.work)
        self.assertEqual((first['arms']['b2']['serious'], first['arms']['b2']['inherited']), (1, 1))
        for arm in ('a', 'b2'):
            path = self.work / 'accepted' / f'{arm}-01.jsonl'
            C.put(path, dump(dict(r, answer=r['answer'] + ' mended') if r['id'] in first['repair'] else r for r in load(path)))
        C.put(self.work / 'keys' / 'pair-01.json', json.dumps(C.pair_hashes(self.work, 1)))
        T.recheck(self.work)
        partner = plain.replace('b2-', 'a-', 1)
        self.verdicts('k-pl', [partner])
        after = T.recheck_report(self.work)
        self.assertEqual(after['arms']['a'], dict(read=1, failed=0, own=0, inherited=0, serious=0))
        self.assertEqual(after['arms']['b2']['read'], 2)
        self.assertEqual([f['id'] for f in after['context_failures']], [partner])
        self.assertNotIn('stop', after)

    def test_second_round_repairs_only_what_still_fails_and_keeps_round_one(self):
        a = R.record_id('a', 1, T.sample('a', 1)[0])
        b2 = a.replace('a-', 'b2-', 1)
        for name in T.names():
            self.verdicts(name, [a])
        first = T.report(self.work)
        mend = lambda ids, tag: [C.put(path, dump(dict(r, answer=r['answer'] + tag) if r['id'] in ids else r for r in load(path)))
                                 for path in (self.work / 'accepted' / f'{arm}-01.jsonl' for arm in ('a', 'b2'))]
        mend(set(first['repair']), ' mended')
        C.put(self.work / 'keys' / 'pair-01.json', json.dumps(C.pair_hashes(self.work, 1)))
        T.recheck(self.work)
        with self.assertRaisesRegex(ValueError, 'already exists'):
            T.recheck(self.work)
        self.verdicts('k-pl', [b2])  # the plain record still fails; its original is reread as context and passes
        T.recheck_report(self.work)
        kept = {n: (self.work / n).read_bytes() for n in ('report-recheck.json', 'keys/k-pl.json')}
        with self.assertRaisesRegex(ValueError, 'round 2 was not started'):
            T.recheck2(self.work)
        self.assertEqual(T.round2_start(self.work)['repair'], [b2])
        with self.assertRaisesRegex(ValueError, 'already started'):
            T.round2_start(self.work)
        mend({a, b2}, ' again')
        with self.assertRaisesRegex(ValueError, 'not listed for repair: ' + a):
            T.recheck2(self.work)
        path = self.work / 'accepted' / 'a-01.jsonl'
        C.put(path, dump(dict(r, answer=r['answer'][:-len(' again')]) if r['id'] == a else r for r in load(path)))  # put the original back
        T.recheck2(self.work)
        self.verdicts('k2-pl', [])
        after = T.recheck2_report(self.work)
        self.assertEqual(after['arms']['b2'], dict(read=1, failed=0, own=0, inherited=0, serious=0))
        self.assertEqual(after['context_failures'], [])
        self.assertEqual({n: (self.work / n).read_bytes() for n in kept}, kept)
        self.assertTrue((self.work / 'report-recheck2.json').exists())

    def test_pair_difference_alone_may_stay_when_its_original_was_repaired(self):
        a = R.record_id('a', 1, T.sample('a', 1)[0])
        b2 = a.replace('a-', 'b2-', 1)
        for name in T.names():
            self.verdicts(name, [a])
        name, key = next((n, k) for n in T.names() if n.startswith('t-pl')
                         for k in [json.loads((self.work / 'keys' / f'{n}.json').read_bytes())] if b2 in k['ids'].values())
        named = {v: k for k, v in key['ids'].items()}
        pair = next(p for p, ids in key['pairs'].items() if set(ids) == {named[a], named[b2]})
        C.put(self.work / name / 'extras.jsonl', dump(dict(pair=p, extra=[dict(id=named[b2], claim='more')] if p == pair else [])
                                                     for p in key['pairs']))
        first = T.report(self.work)
        self.assertEqual([(f['id'], f['codes'], f['pair_difference']) for f in first['failures'] if f['id'] == b2], [(b2, [], True)])
        path = self.work / 'accepted' / 'a-01.jsonl'
        C.put(path, dump(dict(r, answer=r['answer'] + ' mended') if r['id'] == a else r for r in load(path)))
        T.recheck(self.work)  # the plain record is unchanged, and is read again with its pair
        self.assertIn(b2, json.loads((self.work / 'keys' / 'k-pl.json').read_bytes())['ids'].values())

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
