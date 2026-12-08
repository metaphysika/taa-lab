"""The committed manual excerpts match their manifest and the rules of amendment 2. Offline; no book download."""
import hashlib
import json
import unittest

from exploratory.aquinas_concept import manual_excerpts as m


class ManualExcerpts(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((m.HERE / 'manual_excerpts_v1_manifest.json').read_text(encoding='utf-8'))

    def test_three_books_match_the_code(self):
        self.assertEqual(set(self.manifest['books']), set(m.BOOKS))
        for name, book in self.manifest['books'].items():
            self.assertEqual(book['source_sha256'], m.BOOKS[name]['sha256'])
            self.assertLess(book['year'], 1930)

    def test_excerpts_follow_the_rules(self):
        articles = m.article_lengths()
        self.assertEqual(len(articles), 12)
        for name, book in self.manifest['books'].items():
            data = (m.HERE / book['excerpt']).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), book['excerpt_sha256'])
            parts = data.decode('utf-8').rstrip('\n').split('\n\n---\n\n')
            self.assertEqual(len(parts), 12)
            seen = set()
            for part, (ref, length), row in zip(parts, articles, book['sections']):
                title, *paras = part.split('\n\n')
                self.assertEqual((row['article'], row['title'], row['words']), (ref, title, m.words(part)))
                self.assertNotIn(row['chapter'], m.BOOKS[name].get('leave_out', []))
                target = length * m.BOOKS[name]['scale']
                self.assertLessEqual(abs(m.words(part) - target), m.TOLERANCE * target + 1)
                self.assertIsNone(m.BAD_START.match(paras[0]))
                for para in paras:
                    self.assertIsNone(m.SCREEN.search(para))
                    self.assertIsNone(m.PICTURE.search(para))
                    self.assertNotIn(para, seen)
                    seen.add(para)

    def test_screen_covers_the_faults_found_in_review(self):
        for text in ('The retail jeweler must judge what his customers will buy.', 'The detective examines the scene.',
                     'They rushed from their houses in panic.', 'It was announced from the Harvard Observatory.'):
            self.assertIsNotNone(m.SCREEN.search(text))
        self.assertIsNotNone(m.PICTURE.search('The lever, D, rests on the pin.'))
        self.assertIsNone(m.PICTURE.search('A river is older than its valley, and I have seen both.'))
        for text in ('From the above it will be noticed that steel expands.', 'Planets would then all have similar motions.',
                     'Secondly, light may be lost.', 'The bases of these mountains are old.', 'Following up the idea alluded to, ice may cover it.'):
            self.assertIsNotNone(m.BAD_START.match(text))

    def test_chapter_references_are_not_usable(self):
        text = 'The moon was described at length ' + 'in plain words ' * 10 + 'in Chapter XVI. and again here.'
        self.assertFalse(m.usable(text))
        self.assertTrue(m.usable(text.replace('in Chapter XVI. and again', 'once more')))

    def test_article_lengths_leave_out_the_omission_notes(self):
        self.assertEqual(sum(n for _, n in m.article_lengths()), 8684)

    def test_cut_ends_at_a_sentence_or_refuses(self):
        run = ['One two three four five. Six seven eight nine ten. Eleven twelve thirteen.']
        self.assertEqual(m.cut(run, 10), ['One two three four five. Six seven eight nine ten.'])
        self.assertIsNone(m.cut(run, 8))
        self.assertIsNone(m.cut(run, 40))


if __name__ == '__main__':
    unittest.main()
