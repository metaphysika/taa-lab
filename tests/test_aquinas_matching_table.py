"""The matching table of design 8.1, on made-up records. Nothing here is study material."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from exploratory.aquinas_concept import calibration as C
from exploratory.aquinas_concept import matching_table as M
from exploratory.aquinas_concept import writer_rules as R
from exploratory.aquinas_concept.register import dump
from tests.test_aquinas_calibration import batch
from tests.test_aquinas_writer_fixtures import worked_rows


def count(text):
    return len(text.split())


def measure(row):
    user, answer = count(row['user']), count(row['assistant'])
    return dict(total=user + answer + 8, scored=answer + 1, user=user)


def tokens(total=100, scored=50, n=20):
    return [dict(total=total, scored=scored, user=10) for _ in range(n)]


class MatchingTable(unittest.TestCase):
    def setUp(self):
        self.rows = {arm: [r for s in R.QA for r in batch(arm, s)] for arm in R.ARMS}
        ids = [(s, n) for s in range(1, 17) for n in range(1, 57)]
        raw = worked_rows(range(1, 17))
        self.assertEqual([r['id'] for r in raw], [R.worked_id(*i) for i in ids])
        letters = R.worked_letters(raw)
        self.shared = [dict(R.worked_turns(r, letters[r['id']]), id=r['id'], half=r['half'], action=r['right']) for r in raw]
        self.sources = {arm: [dict(user='u ' * 9, assistant='s ' * 20)] * 144 for arm in R.ARMS}

    def report(self, rows=None, found=None):
        with mock.patch.object(M, 'links', lambda rows, jobs: found or {arm: [] for arm in R.ARMS}):
            return M.report(rows or self.rows, self.shared, self.sources, measure, count)

    def test_equal_arms_pass_and_the_draw_leaves_960(self):
        out = self.report()
        self.assertEqual((out['before_draw']['fails'], out['after_draw']['fails'], out['sections']['over']), ([], [], {}))
        self.assertEqual({len(v) for v in out['draw']['held'].values()}, {96})
        self.assertEqual({arm: t['qa']['records'] for arm, t in out['after_draw']['table'].items()}, dict(a=960, b=960, b2=960))
        self.assertEqual({p: c['records'] for p, c in out['after_draw']['table']['a'].items()}, dict(source=144, worked=896, qa=960))
        self.assertEqual(out['worked']['letters'], dict(A=224, B=224, C=224, D=224))
        self.assertIn('RIVAL EXPLANATION FOR A NULL RESULT: too little text', out['rival'])

    def test_a_label_gap_is_found_and_told_apart(self):
        """The same answers, but (a) also carries a citation of four words."""
        label = 'Author, book two, ten'
        rows = dict(self.rows, a=[dict(r, answer=label + ' ' + r['answer'], labels=[label]) for r in self.rows['a']])
        out = self.report(rows)
        self.assertIn('a/b/qa: scored differs by more than 3% of smaller', out['after_draw']['fails'])
        self.assertNotIn('b/b2/qa: scored differs by more than 3% of smaller', out['after_draw']['fails'])
        self.assertEqual(out['scored_parts']['gaps_without_label'], {'a/b': 0, 'a/b2': 0, 'b/b2': 0})
        self.assertEqual(len(out['sections']['over']), 24)
        self.assertEqual(out['scored_parts']['arms']['a']['label'], 4 * 1056)

    def test_linked_records_are_never_held_out(self):
        first = self.report()['draw']['held']['a'][0]
        other = next(r['id'] for r in self.rows['a'] if r['id'] != first)
        held = self.report(found=dict(a=[(first, other)], b=[], b2=[]))['draw']['held']
        self.assertNotIn(first, held['a'])
        self.assertNotIn(first.replace('a-', 'b2-', 1), held['b2'])

    def test_only_amendment_6_gaps_are_printed_only(self):
        same = dict(source=tokens(), qa=tokens())
        out = M.compare(dict(a=same, b=same, b2=dict(source=tokens(scored=40), qa=tokens())))
        self.assertEqual(out['printed_only'], ['a/b2/source: scored differs by more than 3% of smaller', 'b/b2/source: scored differs by more than 3% of smaller'])
        self.assertEqual(out['fails'], ['a/b2/whole arm: scored differs by more than 3% of smaller', 'b/b2/whole arm: scored differs by more than 3% of smaller'])

    def test_a_case_cap_broken_after_the_draw_is_listed(self):
        rows = dict(self.rows, a=[dict(r, counts=r['section'] == '01' and r['number'] <= 8) for r in self.rows['a']])
        self.assertEqual(M.case_uses(rows), {'a-01': dict(used=8, cap=7)})

    def test_wrong_files_are_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            for arm in R.ARMS:
                for s in R.QA:
                    C.put(work / 'accepted' / f'{arm}-{s:02}.jsonl', dump(batch(arm, s)))
            self.assertEqual(len(M.texts(work)[0]['b']), 1056)
            C.put(work / 'accepted' / 'b-02.jsonl', dump(batch('b', 2)[1:]))
            with self.assertRaisesRegex(ValueError, 'b-02.jsonl: wrong records'):
                M.texts(work)
            C.put(work / 'w01' / 'records.jsonl', dump(worked_rows()))
            with self.assertRaisesRegex(ValueError, 'not the one that passed'):
                M.worked(work, work / 'w01')


if __name__ == '__main__':
    unittest.main()
