"""Blocks of five: the answers alone must say nothing about the key."""
from collections import Counter
import unittest

from exploratory.aquinas_concept import job_b_blocks as B


def made():
    rows = []
    for n in range(1, 121):
        size = 8 + n % 5
        rows.append(dict(number=n, section=f'packet-{(n - 1) // 10 + 1:02d}', question=f'question {n}', answer=' '.join([f'w{n}'] + ['x'] * size), words='w', case=[]))
    return rows


class Blocks(unittest.TestCase):
    def test_each_answer_is_right_once_wrong_three_times_and_left_out_once(self):
        rows = B.build(made(), 'packet')
        self.assertEqual(len(rows), 120)
        for i in range(0, 120, 5):
            block = rows[i:i + 5]
            self.assertEqual(Counter(r['right'] for r in block), Counter({r['right']: 1 for r in block}))
            self.assertEqual(set(Counter(w for r in block for w in r['wrong']).values()), {3})
            self.assertTrue(all(r['right'] not in r['wrong'] and len(set(r['wrong'])) == 3 for r in block))

    def test_length_ranks_are_balanced_and_the_build_repeats(self):
        rows = B.build(made(), 'packet')
        ranks = Counter(map(B.rank, rows))
        self.assertTrue(all(24 <= ranks[k] <= 36 for k in range(4)))
        self.assertEqual(rows, B.build(made(), 'packet'))

    def test_a_turned_block_leaves_out_the_named_answer_and_nothing_else_moves(self):
        blocks = made()
        before = B.build(blocks, 'packet')
        after = B.turn(before, blocks, {64: 62})
        self.assertNotIn(blocks[61]['answer'], after[63]['wrong'])
        self.assertEqual(before[:60] + before[65:], after[:60] + after[65:])
        self.assertEqual(set(Counter(w for r in after[60:65] for w in r['wrong']).values()), {3})

    def test_stems_leave_out_the_label_and_common_words(self):
        self.assertEqual(B.stems('In Dolmage, section 7, The Moon, why does lunar dust scatter?', 'Dolmage, section 7, The Moon'), {'lunar', 'dust', 'scatt'})

    def test_frames_reports_a_word_that_stands_on_one_side_only(self):
        row = dict(number=1, rejected='the worth of a choice is settled by its result and nothing more', held='although the worth of a choice is settled by its plan and nothing more')
        old, B.C.probe = B.C.probe, lambda rows, folder: []
        try:
            found = B.frames([row], None)
            row['held'] = 'something quite different stands here instead of that'
            self.assertTrue(any('60%' in e for e in B.frames([row], None)))
        finally:
            B.C.probe = old
        self.assertEqual(len(found), 1)
        self.assertIn('although', found[0])


if __name__ == '__main__':
    unittest.main()
