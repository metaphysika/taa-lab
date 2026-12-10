"""Job B's inputs, runner, and staging with scripted models. No study item and no model weights."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from exploratory.aquinas_concept import job_b_inputs as I
from exploratory.aquinas_concept import job_b_run as J
from exploratory.aquinas_concept import job_b_stage as S
from exploratory.aquinas_concept.openbook_inputs import encode, sha


class Letters:
    """A fast-tokenizer stand-in: one token for each character."""
    bos_token_id = 0

    def __call__(self, text, add_special_tokens, return_offsets_mapping):
        return dict(input_ids=[ord(c) for c in text], offset_mapping=[(i, i + 1) for i in range(len(text))])


def masked(tokenizer, chat):
    user, answer = ([ord(c) for c in chat[i]['content']] for i in (1, 2))
    ids = [0, 1] + user + [2] + answer + [3, 4]
    start = len(user) + 3
    return dict(input_ids=ids, labels=[-100] * start + answer + [3, -100])


class Inputs(unittest.TestCase):
    def record(self, **over):
        row = dict(id='a-01-qa-01', question='Why?', answer='Bk 1 says "so it is" now', labels=['Bk 1'],
                   quote_places=[dict(answer_place=[11, 19])])
        with mock.patch('exploratory.good_habit.training.masked_record', masked):
            return I.held_record(Letters(), {**row, **over})

    def test_labels_quotes_and_the_end_mark_are_not_scored(self):
        h = self.record()
        text = lambda places: ''.join(chr(h['tokens'][i]) for i in places)
        self.assertEqual((text(h['labels']), text(h['quoted']), text(h['scored'])), ('Bk 1', 'so it is', ' says "" now'))
        self.assertNotIn(len(h['tokens']) - 2, h['scored'] + h['labels'] + h['quoted'])  # the end-of-turn mark
        self.assertEqual(self.record(labels=[])['labels'], [])

    def test_a_shifted_answer_is_refused(self):
        with mock.patch('exploratory.good_habit.training.masked_record',
                        lambda t, c: dict(masked(t, c), labels=[-100] * 4 + [7] * 30)), self.assertRaisesRegex(ValueError, 'do not match'):
            I.held_record(Letters(), dict(id='x', question='Why?', answer='Bk 1', labels=[], quote_places=[]))


def small():
    return dict(start_token=0, prompts=[dict(id=f'p{i}', kind='apply', tokens=[0, 5, 6]) for i in range(12)],
                held=[dict(id=f'h{i}', arm='a', tokens=[1, 2, 3, 4, 5], scored=[2, 4], labels=[3], quoted=[]) for i in range(3)])


class Runner(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo, self.out = Path(temp.name) / 'repo', Path(temp.name) / 'out'
        files = {n: b'x' for n in J.SOURCE}
        files[J.INPUT] = encode(small())
        for name, data in files.items():
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_bytes(data)
        (self.repo / 'COMMIT.txt').write_text('c\n')
        self.binding = dict(job='job-b', commit='c', inputs_sha256=sha(files[J.INPUT]), model=J.MODEL, wheels=J.WHEELS, stack=J.STACK,
                            wheel_sha256=J.WHEEL_SHA, settings=J.SETTINGS, adapter=None, source_sha256={n: sha(b) for n, b in files.items()})
        patch = mock.patch.object(J.validate_inputs, '__defaults__', (12, 3))
        patch.start()
        self.addCleanup(patch.stop)

    def run_job(self, reply=lambda ids: ('FINAL: YES', 4, True), surprise=lambda h: [-1.0] * len(h['scored_positions']), **over):
        receipt = dict(approved=True, binding=self.binding, approval_words=J.approval(self.binding))
        return J.run(self.binding, {**receipt, **over.pop('receipt', {})}, self.repo, None, self.out,
                     load_backend=lambda mounted, inputs, cap: (reply, surprise), **over)

    def raw(self):
        return json.loads((self.out / 'raw.json').read_bytes())

    def test_every_row_is_saved(self):
        self.assertEqual({k: v for k, v in self.run_job().items() if k != 'seconds'}, dict(status='complete', rows=15))
        rows = self.raw()['rows']
        self.assertEqual(rows[0], dict(kind='surprise', id='h0', positions=[2, 3, 4], log_probabilities=[-1.0] * 3))
        self.assertEqual(rows[-1], dict(kind='reply', id='p11', raw='FINAL: YES', generated_tokens=4, eos=True))
        with self.assertRaises(FileExistsError):
            self.run_job()

    def test_no_approval_no_run(self):
        for bad in (dict(approved=False), dict(approval_words='yes')):
            with self.assertRaisesRegex(ValueError, 'receipt'):
                self.run_job(receipt=bad)
        self.assertFalse(self.out.exists())

    def test_a_changed_file_is_refused(self):
        (self.repo / J.NOTE).write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.run_job()
        self.assertFalse(self.out.exists())

    def test_a_stop_keeps_what_was_done(self):
        with self.assertRaisesRegex(ValueError, 'invalid surprise'):
            self.run_job(surprise=lambda h: [float('nan')] * 3)
        self.assertEqual((self.raw()['status'], self.raw()['rows']), ('stopped', []))

    def test_time_limit(self):
        ticks = iter([0] + [1] * 5 + [J.TIME_LIMIT + 1] * 9)
        with self.assertRaisesRegex(ValueError, 'time limit'):
            self.run_job(clock=lambda: next(ticks))
        self.assertEqual((self.raw()['status'], len(self.raw()['rows'])), ('stopped', 6))

    def test_bad_inputs(self):
        for change in (dict(scored=[]), dict(labels=[2]), dict(quoted=[9]), dict(id='h1')):
            data = small()
            data['held'][0].update(change)
            with self.assertRaises(ValueError):
                J.validate_inputs(data)


class Bound(unittest.TestCase):
    def test_the_source_list_has_every_file_the_job_imports(self):
        """Follow the imports of the runner and the backend inside this package."""
        import re
        here, seen, todo = Path(J.__file__).parent, set(), ['job_b_run', 'job_b_backend']
        while todo:
            name = todo.pop()
            if name not in seen:
                seen.add(name)
                todo += re.findall(r'^\s*from \.(\w+) import', (here / f'{name}.py').read_text(encoding='utf-8'), re.M)
        named = {Path(n).stem for n in J.SOURCE if n.endswith('.py')}
        self.assertEqual(seen - named, set())
        self.assertEqual(I.INPUT, J.INPUT)

    def test_stage_wants_an_exact_commit(self):
        with self.assertRaisesRegex(ValueError, 'exact commit'):
            S.stage('unused', 'main', 'owner')


class RealCode(unittest.TestCase):
    def test_replies_and_surprise_on_a_tiny_random_gemma(self):
        try:
            import torch
            from transformers import Gemma3Config, Gemma3ForConditionalGeneration
        except ImportError:
            self.skipTest('optional CPU Transformers stack unavailable')
        from exploratory.aquinas_concept.job_b_backend import replier
        torch.manual_seed(7)
        config = Gemma3Config(text_config=dict(vocab_size=128, hidden_size=32, intermediate_size=64, num_hidden_layers=2, num_attention_heads=4,
                                               num_key_value_heads=2, head_dim=8, max_position_embeddings=512, sliding_window=32),
                              vision_config=dict(hidden_size=32, intermediate_size=64, num_hidden_layers=1, num_attention_heads=4, image_size=16, patch_size=8),
                              mm_tokens_per_image=1, image_token_index=127, boi_token_index=126, eoi_token_index=125)
        model = Gemma3ForConditionalGeneration._from_config(config, attn_implementation='sdpa').eval()

        class Tokenizer:
            pad_token_id = 0

            def __init__(self, ending):
                self.ending = ending

            def convert_tokens_to_ids(self, text):
                return self.ending

            def decode(self, ids, skip_special_tokens):
                return ' '.join(map(str, ids))
        ids = [2] + [9, 17, 25, 33] * 20
        want = list(ids)
        with torch.inference_mode():
            for _ in range(6):
                want.append(int(model(input_ids=torch.tensor([want])).logits[0, -1].argmax()))
        new = want[len(ids):]
        never = next(i for i in range(128) if i not in new)
        self.assertEqual(replier(torch, Tokenizer(never), model, 6, 'cpu')(ids), (' '.join(map(str, new)), 6, False))
        first = new.index(new[3])  # the first time that this token appears ends the reply
        self.assertEqual(replier(torch, Tokenizer(new[3]), model, 6, 'cpu')(ids), (' '.join(map(str, new[:first])), first + 1, True))


if __name__ == '__main__':
    unittest.main()
