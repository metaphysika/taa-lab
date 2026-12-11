"""Amendment 14: how recall replies are read after Job B, and when an adapter may be said to show content."""
import json
from pathlib import Path
import unittest

from exploratory.aquinas_concept import job_b_inputs as I
from exploratory.aquinas_concept import job_b_score as B

RESULTS = Path(__file__).resolve().parent.parent / 'results'
RUN = RESULTS / '2026-12-10 v0.24.162 gemma3-12b-none r1 aquinas-job-b 6f79e727'


def known(right, invalid=0):
    """An adapter that knows `right` questions, and `invalid` more if its invalid replies count as right."""
    return dict(known_invalid_wrong=list(range(right)), known_invalid_right=list(range(right + invalid)))


class Reading(unittest.TestCase):
    def test_one_bracketed_letter_is_read_and_nothing_looser(self):
        for text in ('FINAL: B', 'FINAL: (B)', '**FINAL: (B)**', 'so\nFINAL: (B).'):
            self.assertEqual(B.parse_bracketed(text), 'B', text)
        for text in ('FINAL: [B]', 'FINAL: ((B))', 'FINAL: (B', 'FINAL: B)', 'FINAL: ( B )', 'FINAL: (b)', 'FINAL: (E)', 'FINAL: (A) (B)',
                     'FINAL: (AB)', 'FINAL: (B) because', '(B)', 'FINAL: (B)\nmore', ''):
            self.assertIsNone(B.parse_bracketed(text), text)

    def test_first_reading_is_unchanged_and_unfinished_replies_stay_invalid(self):
        bracketed = dict(raw='FINAL: (B)', generated_tokens=6, eos=True)
        self.assertIsNone(B.read(bracketed, 'recall'))
        self.assertEqual(B.read(bracketed, 'recall-amended'), 'B')
        self.assertIsNone(B.read(dict(bracketed, eos=False), 'recall-amended'))


class JobB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads((RUN / 'raw.json').read_bytes())
        cls.items = I.read_items(RESULTS / '2026-12-10 v0.24.162 aquinas-job-b-items/items')
        cls.replies = {r['id']: r for r in cls.raw['rows'] if r['kind'] == 'reply'}

    def test_official_result_still_comes_out(self):
        inputs = json.loads((Path(I.__file__).parent / 'job_b_inputs_v1.json').read_bytes())
        out = I.score(inputs, self.items, self.raw, self.raw['binding_sha256'])
        self.assertEqual(json.loads(json.dumps(out)), json.loads((RUN / 'summary.json').read_bytes()))
        self.assertFalse(out['recall_usable']['usable'])
        self.assertEqual({arm: len(r['known_invalid_right']) for arm, r in out['recall'].items()}, B.BASE_KNOWN)

    def test_recall_is_usable_under_the_amended_reading(self):
        base = {arm: B.recall(self.items['recall'][s], s, self.replies, 'recall-amended') for arm, s in B.SOURCES.items()}
        self.assertTrue(B.recall_usable(base)['usable'])
        self.assertEqual({arm: (len(r['known_invalid_right']), r['invalid']) for arm, r in base.items()}, dict(a=(42, 0), b=(54, 0), b2=(43, 0)))


class Shown(unittest.TestCase):
    def test_lines(self):
        for arm, line in dict(a=73, b=81, b2=70).items():
            controls = {c: known(40) for c in B.UNTAUGHT[arm]}
            self.assertTrue(B.recall_shown(arm, known(line), controls)['shown'])
            self.assertFalse(B.recall_shown(arm, known(line - 1, invalid=30), controls)['shown'])

    def test_controls_bind(self):
        shown = lambda taught, control: B.recall_shown('a', known(taught), dict(b=control))['shown']
        self.assertTrue(shown(80, known(68)))
        self.assertFalse(shown(80, known(69)))
        self.assertFalse(shown(110, known(73)))
        self.assertFalse(shown(110, known(60, invalid=13)))  # a control's invalid replies count as right
        self.assertFalse(shown(110, None))

    def test_both_aquinas_arms_control_astronomy(self):
        self.assertFalse(B.recall_shown('b', known(100), dict(a=known(40), b2=known(90)))['shown'])
        with self.assertRaises(ValueError):
            B.recall_shown('b', known(100), dict(a=known(40)))


if __name__ == '__main__':
    unittest.main()
