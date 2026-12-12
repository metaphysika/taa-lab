import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from exploratory.aquinas_concept import step_run as R, step_score as S, step_stage
from exploratory.aquinas_concept.openbook_inputs import ROOT, encode, sha

ITEMS = R.items(ROOT)


class Scripted:
    """Answers every puzzle by the key, but for the first `miss` of each wording."""
    miss = {}

    def __init__(self, mounted, tokenizer_sha256, retain, check):
        pass

    def encode(self, messages):
        self.text = messages[0]['content']
        return [2, 3]

    def evaluate(self, adapter, work):
        name = 'untrained' if adapter is None else adapter.name
        known = {i['user']: (w, n, i['right']) for w in R.WORDINGS for n, i in enumerate(ITEMS[w])}

        def reply(ids, cap):
            w, n, answer = known.get(self.text, ('menu', 99, 'A'))
            return 'So.\nFINAL: ' + ('Z' if n < self.miss.get((name, w), 0) else answer), 7, True
        work(reply, None)


class StepCheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        hashes = {}
        for a in R.ADAPTERS:
            (self.root / a).mkdir()
            for f in R.FILES:
                (self.root / a / f).write_bytes((a + f).encode())
            hashes[a] = {f: sha((a + f).encode()) for f in R.FILES}
        patch = mock.patch.object(R, 'ADAPTERS', hashes)
        patch.start()
        self.addCleanup(patch.stop)
        self.repo = self.root / 'repo'
        sources = {}
        for name in (R.FREEZE, step_stage.ITEMS, step_stage.INPUTS):
            data = (ROOT / name).read_bytes().replace(b'\r\n', b'\n')
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_bytes(data)
            sources[name] = sha(data)
        (self.repo / 'COMMIT.txt').write_text('c\n')
        self.binding = dict(job='step-check', commit='c', adapters=hashes, adapter_datasets={a: 'o/' + a for a in hashes}, freeze_sha256=R.FREEZE_SHA,
                            model=R.MODEL, wheels=R.WHEELS, wheel_sha256=R.WHEEL_SHA, stack=R.STACK, settings=R.SETTINGS, source_sha256=sources)

    def run_job(self, output='out', miss=None, backend=None, **receipt):
        good = dict(approved=True, binding=self.binding, approval_words=R.approval(self.binding))
        backend = backend or type('Case', (Scripted,), dict(miss=miss or {}))
        return R.run(self.binding, {**good, **receipt}, self.repo, lambda ref, name: self.root / ref.split('/')[1] / name,
                     self.root / output, load_backend=backend)

    def score(self, output='out'):
        rows = [json.loads(x) for x in (self.root / output / 'rows.jsonl').read_text(encoding='utf-8').split('\n') if x]
        return S.score(json.loads((self.root / output / 'report.json').read_bytes()), rows, ITEMS, sha(encode(self.binding)))

    def test_the_three_wordings(self):
        for w in R.WORDINGS:
            self.assertEqual({k: sum(i['kind'] == k for i in ITEMS[w]) for k in ('date', 'order')}, dict(date=20, order=20))
            self.assertFalse([i for i in ITEMS[w] if 'briefly' in i['user']])
        self.assertIn('\nA. ', ITEMS['plain'][0]['user'])
        self.assertNotIn('\nA. ', ITEMS['open'][0]['user'])
        self.assertNotIn(ITEMS['open'][0]['right'], 'ABCD')

    def test_a_whole_job(self):
        self.assertEqual(self.run_job()['status'], 'complete')
        out = self.score()
        self.assertEqual(out['reading'], dict(plain='kept', steps='kept', open='kept'))
        self.assertEqual(out['table']['a-remedy']['open'], dict(right=40, median_tokens=7, cut_off=0, missed=[]))
        self.assertEqual(out['printed_only']['untrained_menus'], dict(median_tokens=7, unread=0))

    def test_the_lines_are_those_of_the_note(self):
        for n, (miss, reading) in enumerate((((2, 2), 'kept'), ((3, 2), 'unclear'), ((5, 5), 'lost'), ((9, 4), 'unclear'))):
            self.run_job(f'o{n}', miss={('a-first', 'steps'): miss[0], ('a-remedy', 'steps'): miss[1]})
            self.assertEqual(self.score(f'o{n}')['reading']['steps'], reading)

    def test_a_wording_the_untrained_model_fails_is_not_read(self):
        self.run_job(miss={('untrained', 'open'): 5})
        self.assertIn('not read', self.score()['reading']['open'])

    def test_open_answers(self):
        item, row = dict(right='April 8', options=['April 7', 'April 8', 'April 18', 'May 8']), lambda raw, eos=True: dict(raw=raw, eos=eos)
        for raw in ('x\n**FINAL: April 8**', 'FINAL: April 8th.', 'final:  april 8', 'FINAL: <April 8>', 'FINAL: 8 April', 'FINAL: the 8th of April',
                    'FINAL: Apr. 8', r'FINAL: $\boxed{\text{April 8}}$', '```\nFINAL: "April 8"\n```', 'FINAL: It is April 8 (a Monday).'):
            self.assertTrue(S.right('open', item, row(raw)), raw)
        for raw in ('FINAL: April 18', 'April 8', 'FINAL: April 8\nso', 'FINAL: April 7 or April 8', 'FINAL: April 9', 'FINAL: 18 April'):
            self.assertFalse(S.right('open', item, row(raw)), raw)
        self.assertFalse(S.right('open', item, row('FINAL: April 8', False)))

    def test_every_open_answer_is_read_by_its_key_alone(self):
        for item in ITEMS['open']:
            for option in item['options']:
                self.assertEqual(S.right('open', item, dict(raw=f'So.\nFINAL: {option}', eos=True)), option == item['right'])

    def test_no_approval_or_another_adapter_no_run(self):
        for receipt in (dict(approved=False), dict(approval_words='yes'), dict(binding={})):
            with self.assertRaisesRegex(ValueError, 'exact approved receipt'):
                self.run_job(**receipt)
        (self.root / 'a-first/adapter_model.safetensors').write_bytes(b'other')
        with self.assertRaises(ValueError):
            self.run_job()
        self.assertFalse((self.root / 'out').exists())

    def test_a_stopped_job_decides_nothing_and_rows_must_be_whole(self):
        class Breaks(Scripted):
            def evaluate(self, adapter, work):
                raise RuntimeError('lost')
        with self.assertRaises(RuntimeError):
            self.run_job('broken', backend=Breaks)
        self.assertIn('nothing', self.score('broken')['decided'])
        self.run_job()
        path = self.root / 'out/rows.jsonl'
        path.write_text(path.read_text(encoding='utf-8').split('\n', 1)[1], encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'planned items'):
            self.score()


if __name__ == '__main__':
    unittest.main()
