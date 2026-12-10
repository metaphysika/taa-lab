"""The calibration collector on made-up records. Nothing here is study material."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from exploratory.aquinas_concept import calibration as C
from exploratory.aquinas_concept import writer_rules as R
from exploratory.aquinas_concept.register import dump, flat, load
from exploratory.aquinas_concept.writer_check import FORMS, sections, task
from exploratory.aquinas_concept.writer_folders import make_files
from tests.test_aquinas_writer_fixtures import filler, worked_rows


def batch(arm, section):
    rows = []
    for n in R.record_numbers(section):
        component = R.component(n, section)
        form = 'CN' if component == 'cn' else FORMS[(n-1)//(R.QA[section]//11)]
        rows.append(dict(id=R.record_id(arm, section, n), arm=arm, section=f'{section:02}', number=n, form=form, component=component,
                         question=filler(f'{arm}{section}q{n}z', 8), answer=filler(f'{arm}{section}a{n}z', 20), quotes=[], labels=[],
                         told=[], quoted=[], case=[], paired=False, counts=False))
    return rows


AMENDMENT_10 = dict(QA=dict(enumerate((55, 33, 77, 77, 55, 77, 77, 33, 77, 88, 88, 55), 1)), CN={s: 11 for s in range(1, 13)})


def amendment_10(case):
    """The calibration programs belong to amendments 8 to 10, so their tests keep amendment 10's counts (amendment 11 has none)."""
    from exploratory.aquinas_concept import writer_folders
    for module in (R, writer_folders):
        for name, value in AMENDMENT_10.items():
            patch = mock.patch.object(module, name, value)
            patch.start()
            case.addCleanup(patch.stop)
    patch = mock.patch.object(R, 'CALIBRATION_RECORDS', 132)
    patch.start()
    case.addCleanup(patch.stop)


