"""Made-up records only; no study item, map decision, or training passage."""
from copy import deepcopy
import random
import unittest

from exploratory.aquinas_concept import writer_rules as r
from exploratory.aquinas_concept import writer_check as c
from tests.test_aquinas_writer_fixtures import worked_rows


class WriterRules(unittest.TestCase):
    def test_ids_and_batch_sizes(self):
        self.assertEqual(r.record_id('a', 8, 7), 'a-08-qa-07')
        self.assertEqual(r.worked_id(16, 56), 'w-16-56')
        for args in [('a', 0, 1), ('x', 1, 1), ('a', 1, 78), ('a', 8, 45), ('b2', 8, 101), ('a', True, 1)]:
            with self.assertRaises(ValueError):
                r.record_id(*args)
        self.assertEqual((sum(r.QA.values()), sum(r.CN.values())), (1056, 0))  # amendment 11
        self.assertTrue(all(n % 11 == 0 for n in [*r.QA.values(), *r.CN.values()]))
        self.assertEqual(r.CALIBRATION_RECORDS, 44 + 99)
        # Sections 10 and 11 have 121 Q&A records; numbers above 100 are still Q&A, never connecting.
        self.assertEqual([r.record_id(a, 10, 101) for a in ('a', 'b', 'b2')], ['a-10-qa-101', 'b-10-qa-101', 'b2-10-qa-101'])
        self.assertEqual(r.component(121, 11), 'qa')
        cfg = dict(numbers=list(r.record_numbers(10)), per_form=r.QA[10]//11)
        self.assertFalse(101 > 11*cfg['per_form'])
        self.assertEqual(r.record_numbers(8)[-1], 44)

    def test_places_quoted_told_paired_and_reader_override(self):
        q = 'amber stones rest beneath green leaves'
        source = {'packet-01': 'Title ' + q + '.'}
        row = dict(question='A question.', answer='Says "' + q + '".', quotes=[dict(section='packet-01', text=q)], told=['occasion'])
        places = r.quotation_places(row, source)
        a, b = places[0]['answer_place']
        self.assertEqual(row['answer'][a:b], q)
        cases = [dict(id='quotation', section='packet-01', start=6, end=20, general=True, setting_words=['amber', 'stones']),
                 dict(id='occasion', section='packet-01', start=100, end=200, general=False, setting_words=['green', 'leaves'])]
        used = r.case_use(row, cases, places)
        self.assertEqual(used['case'], ['occasion', 'quotation'])
        self.assertEqual(r.use_counts([used]), dict(only_quoted=0, told=1, only_paired=0))
        only_quote = r.case_use(row, cases, places, reader_told=[])
        self.assertEqual(r.use_counts([only_quote])['only_quoted'], 1)
        with self.assertRaises(ValueError):
            r.case_use(dict(row, told=['quotation']), cases, places)
        paired = r.case_use(dict(row, told=[]), cases, [], partner={'case': ['old']})
        self.assertTrue(paired['paired'])
        self.assertEqual(paired['case'], [])
        with self.assertRaises(ValueError):
            r.case_use(row, cases, places, partner={'case': []})
        self.assertEqual(r.case_flags(dict(row, case=[]), cases), {'occasion': ['green', 'leaves']})
        self.assertTrue(r.audit_flags(dict(row, form='NEWCOMER'), cases)['newcomer'])
        accepted = r.accepted_record(dict(row, number=1), 'a', 1, source, cases, labels=['source label'])
        self.assertEqual(accepted['id'], 'a-01-qa-01')
        self.assertEqual(accepted['labels'], ['source label'])
        self.assertEqual(r.form_mix({'a': [dict(number=19, section=s, form='CLAIM') for s in ('08', '09')]})['a'],
                         dict(requested={'DISTINCTION': 1, 'STEP': 1}, delivered={'CLAIM': 2}))
        with self.assertRaises(ValueError):
            r.quotation_places(dict(row, answer=row['answer']*2), source)

    def test_caps_and_all_repair_endpoints(self):
        self.assertEqual(r.case_cap('astronomy', 8, 'qa'), 44)
        self.assertEqual(r.case_cap('astronomy', 6, 'qa'), 68)
        self.assertEqual(r.case_cap('astronomy', 6, 'cn'), 0)
        self.assertEqual(r.case_cap('packet', 9, 'cn'), 0)
        self.assertEqual([r.case_cap('packet', s, 'qa') for s in (8, 9, 10)], [4, 9, 11])
        ids = ['a-01-qa-01', 'a-01-qa-02', 'a-01-qa-03']
        self.assertEqual(r.repair_order(ids, 2, 1), r.repair_order(ids[::-1], 2, 1))
        with self.assertRaises(ValueError):
            r.repair_order(ids, 1, 3)
        self.assertEqual([r.cap_action(True, n) for n in (0, 1, 2)], ['REPLACE', 'REPLACE', 'REWRITE_ONCE'])
        self.assertEqual(r.cap_action(True, 2, True), 'STOP_FOR_AMENDMENT')
        self.assertEqual(r.pair_action(True, 2), 'STOP_FOR_AMENDMENT')

    def test_links_keep_piece_boundaries_and_both_ratios(self):
        text = 'amber birch cedar dogwood elm fir'
        self.assertTrue(c.linked([text], [text]))
        self.assertFalse(c.linked(['amber birch cedar', 'dogwood elm fir'], [text], ratio=1.01))
        self.assertFalse(c.linked(['amber birch cedar', 'dogwood elm fir'], [text], run=6, ratio=1.01))
        row = dict(id='one', question='hazel', answer='amber birch cedar "cut" dogwood elm fir',
                   quotes=[{'text': 'cut'}], labels=[])
        self.assertEqual(c.pieces(row), ['hazel', 'amber birch cedar "', '" dogwood elm fir'])
        self.assertTrue(c.linked(['amber cedar'], ['amber cedar'], run=10))
        self.assertFalse(c.linked(['the and'], ['the and']))
        self.assertEqual(r.arm_links([row, dict(row, id='two')]), [('one', 'two')])

    def test_complete_draw_and_shortfall_are_paired_and_order_independent(self):
        batches = {a: [dict(id=r.record_id(a, s, n), section=s, number=n) for s in r.QA for n in r.record_numbers(s)] for a in r.ARMS}
        links = {a: [] for a in r.ARMS}
        out = r.heldout_draw(batches, links)
        self.assertEqual([len(out['held'][a]) for a in r.ARMS], [96]*3)
        expected = random.Random('20261207|aquinas|01|qa|holdout').sample(list(range(1, 78)), 7)
        self.assertEqual(out['held']['a'][:7], [r.record_id('a', 1, n) for n in expected])
        links['b2'] = [(r.record_id('b2', 1, n), 'b2-02-qa-01') for n in range(1, 74)]
        short = r.heldout_draw({a: rows[::-1] for a, rows in batches.items()}, links)
        self.assertEqual(len(short['held']['a']), 93)
        self.assertEqual(len(short['dropped']['a']), 3)
        self.assertEqual([i.replace('a-', 'b2-', 1) for i in short['held']['a']], short['held']['b2'])
        self.assertTrue(short['surprise_eligible'])
        with self.assertRaises(ValueError):
            r.heldout_draw(dict(batches, a=batches['a'][:-1]), links)

    def test_letters_options_turns_and_calibration_groups(self):
        rows = worked_rows(range(1,17))
        letters = r.worked_letters(rows)
        self.assertEqual({x: list(letters.values()).count(x) for x in 'ABCD'}, dict.fromkeys('ABCD', 224))
        self.assertEqual(letters, r.worked_letters(rows[::-1]))
        turn = r.worked_turns(rows[0], letters[rows[0]['id']])
        self.assertEqual(turn['options'][turn['right']], rows[0]['right'])
        self.assertIn('\n\nWhat is the best thing to do?\n(A) ', turn['user'])
        self.assertTrue(turn['assistant'].endswith('FINAL: ' + turn['right']))
        with self.assertRaises(ValueError):
            r.worked_letters(rows[:3])
        self.assertEqual(list(r.worked_letters(rows[28:31], calibration=True).values()), list('ABC'))
        authority = [dict(id=r.worked_id(1, n), half='authority', right='decline' if n % 2 else 'do') for n in range(1, 29)]
        calibration = r.worked_letters(authority, calibration=True)
        for right in ('decline', 'do'):
            group = [calibration[row['id']] for row in authority if row['right'] == right]
            self.assertEqual(group, list('ABCDABCDABCDAB'))

    def test_principle_assignment_thresholds_and_seeds(self):
        accepted = [dict(number=n, kind='outside' if n <= 60 else 'within',
                         article='II-II q.60 a.6' if 41 <= n <= 60 else 'II-II q.104 a.5') for n in range(1, 121)]
        targets, twins = [f't{i:03}' for i in range(300)], [f'w{i:03}' for i in range(300)]
        assigned = r.principle_assignment(accepted, targets, twins)
        self.assertEqual(len(assigned), 600)
        self.assertTrue(all(list(assigned.values()).count(n) == 5 for n in range(1, 121)))
        self.assertEqual(assigned, r.principle_assignment(accepted[::-1], targets[::-1], twins[::-1]))
        with self.assertRaises(ValueError):
            r.principle_assignment(accepted[12:], targets, twins)

    def test_item_views_keys_evidence_and_overlap(self):
        recall = dict(number=1, question='amber cedar birch', right='right answer', wrong=['wrong one', 'wrong two', 'wrong three'], words='PRIVATE', case=[])
        orders = r.recall_orders(recall, 'packet')
        self.assertEqual({o['right'] for o in orders}, set('ABCD'))
        self.assertNotIn('words', str(orders))
        self.assertEqual(r.item_presentation('recall', [recall], 'packet'), orders)
        apply = dict(number=1, pair='private pair', text='amber birch cedar dogwood elm fir', fact='PRIVATE', right=True)
        self.assertNotIn('pair', str(r.item_presentation('apply', [apply])))
        probe = dict(number=1, rejected='amber birch cedar', held='dogwood elm fir', held_words='PRIVATE')
        self.assertEqual(len(r.item_presentation('probe', [probe])), 2)
        records = [dict(id='r1', question=apply['text'], answer='', quotes=[], labels=[])]
        self.assertEqual(r.overlap_flags('apply', [apply], records), {1: ['r1']})
        self.assertEqual(r.overlap_flags('probe', [probe], records, run=6, ratio=1.01), {})
        self.assertFalse(r.form_fails(dict(form=True, guess='B'), 'A'))
        self.assertTrue(r.form_fails(dict(form=True, guess='A'), 'A'))
        self.assertEqual(r.item_action(False, True, 2), 'STOP_FOR_AMENDMENT')
        with self.assertRaises(ValueError):
            r.corpus_files(['apply.jsonl'], {})
        with self.assertRaises(ValueError):
            r.corpus_files(['x', 'y'], {})
        with self.assertRaises(ValueError):
            r.corpus_files([*r.CORPUS_FILES, 'items.jsonl'], {})

    def test_opaque_names_and_fidelity(self):
        view, key = r.reader_view('fidelity', [dict(id='b'), dict(id='a')], lambda row: dict(text='Synthetic.'))
        self.assertEqual(view, sorted(view, key=lambda v: v['id']))
        self.assertEqual(key[r.reader_name('fidelity', 'a')], 'a')
        self.assertTrue(all(len(v['id']) == 11 for v in view))
        self.assertNotEqual(r.reader_name('form', 'a'), r.reader_name('fidelity', 'a'))
        sample = r.fidelity_numbers('aquinas', 8)
        self.assertEqual(len(sample), 22)
        self.assertTrue(all(n <= 44 for n in sample))
        self.assertTrue(r.fidelity_pass(1))
        self.assertFalse(r.fidelity_pass(2))
        with self.assertRaises(ValueError):
            r.fidelity_numbers('a', 8)

    def test_tokens_smaller_denominator_deciles_cap_and_targets(self):
        counts = {a: {'qa': [dict(total=100, scored=50, user=20) for _ in range(10)]} for a in r.ARMS}
        self.assertEqual(r.token_comparison(counts)[1], [])
        truncated = deepcopy(counts)
        truncated['a']['qa'][0]['truncations'] = 1
        self.assertTrue(any('truncations' in e for e in r.token_comparison(truncated)[1]))
        bad = deepcopy(counts)
        bad['b']['qa'][0]['total'] = 769
        self.assertTrue(any('768' in e for e in r.token_comparison(bad)[1]))
        for row in bad['b']['qa']:
            row.update(total=104, scored=52)
        errors = r.token_comparison(bad)[1]
        self.assertTrue(any('total differs' in e for e in errors))
        self.assertTrue(any('scored differs' in e for e in errors))
        decile = deepcopy(counts)
        for i, row in enumerate(decile['b']['qa']):
            row['total'] = 80 if i < 5 else 120
        self.assertTrue(any('decile' in e for e in r.token_comparison(decile)[1]))
        targets = r.token_targets(counts['a'])
        self.assertEqual(targets['qa'], dict(scored=50, user=20))
        self.assertEqual(r.target_feedback(counts['a']['qa'], targets['qa']), {})
        self.assertEqual(r.target_feedback(bad['b']['qa'], targets['qa'])['scored']['code'], 'TOO LONG')
        batches = [dict(arm=a, section=s, component='qa', rows=counts[a]['qa']) for a in r.ARMS for s in (2, 1)]
        self.assertEqual(r.token_revision_batches(batches, {1: targets, 2: targets}, 'qa'), [('b', 1), ('b', 2)])
        self.assertEqual(r.token_stage_action(False, 'unwritten'), 'STOP_FOR_DATED_AMENDMENT_BEFORE_WRITING')
        self.assertEqual(r.token_stage_action(False, 'section', 2), 'STOP_FOR_AMENDMENT')
        self.assertTrue(r.calibration_token_totals(targets, {'qa': dict(records=720, scored=250000, user=70000)})['qa']['tell_owner'])
        self.assertTrue(r.calibration_token_totals(targets, {'qa': dict(records=10, scored=500, user=300)})['qa']['tell_owner'])

    def test_calibration_thresholds(self):
        links = {a: [] for a in r.ARMS}
        self.assertTrue(all(x['passes'] for x in r.calibration_free(links).values()))
        links['b'] = [(r.record_id('b', 8, n), r.record_id('b', 9, 1)) for n in range(1, 40)]
        free = r.calibration_free(links)
        self.assertEqual([k for k, v in free.items() if not v['passes']], [('astronomy', '08', 'qa')])
        self.assertEqual(len(free['astronomy', '08', 'qa']['numbers']), 5)
        self.assertEqual(r.calibration_link_action(False, different=21, read=40), (7, .55))
        self.assertEqual(r.calibration_link_action(False, different=20, read=40), 'AMEND_BRIEF')
        self.assertEqual(r.calibration_link_action(False, run=7), (8, .60))
        self.assertEqual(r.calibration_link_action(False, run=8), 'STOP_FOR_AMENDMENT')
        rows = [dict(id=f'a-fixture-{i}', form='TERM' if i < 10 else 'CLAIM', verdict='FAIL' if i < 6 else 'PASS',
                     notes=['CIRCLE'] if i == 0 else []) for i in range(132)]
        many = [row['id'] for row in rows[:14]]
        args = dict(records=dict(a=rows), padded_ids=many[:13], worked_disagreements=2, size=132)
        self.assertEqual(r.calibration_verdict(**args)['action'], 'PASS_RECORDED_CHECKS')
        self.assertEqual(r.calibration_verdict(**args)['limits'], dict(fidelity=6, padding=13))
        self.assertEqual(r.calibration_verdict(**dict(args, worked_disagreements=3))['action'], 'AMEND_BRIEF')
        rows[1]['notes'].append('CIRCLE')
        self.assertEqual(r.calibration_verdict(**args)['action'], 'AMEND_BRIEF')
        rows[1]['notes'].remove('CIRCLE')
        self.assertEqual(r.calibration_verdict(**dict(args, padded_ids=many))['action'], 'AMEND_BRIEF')
        for unknown in (['r0123456789'], 'a'):
            with self.assertRaises(ValueError):
                r.calibration_verdict(**dict(args, padded_ids=unknown))
        rows[6]['verdict'] = 'FAIL'
        self.assertEqual(r.calibration_verdict(**args)['action'], 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE')
        confirmed = {row['id'] for row in rows[1:7]}
        self.assertEqual(r.calibration_verdict(**args, confirmed=confirmed)['action'], 'PASS_RECORDED_CHECKS')
        self.assertEqual(r.calibration_verdict(**args, confirmed=confirmed)['arms']['a']['unconfirmed'], 1)
        self.assertEqual(r.calibration_verdict(**args, repeated=True)['action'], 'STOP_FOR_AMENDMENT')
        for row in rows:
            row.update(form='CLAIM', verdict='PASS', notes=['CIRCLE'])
        report = r.calibration_verdict(**args)
        self.assertEqual(report['action'], 'PASS_RECORDED_CHECKS')
        self.assertIsNone(report['arms']['a']['circle_share'])
        self.assertEqual(report['arms']['a']['circle_other'], 132)
        self.assertIn('not worked out', report['arms']['a']['circle_note'])
        pairs = [('a-08-qa-01', f'a-07-qa-{n:02}') for n in range(1, 45)]
        self.assertEqual(len(r.calibration_link_sample(pairs)), 40)
        self.assertEqual(r.calibration_link_sample(pairs), r.calibration_link_sample(pairs[::-1]))

    def test_idle_sentences(self):
        self.assertFalse(r.padded(r.idle_share([40, 40, 20], [3])))  # exactly 20% is not padded
        self.assertTrue(r.padded(r.idle_share([40, 39, 21], [3])))
        for empty in ([], [0], [True]):
            with self.assertRaises(ValueError):
                r.idle_share(empty, [])
        for bad in ([0], [4], [1, 1], [True], ['1']):
            with self.assertRaises(ValueError):
                r.idle_share([1, 1, 1], bad)
        marks = lambda filled, cut: [('filled', i < filled) for i in range(8)] + [('cut', i < cut) for i in range(8)]
        self.assertEqual([r.idle_reading_counts(marks(*m)) for m in ((7, 2), (6, 0), (8, 3))], [True, False, False])
        with self.assertRaises(ValueError):
            r.idle_reading_counts(marks(8, 0)[1:])
        with self.assertRaises(ValueError):
            r.idle_reading_counts([(kind, int(p)) for kind, p in marks(8, 0)])
        self.assertEqual([r.early_action(*a) for a in ((4, 4, True), (5, 0, True), (0, 5, True))],
                         ['GO_ON'] + ['AMEND_BRIEF_AND_REPEAT_ARM_ONCE_OR_STOP']*2)
        self.assertEqual(r.early_action(0, 9, False), 'FRESH_IDLE_READER_ONCE_OR_STOP')
        self.assertEqual(r.early_action(5, 0, False), 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE_OR_STOP')


if __name__ == '__main__':
    unittest.main()
