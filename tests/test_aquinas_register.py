import tempfile
import unittest
from pathlib import Path

from exploratory.aquinas_concept import register as r

ROOT = Path(__file__).resolve().parents[1]
S = {'packet-01': 'Title? Objection 1: A miller sells wet flour. He repays it. I answer that, Oil feeds a lamp. A guard sleeps. The gate falls.',
     'prose-01': 'A grinder sells damp flour. He gives it back. Oil feeds a lamp.',
     'astronomy-01': 'A boy whirls a stone. It flies off.'}


def row(ident, section, span, kind='CASE', settings=None, mirrors=()):
    return dict(id=ident, section=section, kind=kind, span=span, point='A point.',
                setting_words=settings or [r.words(span)[1]],
                fact_pattern='Something follows.' if kind == 'CASE' else None, mirrors=list(mirrors))


class Register(unittest.TestCase):
    def test_form_errors(self):
        good = row('a', 'packet-01', 'A miller sells\nwet flour.')
        self.assertEqual(r.check([good], S), [])
        bad = [dict(good, span='A miller sells dry flour.'), dict(good, span='iller sells wet flour.'),
               dict(good, setting_words=['gate']), dict(good, setting_words=[]), dict(good, kind='X'),
               dict(good, fact_pattern=None), dict(good, fact_pattern='The miller errs.'),
               dict(good, mirrors=['a']), dict(good, section='packet-99'), {'id': 'a'}]
        for entry in bad:
            self.assertTrue(r.check([entry], S), entry)
        self.assertTrue(r.check([good, good], S))
        self.assertTrue(r.check([row('a', 'prose-01', 'Oil feeds a lamp.', mirrors=['zz'])], S))

    def test_merge_keeps_everything(self):
        one = [row('1', 'packet-01', 'A miller sells wet flour.'),
               row('2', 'packet-01', 'Oil feeds a lamp.', 'COMPARISON'),
               row('3', 'prose-01', 'Oil feeds a lamp.', 'CASE', mirrors=['2'])]
        two = [row('1', 'packet-01', 'A miller sells wet flour. He repays it.', settings=['flour']),
               row('2', 'packet-01', 'A guard sleeps. The gate falls.'),
               row('3', 'astronomy-01', 'A boy whirls a stone. It flies off.')]
        m = r.merge({'x': one, 'y': two}, S)
        self.assertEqual([e['id'] for e in m], ['packet-01-r01', 'packet-01-r02', 'packet-01-r03',
                                                'prose-01-r01', 'astronomy-01-r01'])
        self.assertEqual(sum(len(e['sources']) for e in m), 6)
        self.assertEqual(m[0]['span'], 'A miller sells wet flour. He repays it.')
        self.assertEqual((m[0]['setting_words'], m[0]['readers'], m[0]['part']),
                         (['flour', 'miller'], ['x', 'y'], 'Objection 1'))
        self.assertEqual((m[1]['kind'], m[1]['partners'], m[1]['part']), ('CASE', ['prose-01-r01'], 'I answer that'))
        self.assertEqual(r.report(m, S)['packet-01']['without_partner'], ['packet-01-r01', 'packet-01-r03'])
        self.assertEqual(m, r.merge({'y': two, 'x': one}, S))

    def test_reader_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'reader'
            r.prepare(folder, ROOT / 'docs/process/AQUINAS_REGISTER_READER_BRIEF.md')
            sections = r.read_sections(folder)
            self.assertEqual(len(sections), 36)
            self.assertEqual(sorted(p.name for p in folder.iterdir()),
                             ['BRIEF.md', 'astronomy.txt', 'check.py', 'packet.txt', 'prose.txt'])
            self.assertTrue(sections['packet-12'].startswith('II-II q.120 a.1.'))
            from exploratory.aquinas_concept.job_a_inputs import sources
            texts, _ = sources()
            for name in r.TEXTS:
                for i, text in enumerate(texts[name], 1):
                    self.assertEqual(sections[f'{name}-{i:02}'], r.flat(text))


if __name__ == '__main__':
    unittest.main()