class Calibration(unittest.TestCase):
    def setUp(self):
        amendment_10(self)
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
        self.partner()
        C.put(self.work / 'w01' / 'records.jsonl', dump([{k: v for k, v in r.items() if k != 'id'} for r in worked_rows()]))
        self.readers()

    def partner(self):
        for s in C.SECTIONS:
            C.put(self.work / 'keys' / f'pair-{s:02}.json', json.dumps(C.pair_hashes(self.work, s)))

    def readers(self):
        with mock.patch.object(C, 'form_check', return_value=(0, [])):
            C.readers(self.work)

    def change(self, name, **fields):
        """Change the first row of a reader's file."""
        rows = load(self.work / name)
        rows[0].update(fields)
        C.put(self.work / name, dump(rows))

    def refused(self):
        with self.assertRaises(ValueError):
            self.report()
        self.read()

    def idle(self, names, keys, padded=(), filled=8, last=8):
        """Play readers who mark every sentence of the named ids and of so many filled controls (`last`: the last reader)."""
        for name, key in zip(names, keys):
            rows, left = [], last if name == names[-1] else filled
            for r in load(self.work / name / 'records.jsonl'):
                known = key[r['id']]
                mark = known['id'] in padded or known['kind'] == 'filled' and left > 0
                left -= known['kind'] == 'filled'
                rows.append(dict(id=r['id'], idle=[dict(sentence=n, code='AGAIN') for n, _ in r['answer']] if mark else []))
            C.put(self.work / name / 'idle.jsonl', dump(rows))

    def read(self, fail=(), **idle):
        """Play a reader who passes everything but the named real ids."""
        self.idle(C.IDLE_FOLDERS, [json.loads((self.work / 'keys' / f'{n}.json').read_bytes()) for n in C.IDLE_FOLDERS], **idle)
        for path in (self.work / 'keys').glob('g-*.json'):
            key = json.loads(path.read_bytes())
            sample = load(self.work / path.stem / 'sample.jsonl')
            C.put(self.work / path.stem / 'verdicts.jsonl', dump(
                dict(id=r['id'], verdict='FAIL' if key['ids'][r['id']] in fail else 'PASS',
                     codes=['ADDS'] if key['ids'][r['id']] in fail else [], notes=[],
                     why='Adds it.' if key['ids'][r['id']] in fail else '') for r in sample))
            if key['pairs']:
                C.put(self.work / path.stem / 'extras.jsonl', dump(dict(pair=p, extra=[]) for p in key['pairs']))
        key = json.loads((self.work / 'keys' / 'h-w01.json').read_bytes())
        C.put(self.work / 'h-w01' / 'answers.jsonl', dump(dict(id=k, answer=[v['letter']]) for k, v in key.items()))

    def report(self, **options):
        return C.report(self.work, lambda row: dict(total=len((row['user'] + row['assistant']).split()),
                                                    scored=len(row['assistant'].split()), user=len(row['user'].split())), **options)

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
        self.assertEqual((result['failed'], result['worked_differs']), ([], []))
        self.assertTrue(result['passes'])  # amendment 10: no astronomy 08 judgment by hand
        self.assertEqual(result['away_from_a'], {f'{arm}-{s}-{c}': dict(scored=0, user=0) for arm in ('b', 'b2') for s in ('08', '09') for c in ('qa', 'cn')})
        self.read(fail=[R.record_id('b', 8, n) for n in range(1, 9)])
        result = self.report()
        self.assertEqual([f['remedy'] for f in result['failed']], ['AMEND_BRIEF_AND_REPEAT_ARM_ONCE'])
        self.assertEqual(len(result['failures']), 8)
        self.assertEqual([f['remedy'] for f in self.report(repeated=['b'])['failed']], ['STOP_FOR_AMENDMENT'])

    def test_idle_folders_mix_both_arms_and_hide_the_controls(self):
        seen = []
        for name in C.IDLE_FOLDERS:
            key, rows = json.loads((self.work / 'keys' / f'{name}.json').read_bytes()), load(self.work / name / 'records.jsonl')
            self.assertEqual({tuple(sorted(r)) for r in rows}, {('answer', 'id', 'question', 'section')})
            self.assertEqual(sorted(str(v['kind']) for v in key.values() if v['kind']), ['cut']*8 + ['filled']*8)
            self.assertEqual({r['section'][:-3] for r in rows}, {'packet', 'astronomy'})
            for r in rows:
                self.assertEqual([len(s.split()) for _, s in r['answer']], key[r['id']]['words'])
                self.assertEqual([n for n, _ in r['answer']], list(range(1, len(r['answer']) + 1)))
            seen += [v['id'] for v in key.values() if not v['kind']]
        self.assertEqual(sorted(seen), sorted(r['id'] for arm in ('a', 'b') for r in C.accepted(self.work, arm)))

    def test_sentences_keep_every_word(self):
        text = 'In I-II q.96 a.6 he says: "one two." Then this? "Yes" it is. So it ends.'
        self.assertEqual(C.answer_sentences(text), ['In I-II q.96 a.6 he says: "one two."', 'Then this?', '"Yes" it is.', 'So it ends.'])
        for parts in (['He says that Dr. Stukeley saw it.', 'St. Augustine and Dr. W.E. Wilson did not.'], ['He quotes "One is bright."', '"Two is dark."'],
                      ['It was in the reign of James I.', 'Later work followed.'], ['Augustine says (De Lib. Arb. i, 5) that it is so.', 'So it ends.']):
            self.assertEqual(C.answer_sentences(' '.join(parts)), parts)
        for r in load(C.HERE / 'idle_controls_v1.jsonl'):
            words = [len(s.split()) for s in C.answer_sentences(r['answer'])]
            self.assertEqual((sum(words), len(r['added'])), (len(r['answer'].split()), 3 if r['kind'] == 'filled' else 0))
            self.assertEqual(R.padded(R.idle_share(words, r['added'])), r['kind'] == 'filled')

    def test_padding_comes_from_the_idle_reading_alone(self):
        many = [R.record_id('b', 9, n) for n in range(1, 15)]
        self.read(padded=many[:13], filled=7)
        self.assertEqual(self.report()['failed'], [])
        self.read(padded=many)
        self.assertEqual([(f['check'], f['arm']) for f in self.report()['failed']], [('padding', 'b')])
        self.read(padded=many, last=6)  # one reader missed too much, and the three others do not make up for it
        self.assertEqual([(f['check'], f['arm']) for f in self.report()['failed']], [('idle_reading', 'i-4')])

    def test_claim_in_one_partner_fails_the_plain_one(self):
        self.read()
        key = json.loads((self.work / 'keys' / 'g-aq-08.json').read_bytes())
        row = load(self.work / 'g-aq-08' / 'extras.jsonl')[0]
        first = key['pairs'][row['pair']][0]
        self.change('g-aq-08/extras.jsonl', extra=[dict(id=first, claim='More.')])
        failed, = self.report()['failures']
        self.assertTrue(failed['id'].startswith('b2-08-') and failed['pair_difference'])

    def test_near_copies_reach_the_result(self):
        for arm in ('a', 'b2'):
            path = self.work / 'accepted' / f'{arm}-08.jsonl'
            C.put(path, dump(dict(r, answer='one two three four five six seven eight nine ten') for r in load(path)))
        C.put(self.work / 'keys' / 'read.json', json.dumps(C.hashes(self.work)))
        self.read()
        result = self.report()
        self.assertEqual([(f['check'], f['arm']) for f in result['failed']], [('near_copies', 'aquinas')])
        self.assertEqual(len(result['linked_pairs']['aquinas']), 40)
        for run, remedy in ((7, 'MOVE_TO_8_AND_0.60'), (8, 'STOP_FOR_AMENDMENT')):
            result = self.report(run=run)
            self.assertEqual(([f['remedy'] for f in result['failed']], result['linked_pairs']), ([remedy], {}))

    def test_an_old_reading_never_meets_new_records(self):
        self.read()
        self.readers()  # nothing changed, so the readings stand
        self.report()
        path = self.work / 'accepted' / 'b-08.jsonl'
        C.put(path, dump(dict(r, answer=r['answer'] + ' more') for r in load(path)))
        with self.assertRaisesRegex(ValueError, 'move it first'):
            self.readers()
        with self.assertRaises(ValueError):
            self.report()

    def test_plain_records_must_come_from_these_originals(self):
        path = self.work / 'accepted' / 'a-09.jsonl'
        C.put(path, dump(dict(r, answer=r['answer'] + ' more') for r in load(path)))
        with self.assertRaisesRegex(ValueError, 'other \\(a\\) records'):
            self.readers()
        self.partner()
        self.readers()

    def test_early_reading(self):
        self.assertIsNone(C.early(self.work))
        sample = load(self.work / 'e-a08' / 'sample.jsonl')
        self.assertEqual((len(sample), set(sample[0])), (44, {'id', 'section', 'question', 'answer', 'quotes'}))
        key = json.loads((self.work / 'keys' / 'e-a08.json').read_bytes())['idle']
        self.assertEqual(len(key), 44 + 16)
        ids = [R.record_id('a', 8, n) for n in range(1, 6)]
        stop = 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE_OR_STOP'
        for bad, padded, action in ((4, 4, 'GO_ON'), (5, 0, stop), (0, 5, stop)):
            self.idle(['i-a08'], [key], padded=ids[:padded])
            C.put(self.work / 'e-a08' / 'verdicts.jsonl', dump(
                dict(id=r['id'], verdict='FAIL' if i < bad else 'PASS', codes=['DROPS'] if i < bad else [], notes=[],
                     why='Drops it.' if i < bad else '') for i, r in enumerate(sample)))
            self.assertEqual(C.early(self.work), dict(read=44, failed=bad, padded=padded, padded_ids=ids[:padded],
                                                      idle_reading_counts=True, action=action))
        path = self.work / 'accepted' / 'a-08.jsonl'
        C.put(path, path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'other records'):
            C.early(self.work)

    def test_form_check_reads_any_character(self):
        C.put(self.work / 'x' / 'check.py', "print('LEAVE \u2019')\nraise SystemExit(3)\n")
        self.assertEqual(C.form_check(self.work / 'x'), (3, ['LEAVE \u2019']))

    def test_worked_reader_who_names_two_options_differs(self):
        self.read()
        first = load(self.work / 'h-w01' / 'answers.jsonl')[0]['answer'][0]
        self.change('h-w01/answers.jsonl', answer=sorted({first, 'A', 'B'})[:2] if first in 'AB' else [first, 'A'])
        self.assertEqual(len(self.report()['worked_differs']), 1)

    def test_worked_failure_after_a_repeat_stops(self):  # amendment 9
        self.read()
        rows = load(self.work / 'h-w01' / 'answers.jsonl')
        for r in rows[:3]:
            r['answer'] = ['A' if r['answer'] != ['A'] else 'B']
        C.put(self.work / 'h-w01' / 'answers.jsonl', dump(rows))
        self.assertEqual([f['remedy'] for f in self.report()['failed']], ['AMEND_BRIEF'])
        self.assertEqual([f['remedy'] for f in self.report(repeated=['worked'])['failed']], ['STOP_FOR_AMENDMENT'])

    def test_bad_reader_files_are_refused(self):
        self.read()
        for name, fields in [('g-as-08/verdicts.jsonl', dict(codes=['REVERSES'])), ('g-as-08/verdicts.jsonl', dict(verdict='FAIL')),
                             ('g-as-08/verdicts.jsonl', dict(notes=['PADDING'])), ('i-1/idle.jsonl', dict(idle=[dict(sentence=99, code='AGAIN')])),
                             ('i-1/idle.jsonl', dict(idle=[dict(sentence=1, code='again')])), ('i-1/idle.jsonl', dict(idle=[1])), ('g-aq-08/extras.jsonl', dict(extra='')),
                             ('g-aq-08/extras.jsonl', dict(extra=[dict(id='r0', claim='x')])),
                             ('h-w01/answers.jsonl', dict(answer='A')), ('h-w01/answers.jsonl', dict(answer=[])),
                             ('h-w01/answers.jsonl', dict(answer=['A', 'B', 'C'])),
                             ('g-as-08/verdicts.jsonl', dict(verdict='FAIL', codes=['WORDS'], why='Old word.'))]:
            with self.subTest(name=name, fields=fields):
                self.change(name, **fields)
                self.refused()
        for name in ('g-as-08/verdicts.jsonl', 'h-w01/answers.jsonl', 'g-aq-09x/extras.jsonl'):
            rows = load(self.work / name)
            for changed in (rows[1:], rows + rows[:1], [[1]] + rows[1:]):
                C.put(self.work / name, dump(changed))
                self.refused()

    def test_records_may_not_change_after_reading(self):
        self.read()
        path = self.work / 'accepted' / 'a-09.jsonl'
        C.put(path, path.read_bytes() + b'\n')
        self.refused()

    def test_accept_waits_for_flags_and_caps(self):
        """The real (b) folder for section 09, with the form check and the rows played by hand."""
        folder = self.work / 'q09'
        for name, data in make_files('restatement', source='astronomy', section=9).items():
            C.put(folder / name, data)
        cfg, source = task(folder), {k: flat(v) for k, v in sections(folder).items()}
        cases = [c for c in load(folder / 'cases.jsonl') if c['section'] == 'astronomy-09' and not c['general']]
        quote = ' '.join(source['astronomy-09'].split()[10:18])
        scene = ' '.join(cases[0]['setting_words'])
        rows = [dict(number=n, form='CLAIM', question=f'Question {n}?', answer=f'Answer {n} "{quote}" {scene if n == 1 else ""}',
                     quotes=[dict(section='astronomy-09', text=quote)] * (1 if n <= 100 else 2), told=[]) for n in cfg['numbers'] if n <= 100]
        C.put(folder / 'records.jsonl', dump(rows))
        out = self.work / 'accepted' / 'b-09.jsonl'
        with mock.patch.object(C, 'form_check', return_value=(0, [])):
            self.assertFalse(C.accept(self.work, 'b', 9))
            self.assertFalse(out.exists())
            C.flags(self.work, 'b')
            chosen = load(self.work / 'f-b' / 'records.jsonl')
            self.assertEqual(len(chosen), 1)
            levels = [dict(id=chosen[0]['id'], level='e1', claims=[], told=[cases[0]['id']], why='Tells it.')]
            C.put(self.work / 'f-b' / 'levels.jsonl', dump(levels))
            with self.assertRaises(ValueError):
                C.settle(self.work, 'b')
            for bad in (dict(level='E1', why=''), dict(level='E1', claims=['M1'])):
                C.put(self.work / 'f-b' / 'levels.jsonl', dump([dict(levels[0], **bad)]))
                with self.assertRaises(ValueError):
                    C.settle(self.work, 'b')
            C.put(self.work / 'f-b' / 'levels.jsonl', dump([dict(levels[0], level='E3')]))
            C.settle(self.work, 'b')
            self.assertFalse(C.accept(self.work, 'b', 9))  # a new incident is banned
            self.assertFalse(out.exists())
            C.put(self.work / 'f-b' / 'levels.jsonl', dump([dict(levels[0], level='E1')]))
            C.settle(self.work, 'b')
            self.assertTrue(C.accept(self.work, 'b', 9))
            self.assertEqual(load(out)[0]['told'], [cases[0]['id']])
            rows[0]['answer'] = f'Another answer "{quote}"'  # new words: the old settlement no longer applies
            C.put(folder / 'records.jsonl', dump(rows))
            self.assertTrue(C.accept(self.work, 'b', 9))
            self.assertEqual(load(out)[0]['told'], [])
            C.put(folder / 'records.jsonl', dump(dict(r, told=[cases[0]['id']]) for r in rows))
            self.assertFalse(C.accept(self.work, 'b', 9))  # over the cap
            self.assertFalse(out.exists())
        with mock.patch.object(C, 'form_check', return_value=(1, ['record 1: bad'])), self.assertRaises(ValueError):
            C.accept(self.work, 'b', 9)


if __name__ == '__main__':
    unittest.main()
