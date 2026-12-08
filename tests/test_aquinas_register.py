import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from exploratory.aquinas_concept import register as r

ROOT = Path(__file__).resolve().parents[1]
BRIEF = ROOT / 'docs/process/AQUINAS_REGISTER_READER_BRIEF.md'
S = {'packet-01': 'Is it so? Objection 1: A miller sells wet flour. He repays it. I answer that, Oil feeds a lamp. '
                  'A guard sleeps. The gate falls.',
     'prose-01': 'Can it be so? A grinder sells damp flour. He gives it back. Oil feeds a lamp. A watchman dozes.',
     'astronomy-01': 'THE EARTH A boy whirls a stone. It flies off.'}


def row(ident, section, span, kind='CASE', settings=None, mirrors=(), stance='AFFIRMED'):
    case = kind == 'CASE'
    return dict(id=ident, section=section, kind=kind, span=span, point='A point.',
                stance=stance if case else None, setting_words=settings or [r.words(span)[1]],
                fact_pattern='Something follows.' if case else None, mirrors=list(mirrors))


class Register(unittest.TestCase):
    def setUp(self):
        self.one = [row('1', 'packet-01', 'A miller sells wet flour.', stance='REJECTED'),
                    row('2', 'packet-01', 'I answer that, Oil feeds a lamp.', 'COMPARISON', ['oil']),
                    row('3', 'prose-01', 'Oil feeds a lamp.', mirrors=['2'])]
        self.two = [row('1', 'packet-01', 'A miller sells wet flour. He repays it.', settings=['flour'],
                        stance='NEITHER'),
                    row('2', 'packet-01', 'A guard sleeps. The gate falls.'),
                    row('3', 'astronomy-01', 'A boy whirls a stone. It flies off.')]
        self.lists = {'x': self.one, 'y': self.two}

    def test_form_errors(self):
        good = row('a', 'packet-01', 'A miller sells\nwet flour.')
        self.assertEqual(r.check([good], S), [])
        self.assertEqual(r.check([row('a', 'astronomy-01', 'A boy whirls a stone.')], S), [])
        for change in (dict(span='A miller sells dry flour.'), dict(span='miller sells wet flour.'),
                       dict(span='A miller sells wet'), dict(setting_words=['gate']), dict(setting_words=[]),
                       dict(kind='X'), dict(fact_pattern=None), dict(fact_pattern='The miller errs.'),
                       dict(stance=None), dict(mirrors=['a']), dict(section='packet-99'), dict(section=['x']),
                       dict(extra=1), dict(kind='COMPARISON')):
            self.assertTrue(r.check([dict(good, **change)], S), change)
        self.assertTrue(r.check([good, good], S))
        self.assertTrue(r.check([good, dict(good, id='b')], S))
        self.assertTrue(r.check([row('a', 'prose-01', 'Oil feeds a lamp.', mirrors=['zz'])], S))

    def none(self, lists, text=S):
        return [dict(ask=a['ask'], entry=None) for a in r.make_asks(lists, text)]

    def test_groups_keep_every_entry(self):
        answers = self.none(self.lists)
        g, rep = r.build(self.lists, answers, S)
        self.assertEqual(sum(len(x['members']) for x in g), 6)
        self.assertEqual([x['id'] for x in g], ['packet-01-c01', 'packet-01-c02', 'prose-01-c01',
                                                'astronomy-01-c01', 'packet-01-s01'])
        self.assertEqual((g[0]['span'], g[0]['setting_words'], g[0]['readers'], g[0]['affirmed']),
                         ('A miller sells wet flour. He repays it.', ['flour', 'miller'], ['x', 'y'], False))
        self.assertEqual(g[4]['members'][0]['part'], 'I answer that')
        self.assertTrue(all(m['fact_pattern'] for x in g if x['kind'] == 'CASE' for m in x['members']))
        self.assertEqual((g, rep), r.build({'y': self.two, 'x': self.one}, answers, S))
        # A case linked only to a comparison is still asked about, as is each reader's own entry.
        self.assertEqual([a['ask'] for a in answers], ['x:1', 'x:3', 'y:1', 'y:2'])
        self.assertEqual(rep['answered_none'], ['x:1', 'x:3', 'y:1', 'y:2'])

    def test_bridging_span_keeps_each_part(self):
        self.one[0] = row('1', 'packet-01', 'A miller sells wet flour. He repays it.')
        self.two[0] = row('1', 'packet-01', 'He repays it. I answer that, Oil feeds a lamp. A guard sleeps. The gate falls.')
        g = r.build(self.lists, self.none(self.lists), S)[0][0]
        self.assertEqual([m['part'] for m in g['members']], ['Objection 1', 'Objection 1', 'I answer that'])

    def test_partner_pass(self):
        grinder = 'A grinder sells damp flour. He gives it back.'
        answers = [dict(ask='x:1', entry=row('p1', 'prose-01', grinder)),
                   dict(ask='x:3', entry=row('p2', 'packet-01', 'I answer that, Oil feeds a lamp.', settings=['oil'])),
                   dict(ask='y:1', entry=row('p3', 'prose-01', grinder)), dict(ask='y:2', entry=None)]
        groups, rep = r.build(self.lists, answers, S)
        g = {x['id']: x for x in groups}
        self.assertEqual(g['packet-01-c01']['partners'], ['prose-01-c01'])
        self.assertEqual((g['packet-01-c02']['partners'], g['packet-01-c02']['readers']), (['prose-01-c02'], ['partner']))
        self.assertEqual(rep['answered_none'], ['y:2'])
        self.assertEqual(rep['final_cases_without_partner'], ['packet-01-c03'])
        self.assertEqual(rep['sections']['packet-01']['first_readers']['CASE'], dict(groups=2, by_both=1))
        self.assertEqual(rep['sections']['prose-01']['from_partner_only'], 1)
        for bad in (answers[:2], answers[::-1], [dict(answers[0], entry=answers[1]['entry'])] + answers[1:],
                    [dict(answers[0], entry=row('p1', 'prose-01', 'Oil feeds a lamp.', 'COMPARISON'))] + answers[1:]):
            with self.assertRaises(ValueError):
                r.build(self.lists, bad, S)

    def test_comparison_words_are_not_case_words(self):
        text = {'astronomy-01': 'A b c. D e f. G h i j k l.'}
        lists = {'x': [row('1', 'astronomy-01', 'A b c. D e f.')],
                 'y': [row('1', 'astronomy-01', 'D e f. G h i j k l.', 'COMPARISON')]}
        got = r.build(lists, [], text)[1]['sections']['astronomy-01']
        self.assertEqual((got['words'], got['case_words'], got['over_half']), (12, 6, False))
        lists['y'] = [row('1', 'astronomy-01', 'D e f. G h i j k l.')]
        self.assertTrue(r.build(lists, [], text)[1]['sections']['astronomy-01']['over_half'])

    def test_comparison_link_hides_no_case(self):
        text = {'packet-01': 'A b c. D e f.', 'prose-01': 'G h i. J k l.'}
        lists = {'x': [row('1', 'packet-01', 'A b c. D e f.'), row('2', 'packet-01', 'D e f.', 'COMPARISON'),
                       row('3', 'prose-01', 'G h i. J k l.'),
                       row('4', 'prose-01', 'J k l.', 'COMPARISON', mirrors=['2'])], 'y': []}
        self.assertEqual([a['ask'] for a in r.make_asks(lists, text)], ['x:1', 'x:3'])

    def test_two_cases_in_one_sentence(self):
        one = row('1', 'packet-01', 'A guard sleeps. The gate falls.')
        two = dict(one, id='2', fact_pattern='Another thing follows.')
        self.assertEqual(r.check([one, two], S), [])
        retold = row('3', 'prose-01', 'A watchman dozes.', mirrors=['1'])
        self.assertEqual([a['ask'] for a in r.make_asks({'x': [one, two, retold], 'y': []}, S)], ['x:2'])

    def test_fragments(self):
        text = 'He said: Stay here. Then Dr. Hall left. All done.'
        for span in ('Stay here.', 'Then Dr.', 'Hall left.'):
            with self.assertRaises(ValueError):
                r.locate(span, text)
        self.assertEqual(r.locate('Then Dr. Hall left.', text), (20, 39))

    def test_reader_folder(self):
        from exploratory.aquinas_concept.job_a_inputs import sources
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'reader'
            r.prepare(folder, BRIEF)
            sections = r.read_sections(folder)
            self.assertEqual(sorted(p.name for p in folder.iterdir()),
                             ['BRIEF.md', 'astronomy.txt', 'check.py', 'packet.txt', 'prose.txt'])
            texts, _ = sources()
            self.assertEqual(len(sections), 36)
            for name in r.TEXTS:
                for i, text in enumerate(texts[name], 1):
                    self.assertEqual(sections[f'{name}-{i:02}'], r.flat(text))
            body = r.flat(texts['astronomy'][0].split('\n\n')[1])
            (folder / 'entries.jsonl').write_bytes(r.dump([row('1', 'astronomy-01', body)]))
            done = subprocess.run([sys.executable, '-I', str(folder / 'check.py'), str(folder / 'entries.jsonl')],
                                  capture_output=True, text=True)
            self.assertEqual((done.returncode, done.stdout.strip()), (0, 'form passes: 1 lines'))

    def test_review_adds_without_changing_votes(self):
        answers = self.none(self.lists)
        before = r.build(self.lists, answers, S)[1]['sections']['packet-01']
        extra = [dict(self.one[0], id='v1', stance='AFFIRMED')]
        groups, rep = r.build(self.lists, answers, S, extra)
        self.assertEqual((groups[0]['affirmed'], groups[0]['readers']), (True, ['review', 'x', 'y']))
        self.assertEqual([m['stance'] for m in groups[0]['members']], ['AFFIRMED', 'REJECTED', 'NEITHER'])
        self.assertEqual(rep['sections']['packet-01'], before)

    def test_leftover_reply_paragraphs(self):
        rows = r.load(ROOT / 'exploratory/aquinas_concept/register_v1.jsonl')
        parts = {name: {m['part'] for g in rows if name in g['span'] for m in g['members']}
                 for name in ('Phinees', 'Judith', 'steal in order to give an alms')}
        self.assertEqual(parts, {'Phinees': {'rest of an omitted reply'}, 'Judith': {'rest of an omitted reply'},
                                 'steal in order to give an alms': {'Reply to Objection 4'}})

    def test_committed_register_rebuilds(self):
        here = ROOT / 'exploratory/aquinas_concept'
        for name, data in r.freeze(here).items():
            self.assertEqual((here / name).read_bytes(), data, name)


if __name__ == '__main__':
    unittest.main()
