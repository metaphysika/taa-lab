"""The committed items, inputs, and note of Job B hang together, and the offline scorer reads a whole made-up job."""
import json
from pathlib import Path
import unittest

from exploratory.aquinas_concept import job_b_inputs as I
from exploratory.aquinas_concept import job_b_run as J
from exploratory.aquinas_concept.openbook_inputs import sha

REPO = Path(__file__).resolve().parent.parent
ITEMS = REPO / 'results/2026-12-10 v0.24.162 aquinas-job-b-items/items'


class Final(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (REPO / J.INPUT).read_bytes()
        cls.inputs, cls.items = json.loads(cls.data), I.read_items(ITEMS)

    def raw(self, say):
        rows = [dict(kind='surprise', id=h['id'], positions=(p := sorted(h['scored'] + h['labels'] + h['quoted'])), log_probabilities=[-1.0] * len(p))
                for h in self.inputs['held']]
        rows += [dict(kind='reply', id=p['id'], raw=say(p), generated_tokens=5, eos=True) for p in self.inputs['prompts']]
        return dict(binding_sha256='b', status='complete', rows=rows)

    def test_items_inputs_and_note_agree(self):
        self.assertEqual(self.inputs['items_sha256'], I.item_hashes(ITEMS))
        self.assertIn(sha(self.data), (REPO / J.NOTE).read_text(encoding='utf-8'))
        J.validate_inputs(self.inputs)

    def test_a_whole_job_is_scored(self):
        say = lambda p: 'FINAL: (B)' if p['id'] == 'recall-prose-1-0' else 'nonsense' if p['id'] == 'recall-prose-1-1' else 'FINAL: A' if p['kind'] == 'recall' else 'FINAL: YES'
        out = I.score(self.inputs, self.items, self.raw(say), 'b')
        self.assertEqual(out['entry_checks'], ['recall', 'surprise'])
        self.assertEqual(out['invalid_replies_printed_only'], {'recall-prose': dict(invalid=2, loosely_readable=1)})
        self.assertEqual({len(v['known_invalid_wrong']) for v in out['recall'].values()}, {0})
        self.assertEqual({round(v['without_labels'], 9) for v in out['surprise_means'].values()}, {1.0})

    def test_another_run_or_a_missing_or_strange_row_is_refused(self):
        raw = self.raw(lambda p: 'FINAL: A')
        with self.assertRaisesRegex(ValueError, 'another run'):
            I.score(self.inputs, self.items, raw, 'c')
        for rows in (raw['rows'][1:], raw['rows'][:-1], [dict(raw['rows'][0], id='x')] + raw['rows'][1:]):
            with self.assertRaisesRegex(ValueError, 'do not match'):
                I.score(self.inputs, self.items, dict(raw, rows=rows), 'b')


if __name__ == '__main__':
    unittest.main()
