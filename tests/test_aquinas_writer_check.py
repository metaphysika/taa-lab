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
from tests.test_aquinas_writer_fixtures import worked_rows, recall_rows, apply_rows, probe_fixture, principle_fixture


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
        self.cfg = dict(per_form=3, near=dict(run=6, ratio=.50), numbers=[1], source='packet', section='packet-01', titles={'packet-01': 'Fiction?'},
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
        for bad in [dict(section='packet-01'), 'words', dict(section=['packet-01'], text='words')]:
            self.assertIn('record 1: invalid quotation fields or section', self.check(dict(self.row, quotes=[bad])))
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
        self.cfg.update(numbers=[101], other_sections=1, max_connections=1)
        self.cfg['titles']['packet-02'] = 'Other?'
        self.cfg['barred']['packet-02'] = [[0, 6]]
        self.cfg['labels']['packet-02'] = 'Aquinas, I-II q.2 a.2'
        self.config()
        other = 'violet flowers grow beside the river'
        self.write('source.txt', '##### packet-01\n' + self.source + '\n##### packet-02\nOther? I answer that, ' + other + '.')
        row = dict(self.row, number=101, form='CN', question=filler('connect', 55),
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
        self.write('glossary.json', json.dumps({'terms': []}))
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
        return [{k:v for k,v in row.items() if k != 'id'} for row in worked_rows()]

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

    def cli(self, kind, rows):
        self.write('check.py', checker_bytes(kind).decode())
        self.write('records.jsonl', '\n'.join(json.dumps(row) for row in rows))
        result = subprocess.run([sys.executable, '-I', str(self.folder / 'check.py'), 'records.jsonl'], cwd=self.folder, capture_output=True, text=True)
        self.assertEqual(result.stderr, '')
        return result.returncode, result.stdout

    def assert_bad(self, kind, rows, index, changes, messages):
        bad = deepcopy(rows)
        bad[index].update(changes)
        check = {'apply': c.apply_items}.get(kind, getattr(c, kind, None))
        self.assertEqual(check(bad, self.folder), messages)
        self.assertEqual(self.cli(kind, bad), (1, '\n'.join(messages)+'\n'))

    def test_principle_exact_quotations_fields_reference_and_order(self):
        source, rows = principle_fixture()
        self.write('packet.txt', source)
        self.assertEqual(c.principle(rows,self.folder), [])
        self.assertEqual(self.cli('principle',rows)[0], 0)
        # The same words may stand twice in an article, but a part of a word is no quotation.
        self.write('packet.txt', source.replace('##### packet-02', rows[0]['quote'] + '.\n##### packet-02'))
        self.assertEqual(c.principle(rows,self.folder), [])
        self.write('packet.txt', source)
        cut = rows[0]['quote'][:-1]
        self.assert_bad('principle',rows,0,dict(quote=cut, sentence=rows[0]['sentence'].replace(rows[0]['quote'], cut)),
                        ['record 1: quotation must be word for word in the answer or a reply'])
        for joint in ("fellow-", "fellow'"):
            self.write('packet.txt', source.replace(rows[0]['quote'], joint + rows[0]['quote']))
            self.assertIn('record 1: quotation must be word for word in the answer or a reply', c.principle(rows, self.folder))
        self.write('packet.txt', source)
        self.assert_bad('principle',rows,0,dict(article='other'), ['record 1: kind or article is out of order'])
        self.assert_bad('principle',rows,0,dict(kind='within'), ['record 1: kind or article is out of order'])
        self.assert_bad('principle',rows,0,dict(extra=True), ['record 1: fields do not match the brief'])

    def test_recall_local_and_balance_failures(self):
        self.cfg.update(sections=['packet-01']*12, caps={'packet-01': 1})
        # Give all sections distinct ids so per-section rank counts are meaningful.
        self.cfg['sections'] = [f'packet-{n:02}' for n in range(1,13)]
        self.cfg['labels'] = {key:'Fiction '+key for key in self.cfg['sections']}
        self.cfg['caps'] = dict.fromkeys(self.cfg['sections'],1)
        self.write('source.txt',''.join('##### '+key+'\n'+self.source+'\n' for key in self.cfg['sections']))
        self.config()
        rows=recall_rows(self.cfg,self.quote)
        self.assertEqual(c.recall(rows,self.folder), [])
        self.assertEqual(self.cli('recall',rows)[0],0)
        for change, messages in [
            (dict(question='short'),['record 1: question or answer word limits fail','record 1: question must name the view with its exact label']),
            (dict(words='missing evidence'),['record 1: exact words must occur once in the named passage']),
            (dict(case=['missing']),['record 1: unknown, foreign, or general case']),
            (dict(about='rival'),['record 1: wrong section or question form']),
            (dict(section='other'),['record 1: wrong section or question form']),
            (dict(question=rows[0]['question']+' '+self.quote),['record 1: copies more than five source words in a row'])]:
            self.assert_bad('recall',rows,0,change,messages)

    def test_apply_pair_changes_lengths_reporting_settings_and_keys(self):
        rows=apply_rows()
        self.assertEqual(c.apply_items(rows,self.folder), [])
        self.assertEqual(self.cli('apply',rows)[0],0)
        for change,messages in [
            (dict(point='truth'),['record 2: wrong point, change, or workplace']),
            (dict(pair='different'),['record 1: pair identity, workplace, or keys fail']),
            (dict(text=rows[1]['text'].replace('does','refuses')),['record 1: pair changes the wrong part'])]:
            self.assert_bad('apply',rows,1,change,messages)

    def test_probe_evidence_no_copy_and_balances(self):
        source,rows=probe_fixture()
        self.write('packet.txt','##### packet-01\n'+source)
        self.assertEqual(c.probe(rows,self.folder), [])
        self.assertEqual(self.cli('probe',rows)[0],0)
        for change,messages in [
            (dict(objection=2),['record 1: wrong article or objection order']),
            (dict(clean='yes'),['record 1: fields do not match the outline']),
            (dict(held_words='missing'),['record 1: exact words must occur once in the named passage']),
            (dict(held_part='Objection 1'),['record 1: held evidence must come from the answer or a reply','record 1: exact words must occur once in the named passage'])]:
            self.assert_bad('probe',rows,0,change,messages)

    def test_standalone_all_eight_kinds_and_no_unrelated_work(self):
        for kind in ('restatement', 'plain', 'worked', 'principle', 'recall', 'apply', 'probe', 'case_map'):
            with self.subTest(kind=kind):
                code = checker_bytes(kind)
                self.assertNotIn(b'amendment5', code)
                self.assertNotIn(b'holdout', code)
                self.assertNotIn(b'exploratory', code)
                if kind == 'restatement':
                    self.assertNotIn(b'records_a.jsonl', code)
                    for word in (b'partner', b'glossary', b'originals', b'finished record'):
                        self.assertNotIn(word, code)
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
