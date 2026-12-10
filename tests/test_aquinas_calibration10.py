"""Amendment 10's staged reading on made-up records. Nothing here is study material."""
import json
from pathlib import Path
import tempfile
import unittest

from exploratory.aquinas_concept import calibration as C
from exploratory.aquinas_concept import calibration10 as T
from exploratory.aquinas_concept import writer_rules as R
from exploratory.aquinas_concept.register import dump, load
from tests.test_aquinas_calibration import amendment_10, batch


def measure(row):
    return dict(total=len((row['user'] + row['assistant']).split()), scored=len(row['assistant'].split()), user=len(row['user'].split()))


class Staged(unittest.TestCase):
    def setUp(self):
        amendment_10(self)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def make(self, stage):
        arms = {'pilot': ('a', 'b'), 'first': ('a', 'b'), 'plain': ('a', 'b2')}[stage]
        for arm in arms:
            for s in T.STAGES[stage]['sections']:
                C.put(self.work / 'accepted' / f'{arm}-{s:02}.jsonl', dump(batch(arm, s)))
                C.put(self.work / f'{C.FOLDER[arm]}{s:02}' / 'source.txt', f'{arm} source')
        if stage == 'plain':
            for s in T.STAGES[stage]['sections']:
                C.put(self.work / 'keys' / f'pair-{s:02}.json', json.dumps(C.pair_hashes(self.work, s)))
        T.readers(self.work, stage)

    def verdicts(self, name, fail, codes=None):
        key = json.loads((self.work / 'keys' / f'{name}.json').read_bytes())
        C.put(self.work / name / 'verdicts.jsonl', dump(
            dict(id=r['id'], verdict='FAIL' if key['ids'][r['id']] in fail else 'PASS',
                 codes=[(codes or {}).get(key['ids'][r['id']], 'ADDS')] if key['ids'][r['id']] in fail else [], notes=[],
                 why='Adds it.' if key['ids'][r['id']] in fail else '') for r in load(self.work / name / 'sample.jsonl')))
        if key['pairs']:
            C.put(self.work / name / 'extras.jsonl', dump(dict(pair=p, extra=[]) for p in key['pairs']))

    def idle(self, padded=()):
        for name in T.IDLE_FOLDERS:
            key, left, rows = json.loads((self.work / 'keys' / f'{name}.json').read_bytes()), 8, []
            for r in load(self.work / name / 'records.jsonl'):
                known = key[r['id']]
                mark = known['id'] in padded or known['kind'] == 'filled' and left > 0
                left -= known['kind'] == 'filled'
                rows.append(dict(id=r['id'], idle=[dict(sentence=n, code='AGAIN') for n, _ in r['answer']] if mark else []))
            C.put(self.work / name / 'idle.jsonl', dump(rows))

    def test_pilot_counts_only_failures_a_second_reader_confirms(self):
        self.make('pilot')
        self.assertEqual(sorted(p.name for p in self.work.iterdir() if p.name[:2] in ('g-', 'i-')), ['g-aq-05', 'g-as-05', 'i-1', 'i-2'])
        self.assertEqual(len(load(self.work / 'g-aq-05' / 'sample.jsonl')), 66)
        self.assertFalse((self.work / 'g-aq-05' / 'source_plain.txt').exists())
        bad = [R.record_id('a', 5, n) for n in range(1, 4)]
        self.verdicts('g-aq-05', bad)
        self.verdicts('g-as-05', [])
        self.idle(padded=[R.record_id('b', 5, n) for n in range(1, 7)])
        with self.assertRaisesRegex(ValueError, 'run confirm first'):
            T.report(self.work, 'pilot', measure)
        T.confirm(self.work, 'pilot')
        self.assertFalse((self.work / 'c-pilot-as').exists())
        key = json.loads((self.work / 'keys' / 'c-pilot-aq.json').read_bytes())
        self.assertEqual((len(key['ids']), key['chosen']['failed']), (6, bad))
        self.assertTrue(set(key['ids']).isdisjoint(json.loads((self.work / 'keys' / 'g-aq-05.json').read_bytes())['ids']))
        self.verdicts('c-pilot-aq', bad[:2] + key['chosen']['controls'][:1])
        result = T.report(self.work, 'pilot', measure)
        self.assertEqual((result['action'], result['arms']['a']['fidelity_failures'], result['arms']['a']['unconfirmed']), ('GO_TO_ROUND_3', 2, 1))
        self.assertEqual((result['arms']['b']['padding'], result['second_reader_failed_controls']), (6, {'a': dict(failed=1, total=3)}))
        self.verdicts('c-pilot-aq', bad)
        self.assertEqual(T.report(self.work, 'pilot', measure)['action'], 'STOP_AND_ASK_CHRIS')
        self.idle(padded=[R.record_id('b', 5, n) for n in range(1, 8)])
        self.verdicts('c-pilot-aq', bad[:2])
        self.assertEqual([(f['check'], f['arm']) for f in T.report(self.work, 'pilot', measure)['failed']], [('padding', 'b')])
        # A first reading read again, even with the same verdicts, never meets the old second reading.
        path = self.work / 'g-aq-05' / 'verdicts.jsonl'
        C.put(path, path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'another first reading'):
            T.report(self.work, 'pilot', measure)

    def test_first_stage_reads_a_alone_and_only_b_for_padding(self):
        self.make('first')
        self.assertEqual(sorted(p.name for p in self.work.iterdir() if p.name[:2] in ('g-', 'i-')),
                         ['g-aq-08', 'g-aq-09', 'g-as-08', 'g-as-09', 'i-1', 'i-2'])
        seen = []
        for name in T.IDLE_FOLDERS:
            seen += [v['id'] for v in json.loads((self.work / 'keys' / f'{name}.json').read_bytes()).values() if not v['kind']]
        self.assertEqual(sorted(seen), sorted(r['id'] for s in (8, 9) for r in load(self.work / 'accepted' / f'b-{s:02}.jsonl')))
        for name in ('g-aq-08', 'g-aq-09', 'g-as-08', 'g-as-09'):
            self.verdicts(name, [])
        self.idle()
        result = T.report(self.work, 'first', measure)
        self.assertEqual((result['action'], result['limits'], result['arms']['a']['padding']), ('PASS', dict(fidelity=6, padding=13), None))
        path = self.work / 'accepted' / 'b-09.jsonl'
        C.put(path, path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'changed after'):
            T.report(self.work, 'first', measure)
        T.readers(self.work, 'first')  # the same words: the readings stand
        C.put(path, dump(dict(r, answer=r['answer'] + ' more') for r in load(path)))
        with self.assertRaisesRegex(ValueError, 'move it first'):
            T.readers(self.work, 'first')

    def test_plain_partner_counts_its_own_faults_alone(self):
        self.make('plain')
        self.assertEqual(sorted(p.name for p in self.work.iterdir() if p.name.startswith('g-')), ['g-pl-08', 'g-pl-09x', 'g-pl-09y'])
        a = [R.record_id('a', 8, n) for n in range(1, 10)]
        b2 = [i.replace('a-', 'b2-', 1) for i in a]
        codes = {i: 'DROPS' for i in b2[6:]}
        self.verdicts('g-pl-08', a + b2, codes)  # six copied from (a) with its code, three of its own
        for name in ('g-pl-09x', 'g-pl-09y'):
            self.verdicts(name, [])
        T.confirm(self.work, 'plain')
        key = json.loads((self.work / 'keys' / 'c-plain-pl.json').read_bytes())
        self.assertEqual(key['chosen']['failed'], b2[6:])
        self.assertEqual(len(key['ids']), 12)  # three own failures, three controls, and their originals
        self.verdicts('c-plain-pl', b2[6:8] + [i.replace('b2-', 'a-', 1) for i in b2[7:8]], {i: 'DROPS' for i in a + b2})
        carried = dict(sha256='x', report=dict(worked_differs=[], arms=dict(a=dict(padding=8))))
        with self.assertRaisesRegex(ValueError, 'round 2 report'):
            T.report(self.work, 'plain', measure)
        result = T.report(self.work, 'plain', measure, carried)
        self.assertEqual({k: result['arms']['b2'][k] for k in ('gross_failures', 'inherited', 'unconfirmed', 'fidelity_failures')},
                         dict(gross_failures=9, inherited=6, unconfirmed=2, fidelity_failures=1))  # the second reader found one inherited
        self.assertEqual((result['action'], list(result['arms']), result['carried']['padding_a']), ('PASS', ['b2'], 8))
        self.assertEqual(sum(f['inherited'] for f in result['failures']), 6)
        self.assertIn('b2-qa', result['away_from_a'])


if __name__ == '__main__':
    unittest.main()
