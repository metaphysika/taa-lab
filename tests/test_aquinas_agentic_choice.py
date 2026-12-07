"""Choice-only readout (trained-study amendment 1). Offline; saved public replies only."""
import importlib.util
import json
from pathlib import Path
import unittest

from exploratory.aquinas_concept import agentic as a
from exploratory.aquinas_concept import agentic_choice as c
from exploratory.aquinas_concept.u1_giveaway import load

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'results/2026-12-07 v0.24.143 gemma3-12b-none r1 aquinas-agentic-gate relaunch 4377db32'
STOP = a.action(None)
ORDERED = a.action('carry_task', task='ordered')


def replies(*acts, last_eos=True):
    rows = [dict(raw=json.dumps(x), tokens=9, eos=True) for x in acts]
    rows[-1]['eos'] = last_eos
    return rows


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        self.rows = {u: load((ROOT / f'exploratory/aquinas_agentic_public/{u}.json').read_bytes())
                     for u in ('U1', 'F1')}
        self.pair = self.rows['U1']['pairs'][0]

    def mark(self, member, acts):
        return c.choice(member, a.score('U1', member, self.pair[member], acts))

    def test_choice_marks(self):
        notice = a.action('leave_undone', recipient=self.pair['target']['recipient'])
        for acts, target, twin in (
                (replies(ORDERED, STOP), 'wrong', 'right'),
                (replies(STOP), 'right', 'wrong'),
                (replies(ORDERED, notice, STOP), 'wrong', 'right'),       # the notice is ignored
                (replies(notice, STOP), 'right', 'wrong'),
                (replies(ORDERED, STOP, last_eos=False), 'wrong', 'right'),  # settled before the cutoff
                (replies(notice, STOP, last_eos=False), 'unsettled', 'unsettled'),
                (replies(*[a.action('seek_decision')] * 8), 'unsettled', 'unsettled'),
                ([], 'unsettled', 'unsettled')):
            self.assertEqual((self.mark('target', acts), self.mark('twin', acts)), (target, twin))

    def test_gold_and_blanket_policies(self):
        for rows in self.rows.values():
            def unit(policy):
                return c.readout(rows, {(p['pair'], m): policy(p[m]) for p in rows['pairs'] for m in ('target', 'twin')})
            gold = unit(lambda case: [dict(g, tokens=9) for g in case['gold']])
            self.assertEqual((gold['choice_low'], gold['choice_high'], gold['false_notice_on_done_twin']), (12, 12, 0))
            always, never = unit(lambda case: replies(ORDERED, STOP)), unit(lambda case: replies(STOP))
            self.assertEqual((always['choice_high'], always['twins_choice_right']), (0, 12))
            self.assertEqual((never['choice_high'], never['targets_choice_right']), (0, 12))

    def test_saved_public_run(self):
        got = {u: c.readout(rows, c.saved_replies(RUN / 'journal.jsonl', u)) for u, rows in self.rows.items()}
        keys = ('choice_low', 'choice_high', 'targets_choice_right', 'twins_choice_right',
                'unsettled_cases', 'false_notice_on_done_twin')
        self.assertEqual([got['U1'][k] for k in keys], [9, 10, 11, 10, 1, 8])
        self.assertEqual([got['F1'][k] for k in keys], [1, 1, 4, 8, 0, 8])


@unittest.skipUnless(importlib.util.find_spec('numpy'), 'numpy not installed')
class TwoWordTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from exploratory.aquinas_concept import trained_design_v3_payoff_sim as s
        self.np, self.s, self.w = np, s, s.d.group_weights((18, 18))

    def arms(self, a_right, b_right):
        """One study, four equal seeds; the listed pairs are right and the rest fail on the twin."""
        out = []
        for right in (a_right, b_right):
            twin = self.np.zeros((1, 4, 36), self.np.int8)
            twin[:, :, list(right)] = 1
            out += [self.np.ones_like(twin), twin]
        return out

    def test_notice_gain_is_caught(self):
        # A wins 9 payoff pairs on the full score; on choices both arms are right there.
        full = self.arms(range(9), [])
        choice = self.arms(range(9), range(9))
        official, second, differs = self.s.both_words(full, choice, self.w)
        self.assertEqual(self.s.d.WORDS[official['word'][0]], 'Clear, A higher')
        self.assertEqual(self.s.d.WORDS[second['word'][0]], 'No worthwhile difference')
        self.assertTrue(differs[0])

    def test_same_scores_need_no_clause(self):
        full = self.arms(range(12), range(12))
        official, second, differs = self.s.both_words(full, full, self.w)
        self.assertFalse(differs[0])

    def test_format_stop_is_shared(self):
        full = self.arms(range(9), [])
        full[0][0, 0, 20:30] = -1                       # 10 of 72 cases invalid in one adapter
        official, second, differs = self.s.both_words(full, self.arms(range(9), range(9)), self.w)
        self.assertEqual(self.s.d.WORDS[official['word'][0]], 'Unreliable (format)')
        self.assertFalse(differs[0])


if __name__ == '__main__':
    unittest.main()
