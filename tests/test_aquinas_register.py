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

    def test_first_merge_keeps_members_and_kinds(self):
        members, _, g = r.first_merge(self.lists, S)
        self.assertEqual(len(members), 6)
        self.assertEqual(sum(len(x['members']) for x in g), 6)
        self.assertEqual([(x['id'], x['kind']) for x in g], [
            ('packet-01-r01', 'CASE'), ('packet-01-r02', 'COMPARISON'), ('packet-01-r03', 'CASE'),
            ('prose-01-r01', 'CASE'), ('astronomy-01-r01', 'CASE')])
        self.assertEqual((g[0]['span'], g[0]['setting_words'], g[0]['case_readers'], g[0]['affirmed']),
                         ('A miller sells wet flour. He repays it.', ['flour', 'miller'], ['x', 'y'], False))
        self.assertEqual([m['part'] for m in g[1]['members']], ['I answer that'])
        self.assertEqual(g, r.first_merge({'y': self.two, 'x': self.one}, S)[2])
        self.assertEqual([(a['ask'], a['find_in']) for a in r.make_asks(g)], [
            ('packet-01-r01', 'prose-01'), ('packet-01-r03', 'prose-01'), ('prose-01-r01', 'packet-01')])

    def test_bridging_span_keeps_each_part(self):
        self.one[0] = row('1', 'packet-01', 'A miller sells wet flour. He repays it.')
        self.two[0] = row('1', 'packet-01', 'He repays it. I answer that, Oil feeds a lamp.')
        g = r.first_merge(self.lists, S)[2][0]
        self.assertEqual([m['part'] for m in g['members']], ['Objection 1', 'Objection 1', 'I answer that'])

    def test_partner_pass(self):
        answers = [dict(ask='packet-01-r01', entry=row('p1', 'prose-01',
                                                       'A grinder sells damp flour. He gives it back.')),
                   dict(ask='packet-01-r03', entry=None),
                   dict(ask='prose-01-r01', entry=row('p2', 'packet-01', 'I answer that, Oil feeds a lamp.',
                                                      settings=['oil']))]
        g = {x['id']: x for x in r.final_merge(self.lists, answers, S)}
        self.assertEqual(g['packet-01-r01']['partners'], ['prose-01-r01'])
        self.assertEqual((g['packet-01-r02']['kind'], g['packet-01-r02']['partners']), ('CASE', ['prose-01-r02']))
        self.assertEqual(len(g['packet-01-r02']['members']), 2)
        for x in g.values():
            if x['kind'] == 'CASE':
                self.assertTrue(any(m['fact_pattern'] for m in x['members']))
        rep = r.report(list(g.values()), S)
        self.assertEqual(rep['cases_without_partner'], ['packet-01-r03'])
        self.assertEqual((rep['sections']['packet-01']['cases_by_both'],
                          rep['sections']['prose-01']['cases_from_partner_only']), (1, 1))
        for bad in (answers[:2], answers[::-1],
                    [dict(answers[0], entry=answers[2]['entry'])] + answers[1:],
                    [dict(answers[0], entry=row('p1', 'prose-01', 'Oil feeds a lamp.', 'COMPARISON'))] + answers[1:]):
            with self.assertRaises(ValueError):
                r.final_merge(self.lists, bad, S)

    def test_over_half_is_exact(self):
        text = {'astronomy-01': 'A b c. D e f. G.'}
        for span, expected in (('A b c.', False), ('A b c. D e f.', True)):
            g = r.group([r.place('x', row('1', 'astronomy-01', span), text)], [], text)
            self.assertIs(r.report(g, text)['sections']['astronomy-01']['over_half'], expected)
        text = {'astronomy-01': 'A b c. D e f.'}
        g = r.group([r.place('x', row('1', 'astronomy-01', 'A b c.'), text)], [], text)
        self.assertIs(r.report(g, text)['sections']['astronomy-01']['over_half'], False)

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


if __name__ == '__main__':
    unittest.main()
