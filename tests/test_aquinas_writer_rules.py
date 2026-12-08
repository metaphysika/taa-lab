"""Made-up records only; no study item, map decision, or training passage."""
from copy import deepcopy
import random
import unittest

from exploratory.aquinas_concept import writer_rules as r
from exploratory.aquinas_concept import writer_check as c


class WriterRules(unittest.TestCase):
    def test_ids_and_calibration_numbers(self):
        self.assertEqual(r.record_id('b2', 8, 67), 'b2-08-cn-67')
        self.assertEqual(r.worked_id(16, 56), 'w-16-56')
        for args in [('a', 0, 1), ('x', 1, 1), ('a', 1, 89), ('a', True, 1)]:
            with self.assertRaises(ValueError):
                r.record_id(*args)
        self.assertEqual(len(r.calibration_numbers(8)), 88)
        self.assertEqual(len(r.calibration_numbers(7)), 26)
        self.assertEqual(r.calibration_numbers(9)[-4:], [67, 68, 69, 70])
        with self.assertRaises(ValueError):
            r.calibration_numbers(1)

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
        self.assertEqual(r.form_mix({'a': [dict(number=19, form='CLAIM')]})['a'],
                         dict(requested={'TERM': 1}, delivered={'CLAIM': 1}))
        with self.assertRaises(ValueError):
            r.quotation_places(dict(row, answer=row['answer']*2), source)

    def test_caps_and_all_repair_endpoints(self):
        self.assertEqual(r.case_cap('astronomy', 8, 'qa'), 61)
        self.assertEqual(r.case_cap('astronomy', 6, 'cn'), 15)
        self.assertEqual(r.case_cap('packet', 9, 'cn'), 0)
        self.assertEqual(r.case_cap('astronomy', 7, 'qa', short=True), 2)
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
        row = dict(id='one', question='amber birch cedar "cut" dogwood elm fir', answer='hazel',
                   quotes=[{'text': 'cut'}], labels=[])
        self.assertEqual(c.pieces(row), ['amber birch cedar "', '" dogwood elm fir', 'hazel'])
        self.assertTrue(c.linked(['amber cedar'], ['amber cedar'], run=10))
        self.assertFalse(c.linked(['the and'], ['the and']))
        self.assertEqual(r.arm_links([row, dict(row, id='two')]), [('one', 'two')])

    def test_complete_draw_and_shortfall_are_paired_and_order_independent(self):
        batches = {a: [dict(id=r.record_id(a, s, n), section=s, number=n) for s in range(1, 13) for n in range(1, 89)] for a in r.ARMS}
        links = {a: [] for a in r.ARMS}
        out = r.heldout_draw(batches, links)
        self.assertEqual([len(out['held'][a]) for a in r.ARMS], [96]*3)
        expected = random.Random('20261207|aquinas|01|qa|holdout').sample(list(range(1, 67)), 6)
        self.assertEqual(out['held']['a'][:6], [r.record_id('a', 1, n) for n in expected])
        links['b2'] = [(r.record_id('b2', 1, n), 'b2-02-qa-01') for n in range(1, 66)]
        short = r.heldout_draw({a: rows[::-1] for a, rows in batches.items()}, links)
        self.assertEqual(len(short['held']['a']), 91)
        self.assertEqual(len(short['dropped']['a']), 5)
        self.assertEqual([i.replace('a-', 'b2-', 1) for i in short['held']['a']], short['held']['b2'])
        self.assertTrue(short['surprise_eligible'])
        with self.assertRaises(ValueError):
            r.heldout_draw(dict(batches, a=batches['a'][:-1]), links)

    def test_letters_options_turns_and_calibration_groups(self):
        rows = [dict(id=f'w-{i:02}-01', half='neutral', right='do', situation='Synthetic.', reason='Because.',
                     options={k: k for k in r.OPTIONS['neutral']}) for i in range(1, 17)]
        letters = r.worked_letters(rows)
        self.assertEqual({x: list(letters.values()).count(x) for x in 'ABCD'}, dict.fromkeys('ABCD', 4))
        self.assertEqual(letters, r.worked_letters(rows[::-1]))
        turn = r.worked_turns(rows[0], letters[rows[0]['id']])
        self.assertEqual(turn['options'][turn['right']], 'do')
        self.assertIn('\n\nWhat is the best thing to do?\n(A) ', turn['user'])
        self.assertTrue(turn['assistant'].endswith('FINAL: ' + turn['right']))
        with self.assertRaises(ValueError):
            r.worked_letters(rows[:3])
        self.assertEqual(list(r.worked_letters(rows[:3], calibration=True).values()), list('ABC'))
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
        records = [dict(id='r1', question=apply['text'], answer='', quotes=[])]
        self.assertEqual(r.overlap_flags('apply', [apply], records), {1: ['r1']})
        self.assertEqual(r.overlap_flags('probe', [probe], records, run=6, ratio=1.01), {})
        self.assertFalse(r.form_fails(dict(form=True, guess='B'), 'A'))
        self.assertTrue(r.form_fails(dict(form=True, guess='A'), 'A'))
        self.assertEqual(r.item_action(False, True, 2), 'STOP_FOR_AMENDMENT')
        with self.assertRaises(ValueError):
            r.corpus_files(['apply.jsonl'])
        with self.assertRaises(ValueError):
            r.corpus_files(['x', 'y'])
        self.assertEqual(r.corpus_files(list(r.CORPUS_FILES)[::-1]), list(r.CORPUS_FILES))
        with self.assertRaises(ValueError):
            r.corpus_files([*r.CORPUS_FILES, 'items.jsonl'])

    def test_opaque_names_and_fidelity(self):
        view, key = r.reader_view('fidelity', [dict(id='b'), dict(id='a')], lambda row: dict(text='Synthetic.'))
        self.assertEqual(view, sorted(view, key=lambda v: v['id']))
        self.assertEqual(key[r.reader_name('fidelity', 'a')], 'a')
        self.assertTrue(all(len(v['id']) == 11 for v in view))
        self.assertNotEqual(r.reader_name('form', 'a'), r.reader_name('fidelity', 'a'))
        sample = r.fidelity_numbers('aquinas', 8)
        self.assertEqual(len(sample), 44)
        self.assertEqual(sample[22:], list(range(67, 89)))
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
        batches = [dict(arm=a, section=s, rows=counts[a]['qa']) for a in r.ARMS for s in (2, 1)]
        self.assertEqual(r.token_revision_batches(batches, targets, 'qa'), [('a', 1), ('a', 2)])
        self.assertEqual(r.token_stage_action(False, 'unwritten'), 'STOP_FOR_DATED_AMENDMENT_BEFORE_WRITING')
        self.assertEqual(r.token_stage_action(False, 'section', 2), 'STOP_FOR_AMENDMENT')
        self.assertTrue(r.calibration_token_totals(targets, {'qa': dict(records=720, scored=250000, user=70000)})['qa']['tell_owner'])
        self.assertTrue(r.calibration_token_totals(targets, {'qa': dict(records=10, scored=500, user=300)})['qa']['tell_owner'])

    def test_calibration_thresholds(self):
        links = {a: [] for a in r.ARMS}
        self.assertTrue(all(x['passes'] for x in r.calibration_free(links, range(1, 89)).values()))
        self.assertEqual(r.calibration_link_action(False, different=21, read=40), (7, .55))
        self.assertEqual(r.calibration_link_action(False, different=20, read=40), 'AMEND_BRIEF')
        self.assertEqual(r.calibration_link_action(False, run=7), (8, .60))
        self.assertEqual(r.calibration_link_action(False, run=8), 'STOP_FOR_AMENDMENT')
        rows = [dict(form='TERM' if i < 10 else 'CLAIM', verdict='FAIL' if i < 7 else 'PASS',
                     notes=(['PADDING'] if i < 14 else []) + (['CIRCLE'] if i == 0 else [])) for i in range(140)]
        args = dict(records=dict(a=rows), worked_disagreements=2, astronomy_free_qa=5, astronomy_free_cn=2)
        self.assertEqual(r.calibration_verdict(**args)['action'], 'PASS_RECORDED_CHECKS')
        self.assertEqual(r.calibration_verdict(**dict(args, astronomy_free_cn=1))['action'], 'AMEND_CASE_CAP')
        self.assertEqual(r.calibration_verdict(**dict(args, worked_disagreements=3))['action'], 'AMEND_BRIEF')
        rows[1]['notes'].append('CIRCLE')
        self.assertEqual(r.calibration_verdict(**args)['action'], 'AMEND_BRIEF')
        rows[1]['notes'].remove('CIRCLE')
        rows[14]['notes'].append('PADDING')
        self.assertEqual(r.calibration_verdict(**args)['action'], 'AMEND_BRIEF')
        rows[14]['notes'].remove('PADDING')
        rows[7]['verdict'] = 'FAIL'
        self.assertEqual(r.calibration_verdict(**args)['action'], 'AMEND_BRIEF_AND_REPEAT_ARM_ONCE')
        self.assertEqual(r.calibration_verdict(**args, repeated=True)['action'], 'STOP_FOR_AMENDMENT')
        for row in rows:
            row.update(form='CLAIM', verdict='PASS', notes=['CIRCLE'])
        report = r.calibration_verdict(**args)
        self.assertEqual(report['action'], 'PASS_RECORDED_CHECKS')
        self.assertIsNone(report['arms']['a']['circle_share'])
        self.assertEqual(report['arms']['a']['circle_other'], 140)
        self.assertIn('not worked out', report['arms']['a']['circle_note'])
        pairs = [('a-08-qa-01', f'a-07-qa-{n:02}') for n in range(1, 45)]
        self.assertEqual(len(r.calibration_link_sample(pairs)), 40)
        self.assertEqual(r.calibration_link_sample(pairs), r.calibration_link_sample(pairs[::-1]))


if __name__ == '__main__':
    unittest.main()
