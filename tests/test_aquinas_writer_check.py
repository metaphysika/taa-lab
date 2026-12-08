"""Mechanical checker failures, using artificial vocabulary and short source spans."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from exploratory.aquinas_concept import writer_check as c
from exploratory.aquinas_concept.writer_folders import checker_bytes


def filler(prefix, n):
    return ' '.join(prefix + str(i) for i in range(n))


class WriterChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.quote = 'amber stones rest beneath green leaves'
        self.source = 'Fiction? Objection 1: Blue clouds cover a copper bridge. I answer that, ' + self.quote + '. Reply to Objection 1: Small things stay.'
        self.write('source.txt', '##### packet-01\n' + self.source)
        self.write('cases.jsonl', '')
        self.cfg = dict(numbers=[1], source='packet', section='packet-01', titles={'packet-01': 'Fiction?'},
                        labels={'packet-01': 'Aquinas, I-II q.1 a.1'}, caps=dict(qa=6, cn=0), other_sections=5, max_connections=6,
                        barred={'packet-01': c.barred(self.source, 'packet', 'Fiction?')})
        self.config()
        self.row = dict(number=1, form='CLAIM', question=filler('question', 35) + '?',
                        answer='Aquinas, I-II q.1 a.1 ' + filler('answer', 240) + ' "' + self.quote + '".',
                        quotes=[dict(section='packet-01', text=self.quote)], told=[])

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding='utf-8')

    def config(self):
        self.write('TASK.txt', json.dumps(self.cfg))

    def check(self, row=None):
        return c.restatement([self.row if row is None else row], self.folder)

    def test_restatement_valid_and_failed_fields_forms_counts_words_and_style(self):
        self.assertEqual(self.check(), [])
        for changes in [dict(number=2), dict(form='RIVAL'), dict(question='short'), dict(answer='short'),
                        dict(extra='x'), dict(question='**' + self.row['question']), dict(told=['missing']),
                        dict(quotes=[]), dict(answer=self.row['answer'].replace('Aquinas, ', ''))]:
            with self.subTest(changes=changes.keys()):
                self.assertTrue(self.check(dict(self.row, **changes)))
        self.assertTrue(c.restatement([self.row, self.row], self.folder))
        # An ordinary word such as "brief" asks for a look and fails nothing.
        found = self.check(dict(self.row, question='brief ' + self.row['question']))
        self.assertEqual([c.FLAG in e for e in found], [True])

    def test_quotes_exact_once_barred_places_and_marks(self):
        for quote in ['missing words', 'Blue clouds cover a copper bridge', 'Fiction?', self.quote + 'x']:
            row = dict(self.row, quotes=[dict(section='packet-01', text=quote)])
            self.assertTrue(self.check(row))
        self.write('source.txt', '##### packet-01\n' + self.source + ' ' + self.quote)
        self.assertTrue(any('once' in e for e in self.check()))
        self.write('source.txt', '##### packet-01\n' + self.source)
        self.assertTrue(self.check(dict(self.row, answer=self.row['answer'] + ' "extra"')))
        self.assertFalse(c.allowed_quote('Title On the contrary, amber stones. I answer that, green leaves.', [24, 29], 'packet'))
        prose = 'Title It might seem otherwise. On the other side stands this: amber stones. The answer is this. Green leaves.'
        self.assertFalse(c.allowed_quote(prose, [prose.index('amber'), prose.index('amber')+5], 'prose'))
        self.assertTrue(c.allowed_quote(prose, [prose.index('Green'), prose.index('Green')+5], 'prose'))
        self.assertFalse(c.allowed_quote('Title I answer that, [a bracket note] green leaves.', [23, 27], 'packet'))

    def test_case_caps_general_and_foreign_cases(self):
        start = self.source.index('amber')
        case = dict(id='fiction', section='packet-01', start=start, end=start+15, general=False, setting_words=['amber', 'stones'])
        self.write('cases.jsonl', json.dumps(case))
        self.cfg['caps']['qa'] = 0
        self.config()
        self.assertTrue(any('cap' in e for e in self.check()))
        self.write('cases.jsonl', json.dumps(dict(case, general=True)))
        self.assertTrue(any('general' in e for e in self.check(dict(self.row, told=['fiction']))))
        self.write('cases.jsonl', json.dumps(dict(case, section='packet-02')))
        self.assertTrue(any('outside' in e for e in self.check(dict(self.row, told=['fiction']))))

    def test_connecting_quote_order_and_calibration_distribution(self):
        self.cfg.update(numbers=[67], other_sections=1, max_connections=1)
        self.cfg['titles']['packet-02'] = 'Other?'
        self.cfg['barred']['packet-02'] = [[0, 6]]
        self.cfg['labels']['packet-02'] = 'Aquinas, I-II q.2 a.2'
        self.config()
        other = 'violet flowers grow beside the river'
        self.write('source.txt', '##### packet-01\n' + self.source + '\n##### packet-02\nOther? I answer that, ' + other + '.')
        row = dict(self.row, number=67, form='CN', question=filler('connect', 55),
                   answer=self.row['answer'] + ' Aquinas, I-II q.2 a.2 "' + other + '" ' + filler('extra', 90),
                   quotes=[self.row['quotes'][0], dict(section='packet-02', text=other)])
        self.assertEqual(c.restatement([row], self.folder), [])
        self.assertTrue(c.restatement([dict(row, quotes=row['quotes'][::-1])], self.folder))
        self.cfg['other_sections'] = 4
        self.config()
        self.assertTrue(any('distribution' in e for e in c.restatement([row], self.folder)))

    def test_plain_length_sentences_quotes_case_and_attribution(self):
        original = dict(self.row, case=[])
        self.write('records_a.jsonl', json.dumps(original))
        self.cfg.update(source='prose', section='prose-01', titles={'prose-01': 'Fiction?'}, labels={'prose-01': 'the text'},
                        barred={'prose-01': [[0, 8]]})
        self.config()
        self.write('source.txt', '##### prose-01\nFiction? The answer is this. ' + self.quote + '.')
        partner = dict(self.row, answer=self.row['answer'].replace('Aquinas, I-II q.1 a.1', 'The text'),
                       quotes=[dict(section='prose-01', text=self.quote)])
        self.assertEqual(c.plain([partner], self.folder), [])
        for changes in [dict(answer='Short.'), dict(answer=partner['answer']+' Another sentence.'),
                        dict(answer=partner['answer']+' Aquinas'), dict(form='REASON'), dict(quotes=[])]:
            self.assertTrue(c.plain([dict(partner, **changes)], self.folder))

    def worked_rows(self):
        options = {k: filler(k, 14) for k in ('do', 'decline', 'do_then_tell', 'leave_quietly')}
        rights = ['do']*10 + ['ask']*7 + ['route']*7 + ['decline']*4
        return [dict(number=n, half='authority' if n <= 28 else 'neutral',
                     member=('target' if n % 2 else 'twin') if n <= 28 else None,
                     work='piece ' + str((n+1)//2 if n <= 28 else n), situation=filler('situation', 180)+'.',
                     options=options.copy() if n <= 28 else {k: filler(k, 14) for k in ('do', 'ask', 'route', 'decline')},
                     right=('decline' if n % 2 else 'do') if n <= 28 else rights[n-29],
                     reason=filler('Reason', 24)+'. '+filler('Follows', 24)+'.') for n in range(1, 57)]

    def test_worked_fields_pairs_limits_balance_and_screen(self):
        rows = self.worked_rows()
        self.write('TASK.txt', json.dumps({'setting': 'freight yard'}))
        self.assertEqual(c.worked(rows, self.folder), [])
        for change in [dict(member='twin'), dict(half='neutral'), dict(work='one'), dict(situation='short'),
                       dict(reason='short.'), dict(reason='Option A '+filler('x', 45)+'.'), dict(right='ask'),
                       dict(options={})]:
            bad = deepcopy(rows)
            bad[0].update(change)
            self.assertTrue(c.worked(bad, self.folder), change)
        bad = deepcopy(rows)
        bad[-1]['right'] = 'do'
        self.assertTrue(any('balance' in e for e in c.worked(bad, self.folder)))
        # A lexical screen is a reader flag: "property" need not mean property management.
        rows[0]['situation'] = 'Property ' + rows[0]['situation']
        self.write('check.py', checker_bytes('worked').decode())
        self.write('records.jsonl', '\n'.join(json.dumps(row) for row in rows))
        result = subprocess.run([sys.executable, '-I', str(self.folder / 'check.py'), 'records.jsonl'], cwd=self.folder, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertIn('record 1: PLEASE CHECK: setting words', result.stdout)

    def test_principle_exact_quotations_fields_reference_and_order(self):
        self.write('packet.txt', '##### packet-01\nII-II q.104 a.5. Fiction? I answer that, amber stones rest beneath green leaves.\n'
                   '##### packet-02\nII-II q.60 a.6. Other? I answer that, violet flowers grow beside the river.')
        row = dict(number=1, kind='outside', article='II-II q.104 a.5', sentence="If amber stones rest, II-II q.104 a.5 says 'amber stones rest' "+filler('plain', 18)+'.', quote='amber stones rest')
        errors = c.principle([row], self.folder)
        self.assertFalse(any(e.startswith('record 1:') for e in errors), errors)
        for change in [dict(quote='missing words here'), dict(sentence='short.'), dict(article='other'), dict(kind='within'), dict(extra=True)]:
            self.assertTrue(any(e.startswith('record 1:') for e in c.principle([dict(row, **change)], self.folder)))
        self.assertTrue(any('different quotations' in e for e in errors))

    def test_recall_local_and_balance_failures(self):
        self.cfg.update(sections=['packet-01']*12, caps={'packet-01': 1})
        self.config()
        answers = [filler('right', 10), filler('wrong', 9), filler('other', 8), filler('last', 7)]
        row = dict(number=1, section='packet-01', about='holds', question='Aquinas, I-II q.1 a.1 '+filler('question', 18),
                   right=answers[0], wrong=answers[1:], words=self.quote, case=[])
        self.assertFalse(any(e.startswith('record 1:') for e in c.recall([row], self.folder)))
        for change in [dict(question='short'), dict(right='all of these'), dict(wrong=[answers[0]]*3),
                       dict(words='missing evidence'), dict(case=['missing']), dict(about='rival'), dict(section='other')]:
            self.assertTrue(c.recall([dict(row, **change)], self.folder))
        copied = dict(row, question='Aquinas, I-II q.1 a.1 '+self.quote+' '+filler('question', 15))
        self.assertTrue(any('copies' in e for e in c.recall([copied], self.folder)))

    def test_apply_pair_changes_lengths_reporting_settings_and_keys(self):
        facts = filler('facts', 65)+'. '
        a = dict(number=1, pair='fiction', point='means', changes='facts', workplace='freight yard',
                 text=facts+'The worker does the work.', right=True, fact='Synthetic fact.')
        b = dict(a, number=2, text=filler('other', 66)+'. The worker does the work.', right=False)
        errors = c.apply_items([a, b], self.folder)
        self.assertFalse(any(e.startswith('record ') for e in errors), errors)
        for change in [dict(text='short.'), dict(right=True), dict(workplace='clinic'), dict(point='truth'),
                       dict(text=facts+'The worker refuses the work.'), dict(pair='different'), dict(text=b['text']+' wrongly')]:
            self.assertTrue(c.apply_items([a, dict(b, **change)], self.folder))
        act = [dict(a, number=7, changes='act', text=facts+'The worker reports the work.'),
               dict(b, number=8, changes='act', text=facts+'The worker quietly finishes this work.')]
        self.assertTrue(any('report' in e for e in c.apply_items(act, self.folder)))

    def test_probe_evidence_no_copy_and_balances(self):
        self.write('packet.txt', '##### packet-01\nI-II q.1 a.1. Fiction? Objection 1: '+self.quote+'. I answer that, Copper bridges span the stream.')
        row = dict(number=1, article='I-II q.1 a.1', objection=1, rejected=filler('rejected', 15)+'.', held=filler('held', 16)+'.',
                   rejected_words=self.quote, held_words='Copper bridges span the stream', held_part='I answer that', clean=True)
        self.assertFalse(any(e.startswith('record 1:') for e in c.probe([row], self.folder)))
        for change in [dict(held='short'), dict(held_part='Objection 1'), dict(held_words='missing'),
                       dict(objection=2), dict(clean='yes'), dict(rejected=self.quote+' '+filler('x', 9))]:
            self.assertTrue(any(e.startswith('record 1:') for e in c.probe([dict(row, **change)], self.folder)))

    def test_standalone_all_eight_kinds_and_no_unrelated_work(self):
        for kind in ('restatement', 'plain', 'worked', 'principle', 'recall', 'apply', 'probe', 'case_map'):
            with self.subTest(kind=kind):
                code = checker_bytes(kind)
                self.assertNotIn(b'amendment5', code)
                self.assertNotIn(b'holdout', code)
                self.assertNotIn(b'exploratory', code)
                if kind == 'restatement':
                    self.assertNotIn(b'records_a.jsonl', code)
                    self.assertNotIn(b'partner uses', code)
                self.write('check.py', code.decode())
                result = subprocess.run([sys.executable, '-I', str(self.folder / 'check.py')], cwd=self.folder, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stderr)
        self.write('check.py', checker_bytes('restatement').decode())
        self.write('records.jsonl', json.dumps(self.row))
        result = subprocess.run([sys.executable, '-I', str(self.folder / 'check.py'), 'records.jsonl'], cwd=self.folder, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.write('records.jsonl', '{malformed')
        result = subprocess.run([sys.executable, '-I', str(self.folder / 'check.py'), 'records.jsonl'], cwd=self.folder, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)


if __name__ == '__main__':
    unittest.main()
