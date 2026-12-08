"""Map review regressions. All entries and evidence are artificial."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from exploratory.aquinas_concept import writer_check as c
from exploratory.aquinas_concept import writer_folders as f
from exploratory.aquinas_concept import writer_map as m
from tests.test_aquinas_writer_folders_map import fixtures


class MapReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.texts, self.groups, self.marks = fixtures()
        files = f.make_files('case_map', texts=self.texts, groups=self.groups, marks=self.marks)
        for name, data in files.items():
            (self.folder / name).write_bytes(data)
        self.rows = [dict(key=e['key'], incident='An artificial occasion happens.', claims=[dict(
            claim='An artificial claim holds.', words=['amber stones rest'] if e['section'].startswith('packet') else ['Violet flowers grow'],
            part='I answer that' if e['section'].startswith('packet') else None, tags=['U3-twin', 'U4-twin'])]) for e in f.entries(self.groups)]
        self.src = {s+'-01': c.flat(self.texts[s][0]) for s in ('packet', 'prose')}
        self.review = dict(strikes=[], settlements=[], general=self.marks)
        self.assertEqual(self.cli(self.rows), (0, '\nform passes: 2 records; reader checks still required\n'))
        self.assertEqual(m.compile_map(self.groups, self.src, self.rows, self.rows, self.review)['case_map'][0]['counted_tags'], ['U3-twin', 'U4-twin'])

    def test_map_folder_bytes_stay_fixed_after_map_review(self):
        import hashlib
        expected = {'BRIEF.md': '2ce481b2c9575bcb839866e3172f90f79e5a488cdd73d037f31efc039f49b087', 'check.py': '889f63c2914564e1ee8cca9d7aaa29ce03debbc942faf73eebeec2a94db216c8', 'packet.txt': 'a127e3a9bcf6c050ff207b7b30d70d4600eec515c4539e175fe51ea2eaee3c91', 'prose.txt': '714e6c54bb99205be897b6059b95431201972c62d6550e32c0b4fd053ae4498b', 'entries.jsonl': '664c596bc5d25f583e78640bf89f0240a49478a959bd48ef5e8747b0cc1b925f', 'RULES.md': 'c6a959e451b68da2b5f1971aa872a9170e6789122f9a23670ae022b2c2bde24f'}
        self.assertEqual({n: hashlib.sha256(v).hexdigest() for n, v in f.make_files('case_map').items()}, expected)

    def cli(self, rows):
        (self.folder/'map.jsonl').write_text('\n'.join(json.dumps(r) for r in rows),encoding='utf-8')
        result = subprocess.run([sys.executable, '-I', str(self.folder/'check.py'), 'map.jsonl'],cwd=self.folder,capture_output=True,text=True)
        self.assertEqual(result.stderr, '')
        return result.returncode, result.stdout

    def compile(self, rows=None, review=None):
        return m.compile_map(self.groups, self.src, self.rows if rows is None else rows, self.rows if rows is None else rows,
                             self.review if review is None else review)

    def test_01_mapper_and_reviewer_require_null_no_incident(self):
        for text in ('none beyond the rule', 'None Beyond The Rule.', 'NONE BEYOND THE RULE'):
            rows = deepcopy(self.rows)
            rows[0]['incident'] = text
            self.assertEqual(self.cli(rows), (1, 'record 1: use null for no incident\n'))
            with self.assertRaisesRegex(ValueError, 'use null for no incident'):
                self.compile(rows)
            rows[0]['incident'] = None
            review = dict(self.review, settlements=[dict(key=rows[0]['key'], incident=text, reason='Artificial reason.')])
            with self.assertRaisesRegex(ValueError, 'use null for no incident'):
                self.compile(rows, review)
        review['settlements'][0]['incident'] = None
        out = self.compile(rows, review)
        self.assertEqual(out['case_map'][0]['counted_tags'], [])
        self.assertEqual(out['exclusion'][0]['entries'][0]['incidents'], ['none beyond the rule'])
        with self.assertRaisesRegex(ValueError, 'settle every row'):
            self.compile(rows)

    def test_02_review_cannot_split_twin_tags_on_a_claim(self):
        strike = dict(key=self.rows[0]['key'], mapper=1, target='tag', claim=1, tag='U3-twin', reason='Artificial reason.')
        review = dict(self.review, strikes=[strike])
        # A second mapper's intact claim cannot conceal the split first claim.
        with self.assertRaisesRegex(ValueError, 'review must keep or strike U3-twin and U4-twin together on each claim'):
            self.compile(review=review)
        review['strikes'].append(dict(strike,tag='U4-twin',reason='Matching artificial reason.'))
        out = self.compile(review=review)['case_map'][0]
        self.assertEqual([t['tag'] for t in out['claims'][0]['tags']], ['U3-twin','U4-twin'])
        self.assertEqual([t['strike'] for t in out['claims'][0]['tags']], ['Artificial reason.','Matching artificial reason.'])

    def test_16_mapper_evidence_requires_whole_words(self):
        for text in ('amber stones res', 'mber stones rest'):
            rows = deepcopy(self.rows)
            rows[0]['claims'][0]['words'] = [text]
            self.assertEqual(self.cli(rows), (1, 'record 1: exact words must start and end at whole-word boundaries\n'))
            with self.assertRaisesRegex(ValueError, 'whole-word boundaries'):
                self.compile(rows)
        self.assertEqual(c.unique_place('green leaves.',self.src['packet-01']), [self.src['packet-01'].index('green'),len(self.src['packet-01'])])
        for phrase, source in [('red','red-green'), ('s','red\'s'), ('green','red-green')]:
            with self.assertRaisesRegex(ValueError, 'whole-word boundaries'):
                c.unique_place(phrase,source)

    def test_21_strike_coordinates_are_exact_positive_integers(self):
        strike = dict(key=self.rows[0]['key'], mapper=1, target='claim', claim=1, tag=None, reason='Artificial reason.')
        self.compile(review=dict(self.review,strikes=[strike]))
        for change, message in [(dict(mapper=True),'strike needs a known mapper'),(dict(claim=True),'positive integer'),
                                (dict(mapper=1.0),'strike needs a known mapper'),(dict(claim=1.0),'positive integer'),
                                (dict(claim=0),'positive integer'),(dict(claim=-1),'positive integer')]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError,message):
                self.compile(review=dict(self.review,strikes=[dict(strike,**change)]))


if __name__ == '__main__':
    unittest.main()
