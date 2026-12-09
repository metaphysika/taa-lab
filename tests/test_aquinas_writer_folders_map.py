"""Synthetic inputs for folder boundaries, mapper compilation, and freeze custody."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from exploratory.aquinas_concept import writer_check as c
from exploratory.aquinas_concept import writer_folders as f
from exploratory.aquinas_concept import writer_freeze as z
from exploratory.aquinas_concept import writer_map as m
from exploratory.aquinas_concept.writer_rules import component, record_id, record_numbers


def fixtures():
    texts = {source: [] for source in ('packet', 'prose', 'astronomy')}
    for n in range(1, 13):
        texts['packet'].append(f'I-II q.{n} a.1. Fiction?\n\nObjection 1: Blue clouds pass.\n\nI answer that, amber stones rest beneath green leaves.')
        texts['prose'].append('Fiction?\n\nIt might seem otherwise.\n\nThe answer is this. Violet flowers grow beside the river.')
        texts['astronomy'].append('FICTION\n\nCopper bridges span the stream.')
    groups = []
    for source in texts:
        text = c.flat(texts[source][0])
        phrase = {'packet': 'amber stones rest beneath green leaves.', 'prose': 'Violet flowers grow beside the river.', 'astronomy': 'Copper bridges span the stream.'}[source]
        start = text.index(phrase)
        groups.append(dict(id=source+'-01-c01', section=source+'-01', start=start, end=start+len(phrase), span=phrase,
                           setting_words=['fiction'], partners=[('prose' if source == 'packet' else 'packet')+'-01-c01'] if source != 'astronomy' else [],
                           members=[dict(reader='reader-x', id='entry-1', span=phrase, part='I answer that' if source == 'packet' else None,
                                         fact_pattern='An artificial occasion happens.', setting_words=['fiction'])]))
    marks = [dict(id=g['id'], general=False, reason='') for g in groups if not g['section'].startswith('prose')]
    return texts, groups, marks


class WriterFoldersMap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.texts, self.groups, self.marks = fixtures()
        self.kw = dict(texts=self.texts, groups=self.groups, marks=self.marks)

    def test_brief_only_substitutions_and_source_boundary(self):
        for source, author, short, attribution in [
                ('packet', 'Thomas Aquinas', 'Aquinas', '"Aquinas, I-II q.18 a.4"'),
                ('astronomy', 'Cecil G. Dolmage', 'Dolmage', '"Dolmage, section 6, The Earth"')]:
            files = f.make_files('restatement', source=source, section=8, **self.kw)
            expected = f.lf(f.DOCS / f.BRIEFS['restatement'])
            expected = expected.replace(b'{AUTHOR}', author.encode()).replace(b'{AUTHOR_SHORT}', short.encode()).replace(b'{ATTRIBUTION}', attribution.encode())
            for old, new in f.batch_words(8).items():
                expected = expected.replace(old.encode(), new.encode())
            self.assertEqual(files['BRIEF.md'], expected)
            self.assertNotIn(b'{', files['BRIEF.md'].replace(b'{"section": ..., "text": ...}', b''))
            for line in (b'with 44 records: 33 question-and-answer records, then 11 connecting', b'| 1 to 3 | CLAIM |',
                         b'| 31 to 33 | WHOLE |', b'records 101 to 111.**', b'You may use any other section, and the same one more than once.'):
                self.assertIn(line, files['BRIEF.md'])
            self.assertEqual(set(files), {'BRIEF.md', 'source.txt', 'cases.jsonl', 'TASK.txt', 'check.py'})
            cases = [json.loads(line) for line in files['cases.jsonl'].splitlines()]
            self.assertTrue(all(case['section'].startswith(source+'-') for case in cases))
            self.assertTrue(all('general' in case and 'partners' not in case for case in cases))
            self.assertNotIn(b'holdout', b''.join(files.values()))
            if source == 'astronomy':
                self.assertNotIn(b'packet-', b''.join(files.values()))
                self.assertNotIn(b'Aquinas', b''.join(files.values()))
            task = json.loads(files['TASK.txt'])
            self.assertEqual(task['caps'], dict(qa=3, cn=0) if source == 'packet' else dict(qa=33, cn=11))

    def test_batch_size_follows_the_section(self):
        for section, records, caps, most in ((1, 66, 5, 11), (8, 44, 3, 11), (10, 99, 8, 11)):
            cfg = json.loads(f.make_files('restatement', section=section, **self.kw)['TASK.txt'])
            self.assertEqual((len(cfg['numbers']), cfg['caps'], cfg['per_form']), (records, dict(qa=caps, cn=0), caps))
            self.assertEqual((cfg['other_sections'], cfg['max_connections']), (1, most))

    def test_general_required_complete_and_prose_derived(self):
        with self.assertRaises(ValueError):
            f.marked_cases(self.groups, self.marks[:-1])
        with self.assertRaises(ValueError):
            f.marked_cases(self.groups, [dict(r, general=True, reason='') for r in self.marks])
        marked = f.marked_cases(self.groups, [dict(r, general=True, reason='Synthetic general explanation.') for r in self.marks], partners=True)
        self.assertTrue(all(g['general'] for g in marked))
        self.assertEqual(marked[1]['partners'], ['packet-01-c01'])
        groups = deepcopy(self.groups)
        groups[1]['partners'] = []
        self.assertFalse(f.marked_cases(groups, self.marks)[1]['general'])
        with patch.object(f, 'HERE', self.root):
            with self.assertRaisesRegex(ValueError, 'general_v1'):
                f.make_files('recall', texts=self.texts, groups=self.groups)

    def test_plain_folder_drops_private_metadata_and_exposes_only_permitted_fields(self):
        accepted = [dict(number=n, form='CLAIM' if n <= 100 else 'CN', question='Synthetic?', answer='Unwritten.',
                         quotes=[], told=[], case=[], private='DO NOT SHIP', arm='a', id=record_id('a',1,n), section='01', component=component(n)) for n in record_numbers(1)]
        files = f.make_files('plain', section=1, accepted=accepted, **self.kw)
        self.assertNotIn(b'DO NOT SHIP', b''.join(files.values()))
        self.assertNotIn(b'secret-name', b''.join(files.values()))
        self.assertIn('glossary.json', files)
        self.assertNotIn(b'packet-01', files['source.txt'])
        with self.assertRaises(ValueError):
            f.make_files('plain', section=1, accepted=accepted[:-1], **self.kw)

    def test_all_kind_file_allowlists_mapper_rules_and_no_overwrite(self):
        expected = {
            'worked': {'TASK.txt'}, 'principle': {'packet.txt'}, 'apply': set(), 'probe': {'packet.txt'},
            'case_map': {'packet.txt', 'prose.txt', 'entries.jsonl', 'RULES.md'},
            'recall': {'source.txt', 'cases.jsonl', 'TASK.txt'}}
        for kind, other in expected.items():
            files = f.make_files(kind, setting=1, **self.kw)
            self.assertEqual(set(files), other | {'BRIEF.md', 'check.py'})
        mapper = f.make_files('case_map', **self.kw)
        rules = mapper['RULES.md'].decode()
        self.assertTrue(rules.startswith('## 3.'))
        self.assertIn('## 4.', rules)
        self.assertNotIn('## Forecast', rules)
        self.assertEqual(len(mapper['entries.jsonl'].splitlines()), 2)
        output = self.root / 'writer'
        hashes = f.build('worked', output, setting=1, **self.kw)
        self.assertEqual(set(hashes), {p.name for p in output.iterdir()})
        self.assertTrue(all(hashlib.sha256((output / name).read_bytes()).hexdigest() == h for name, h in hashes.items()))
        with self.assertRaises(ValueError):
            f.build('worked', output, setting=1, **self.kw)
        with self.assertRaises(ValueError):
            f.build('worked', f.ROOT / 'forbidden-writer', setting=1, **self.kw)

    def maps(self):
        entries = f.entries(self.groups)
        rows = [dict(key=e['key'], incident='An artificial occasion happens.', claims=[dict(claim='An artificial claim holds.',
                  words=['amber stones rest'] if e['section'].startswith('packet') else ['Violet flowers grow'],
                  part='I answer that' if e['section'].startswith('packet') else None, tags=['U1-target'])]) for e in entries]
        sections = {source+'-01': c.flat(self.texts[source][0]) for source in ('packet', 'prose')}
        review = dict(strikes=[], settlements=[], general=self.marks)
        return rows, sections, review

    def test_map_checker_fields_order_quote_part_and_tags(self):
        rows, src, _ = self.maps()
        files = f.make_files('case_map', **self.kw)
        for name, data in files.items():
            (self.root / name).write_bytes(data)
        self.assertEqual(c.case_map(rows, self.root), [])
        for field, value in [('words', ['absent']), ('part', 'absent'), ('tags', ['bad']), ('tags', ['U3-twin']), ('claim', 'One. Two.')]:
            bad = deepcopy(rows)
            bad[0]['claims'][0][field] = value
            self.assertTrue(c.case_map(bad, self.root))
        self.assertTrue(c.case_map(rows[::-1], self.root))

    def test_compile_keeps_two_incidents_all_claims_strikes_and_offsets(self):
        rows, src, review = self.maps()
        other = deepcopy(rows)
        other[0]['incident'] = 'A different artificial description stands.'
        review['strikes'] = [dict(key=rows[0]['key'], mapper=1, target='claim', claim=1, tag=None, reason='An artificial review reason.')]
        out = m.compile_map(self.groups, src, rows, other, review)
        row = out['case_map'][0]
        self.assertEqual(len(row['surviving_incidents']), 2)
        self.assertEqual(len(row['claims']), 2)
        self.assertIsNotNone(row['claims'][0]['strike'])
        a, b = row['claims'][1]['places'][0]
        self.assertEqual(src['packet-01'][a:b], 'amber stones rest')
        self.assertEqual(row['counted_tags'], ['U1-target'])
        self.assertNotIn('span', str(out['exclusion']))
        self.assertEqual(out['exclusion'][-1]['entries'][0]['incidents'], ['An artificial occasion happens.'])
        review['strikes'].append(dict(key=rows[0]['key'], mapper=2, target='tag', claim=1, tag='U1-target', reason='Another artificial reason.'))
        out = m.compile_map(self.groups, src, rows, other, review)
        self.assertEqual(out['case_map'][0]['counted_tags'], [])

    def test_no_live_incident_requires_explicit_settlement_and_no_tag_survives_null(self):
        rows, src, review = self.maps()
        for mapper in (1, 2):
            review['strikes'].append(dict(key=rows[0]['key'], mapper=mapper, target='incident', claim=None, tag=None, reason='Artificial strike.'))
        with self.assertRaisesRegex(ValueError, 'settle every row'):
            m.compile_map(self.groups, src, rows, rows, review)
        review['settlements'] = [dict(key=rows[0]['key'], incident=None, reason='No particular occasion remains.')]
        out = m.compile_map(self.groups, src, rows, rows, review)
        self.assertEqual(out['case_map'][0]['counted_tags'], [])
        self.assertEqual(out['exclusion'][0]['entries'][0]['incidents'], ['none beyond the rule'])
        review['settlements'][0]['incident'] = 'An artificial replacement incident stands.'
        self.assertEqual(m.compile_map(self.groups, src, rows, rows, review)['case_map'][0]['counted_tags'], ['U1-target'])
        for change in [dict(general=[]), dict(strikes=review['strikes']*2), dict(settlements=[])]:
            with self.assertRaises(ValueError):
                m.compile_map(self.groups, src, rows, rows, dict(review, **change))
        with self.assertRaises(ValueError):
            m.compile_map(self.groups, src, rows[:-1], rows, review)

    def test_writers_outside_aquinas_learn_nothing_of_him(self):
        real = dict(marks=[dict(id=g['id'], general=False, reason='') for g in f.load(f.HERE / 'register_v1.jsonl')
                           if not g['section'].startswith('prose-')])
        told = ['aquinas', 'on the contrary', 'phinees', 'objection', 'scripture', 'summa', 'packet', 'prose-']
        for job in [dict(kind='restatement', source='astronomy', section=8), dict(kind='recall', source='astronomy'),
                    dict(kind='worked', setting=1), dict(kind='apply')]:
            files = f.make_files(**job, **real)
            # The manual itself and the outline's own ban list may use a listed word.
            text = ' '.join([*files, files['check.py'].decode(), files.get('TASK.txt', b'').decode()]).lower()
            if job['kind'] == 'apply':
                text = text.replace("'scripture'", '')
            self.assertEqual([w for w in told if w in text], [], job)
            self.assertNotIn(b'aquinas', b''.join(files.values()).lower())

    def test_freeze_covers_every_folder_and_sees_changes(self):
        names = set(z.jobs())
        self.assertEqual(len(names), 4 + 3 + 16 + 3*12*3)
        with self.assertRaises((OSError, ValueError)):
            with patch.object(z, 'DATA', ['absent.jsonl']):
                z.create(**self.kw)
        with patch.object(z, 'DATA', []):
            manifest = z.create(**self.kw)
            self.assertEqual(set(manifest['folders']), names)
            self.assertNotIn(z.LATER, manifest['folders']['plain-08-near-6'])
            self.assertEqual(z.differences(manifest, z.create(**self.kw)), [])
            texts = deepcopy(self.texts)
            texts['astronomy'][11] += ' Changed.'
            changed = z.differences(manifest, z.create(**dict(self.kw, texts=texts)))
            self.assertIn('folders: recall-astronomy', changed)
            self.assertNotIn('folders: recall-packet', changed)
        short = deepcopy(manifest)
        del short['folders']['worked-16']
        self.assertEqual(z.differences(short, manifest), ['folders: worked-16'])
        folder = self.root / 'writer'
        f.build('worked', folder, setting=1, **self.kw)
        self.assertEqual(z.check_folder(manifest, 'worked-01', folder), [])
        self.assertEqual(z.check_folder(manifest, 'worked-02', folder), ['TASK.txt'])
        (folder / 'extra.txt').write_text('Extra.', encoding='utf-8')
        self.assertEqual(z.check_folder(manifest, 'worked-01', folder), ['extra.txt'])


if __name__ == '__main__':
    unittest.main()
