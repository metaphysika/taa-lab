"""Source-text records (amendment 6). No tokenizer needed: word counts stand in for tokens."""
import json
import re
import unittest

from exploratory.aquinas_concept import source_records as S
from exploratory.aquinas_concept.job_a_inputs import sources
from exploratory.aquinas_concept.openbook_inputs import encode, sha
from exploratory.aquinas_concept.writer_rules import token_comparison

DATA = json.loads((S.Path(S.__file__).parent / 'source_records_v1.json').read_bytes())
TEXTS = sources()[0]
squash = lambda text: re.sub(r'\s+', '', text)


class SourceRecords(unittest.TestCase):
    def test_sentences(self):
        text = 'He says (De Civ. Dei xix, 26): "As is." Dr. W. Wilson saw it. (It was so.) Then?\n\nNew one.'
        parts = S.sentences(text)
        self.assertEqual(''.join(parts), text)
        self.assertEqual([p.strip() for p in parts],
                         ['He says (De Civ. Dei xix, 26): "As is."', 'Dr. W. Wilson saw it.', '(It was so.)', 'Then?', 'New one.'])

        self.assertEqual(len(S.sentences('In the reign of James I.\n\nSome say so.')), 2)

    def test_aims_respect_parts(self):
        # A cut at the end of the first part falls at the end of the partner's first part.
        self.assertEqual(S.mirrored_aims([10, 10, 20], [10, 30], [4, 60]), [4, 24])
        self.assertEqual(S.cut_at(['a ', 'b ', 'c '], [0, 0], lambda s: 1), [['a '], ['b '], ['c ']])
        with self.assertRaises(ValueError):
            S.cut_at(['a'], [1], lambda s: 1)

    def test_splitting_stops_when_nothing_can_be_cut(self):
        unit = dict(kind='body', user='T', parts=['One. Two.'])
        count = lambda t: len(t.split())
        self.assertEqual(len(S.split_packet([[unit]], count, lambda u, t: 1, 2)), 2)
        with self.assertRaises(ValueError):
            S.split_packet([[unit]], count, lambda u, t: 1, 3)
        with self.assertRaises(ValueError):
            S.split_packet([[unit]], count, lambda u, t: 769, 2)

    def test_retained_records(self):
        rows = DATA['records']
        self.assertEqual({arm: sha(encode(r)) for arm, r in rows.items()}, DATA['report']['records_sha256'])
        self.assertEqual({arm: len(r) for arm, r in rows.items()}, dict(a=144, b=144, b2=144))
        self.assertEqual(len({tuple(r['section'] for r in rs) for rs in rows.values()}), 1)
        for arm, source in S.ARMS.items():
            for n, text in enumerate(TEXTS[source], 1):
                own = [r for r in rows[arm] if r['section'] == f'{n:02}']
                scored = squash(''.join(r['assistant'] for r in own))
                if source == 'astronomy':
                    self.assertTrue(squash(text).endswith(scored))
                    body = text.split('\n\n', 1)[1]
                    for r in own:  # the user turn is the title and the passage just before the scored text
                        passage = r['user'].split('\n\n', 1)[1:]
                        self.assertIn(squash(''.join(passage) + r['assistant']), squash(body))
                else:  # every word that is not a title or an opposing view is scored exactly once
                    units = S.units(source, text)
                    self.assertEqual(scored, squash(''.join(p for u in units for p in u['parts'])))
                    start = 'Onthecontrary,' if source == 'packet' else 'Ontheothersidestandsthis'
                    self.assertEqual(scored, squash(text)[squash(text).index(start):])
                    self.assertTrue({r['user'] for r in own} <= {u['user'] for u in units})

    def test_no_opposing_view_is_scored(self):
        for arm, pattern in (('a', r'(^|\n)Objection \d'), ('b2', r'(^|\n)(It might seem|The (first|second|third|fourth|fifth) is this\. )')):
            for r in DATA['records'][arm]:
                self.assertIsNone(re.search(pattern, r['assistant']), r['id'])

    def test_named_matches_are_used(self):
        for number, opening in S.MATCHES.items():
            self.assertTrue(DATA['records']['b2'][number - 1]['assistant'].startswith(opening), number)

    def test_limits(self):
        table, errors = token_comparison(DATA['tokens'])
        self.assertEqual(table, DATA['report']['table'])
        self.assertEqual(set(errors), set(DATA['report']['printed_only']))
        self.assertTrue(set(errors) <= S.PRINTED_ONLY)
        self.assertEqual(DATA['report']['errors'], [])


if __name__ == '__main__':
    unittest.main()
