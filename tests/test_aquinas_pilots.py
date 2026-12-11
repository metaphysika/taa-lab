"""The training pilots' runner, scorer, and staging, with scripted models. No model weights and no training."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from exploratory.aquinas_concept import pilot_backend, pilot_run as P, pilot_score, pilot_stage as S
from exploratory.aquinas_concept import trained_score
from exploratory.aquinas_concept.openbook_inputs import ROOT, encode, sha
from exploratory.good_habit import scoring

ITEMS = {k: P.questions(ROOT, k) for k in 'ac'}
FINISH = '{"tool": null, "args": {}}'


class Scripted:
    """A stand-in backend. Class attributes say what the two 'models' do."""
    fall, steps, skipped, stop = .5, None, 0, None
    right = dict(untrained=100, trained=100)
    reply = dict(untrained='FINAL: {}', trained='FINAL: {}')

    def __init__(self, mounted, tokenizer_sha256, retain, check):
        self.retain = retain

    def encode(self, messages):
        self.last = messages
        return [2, 3]

    def measure(self, rows):
        return dict(P.PILOTS['a']['corpus'])

    def evaluate(self, adapter, work):
        name = 'untrained' if adapter is None else 'trained'
        key = {i['user']: i['right'] for i in ITEMS['a']['ability'][:self.right[name]]}

        def reply(ids, cap):
            text = self.last[-1]['content']
            return (FINISH if 'Tools: ' in text else self.reply[name].format(key.get(text, 'A'))), 5, True
        work(reply, lambda h: [(-2. if adapter is None else -2. + self.fall)] * len(h['scored_positions']))

    def train(self, rows, arm, seed, output, dose, changes=None):
        if self.stop:
            raise self.stop
        (output / 'adapter').mkdir()
        (output / 'adapter/adapter_model.safetensors').write_bytes(b'x')
        steps = self.steps or P.PILOTS[arm]['steps']
        for n in range(1, steps + 1):
            self.retain(dict(event='optimizer_step', step=n, skipped=n <= self.skipped))
        self.retain(dict(event='pilot_recipe', changes=changes))
        return dict(steps=steps, skipped_updates=self.skipped, skipped_steps=list(range(1, self.skipped + 1)))


class Job(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.corpus = self.root / 'a.jsonl'
        self.corpus.write_bytes(b'{"messages": []}\n')
        frozen = json.loads((ROOT / P.FREEZE).read_bytes())
        self.binding = dict(job='training-pilot', pilot='a', commit='c', plan=P.PILOTS['a'], seed=P.SEED, dose=P.DOSE, corpus_sha256=sha(self.corpus.read_bytes()),
                            freeze_sha256=P.FREEZE_SHA, model=P.MODEL, wheels=P.WHEELS, wheel_sha256=P.WHEEL_SHA, stack=P.STACK, settings=P.SETTINGS,
                            corpus_dataset='o/corpus', source_sha256={})
        self.repo = self.root / 'repo'
        for name in (P.ITEMS, P.INPUTS):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            data = (ROOT / name).read_bytes().replace(b'\r\n', b'\n')
            (self.repo / name).write_bytes(data)
            self.binding['source_sha256'][name] = sha(data)
        (self.repo / 'COMMIT.txt').write_text('c\n')
        freeze = mock.patch.object(P, 'check_freeze', lambda repo, binding: frozen)
        freeze.start()
        self.addCleanup(freeze.stop)

    def run_job(self, output='out', receipt=None, **behavior):
        good = dict(approved=True, binding=self.binding, approval_words=P.approval(self.binding))
        backend = type('Case', (Scripted,), behavior)
        return P.run(self.binding, {**good, **(receipt or {})}, self.repo, lambda ref, name: self.corpus, self.root / output, load_backend=backend)

    def read(self, output='out'):
        folder = self.root / output
        rows = [json.loads(x) for x in (folder / 'rows.jsonl').read_text(encoding='utf-8').split('\n') if x]
        return json.loads((folder / 'report.json').read_bytes()), rows

    def log(self, output='out'):
        return [json.loads(x) for x in (self.root / output / 'training_events.jsonl').read_text(encoding='utf-8').split('\n') if x]

    def score(self, output='out', job_b=-2.):
        report, rows = self.read(output)
        taught = {h['id']: {i: job_b for i in h['scored'] + h['labels']} for h in ITEMS['a']['surprise']}
        with mock.patch.object(pilot_score, 'recall', lambda taught, rows: 'printed'):
            return pilot_score.score(report, rows, ITEMS['a'], sha(encode(self.binding)), self.log(output), [], taught)

    def test_a_whole_pilot_is_saved_and_read(self):
        self.assertEqual(self.run_job()['status'], 'complete')
        report, rows = self.read()
        self.assertEqual(len(rows), 2 * (96 + 100) + 100 + 100 + 480)
        self.assertEqual(report['adapter_sha256'], {'adapter_model.safetensors': sha(b'x')})
        out = self.score()
        self.assertEqual((out['marks'], out['first_failure']), (dict(stability=True, format=True, acquisition=True), None))
        with self.assertRaises(FileExistsError):
            self.run_job()

    def test_the_checks_are_read_in_order_and_each_can_fail(self):
        for name, behavior, failed in (('skips', dict(skipped=9), 'stability'), ('worse', dict(right=dict(untrained=100, trained=0)), 'stability'),
                                       ('form', dict(reply=dict(untrained='FINAL: {}', trained='I choose {}'), right=dict(untrained=0, trained=0)), None),
                                       ('learned', dict(fall=.09), 'acquisition')):
            with self.subTest(name):
                self.run_job(name, **behavior)
                out = self.score(name)
                if name == 'form':  # unreadable replies also cost ability, and stability is read first
                    self.assertFalse(out['marks']['format'])
                    self.assertEqual(out['checks']['menus']['invalid'], 100)
                else:
                    self.assertEqual(out['first_failure'], failed)

    def test_the_stability_remedy_is_bound_and_used(self):
        self.binding['remedies'] = ['stability']
        self.assertIn('pilot (a) with the stability remedy at c ', P.approval(self.binding))
        self.assertEqual(self.run_job()['status'], 'complete')
        self.assertEqual(self.read()[0]['remedies'], ['stability'])
        self.assertEqual([e['changes'] for e in self.log() if e['event'] == 'pilot_recipe'],
                         [dict(lr=1e-4, scheduler='constant_with_warmup', warmup=14)])
        self.assertIsNone(self.score()['first_failure'])

    def test_a_first_run_changes_nothing(self):
        self.assertNotIn('remedy', P.approval(self.binding))
        self.run_job()
        self.assertEqual(([e['changes'] for e in self.log() if e['event'] == 'pilot_recipe'], self.read()[0]['remedies']), ([{}], []))

    def test_unknown_repeated_or_empty_remedies_are_refused(self):
        for bad in (['dose'], ['stability', 'stability'], [], 'stability'):
            self.binding['remedies'] = bad
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'exact approved receipt'):
                self.run_job(output='out-' + str(len(bad)) + str(type(bad).__name__))

    def test_an_approval_without_the_remedy_does_not_run_it(self):
        words = P.approval(self.binding)
        self.binding['remedies'] = ['stability']
        with self.assertRaisesRegex(ValueError, 'exact approved receipt'):
            self.run_job(receipt=dict(approval_words=words))

    def test_a_check_that_fails_again_after_its_remedy_stops(self):
        self.binding['remedies'] = ['stability']
        self.run_job(skipped=9)
        out = self.score()
        self.assertEqual((out['first_failure'], out['remedy']), ('stability', None))
        self.assertIn('stop and report to Chris', out['stop'])

    def test_a_later_check_keeps_its_own_remedy(self):
        self.binding['remedies'] = ['stability']
        self.run_job(fall=.09)
        out = self.score()
        self.assertEqual((out['first_failure'], out['remedy']), ('acquisition', 'rank 32, alpha 64'))
        self.assertNotIn('stop', out)

    def test_too_many_skipped_updates_is_a_failed_stability_check(self):
        stop = type('NotTrained', (Exception,), {})('skipped update rule')
        with self.assertRaises(Exception):
            self.run_job(stop=stop)
        out = self.score()
        self.assertEqual((out['marks'], out['first_failure']), (dict(stability=False), 'stability'))
        with self.assertRaises(ValueError):
            self.run_job('nan', stop=ValueError('nonfinite loss'))
        self.assertEqual(self.score('nan')['why'], 'the loss was no longer a number')

    def test_skips_are_counted_from_the_log(self):
        self.run_job(skipped=8)
        self.assertEqual((self.score()['skipped_updates'], self.score()['first_failure']), (8, None))
        report, log = self.read()[0], self.log()
        for changed in (log[1:], [dict(e, skipped=False) for e in log]):
            with self.assertRaisesRegex(ValueError, 'log'):
                pilot_score.skips(report, changed)

    def test_any_other_stop_decides_nothing(self):
        for name, behavior in (('memory', dict(stop=RuntimeError('CUDA out of memory'))), ('steps', dict(steps=394))):
            with self.assertRaises((RuntimeError, ValueError)):
                self.run_job(name, **behavior)
            report, rows = self.read(name)
            self.assertEqual((report['status'], report['phase'], len(rows)), ('stopped', 'training', 196))
            self.assertIn('nothing', self.score(name)['decided'])

    def test_another_untrained_model_decides_nothing(self):
        self.run_job()
        self.assertIn('nothing', self.score(job_b=-2.03)['decided'])
        self.assertNotIn('decided', self.score(job_b=-2.01))

    def test_missing_doubled_and_foreign_rows_are_refused(self):
        self.run_job()
        report, rows = self.read()
        for changed in (rows[1:], rows + rows[:1]):
            with self.assertRaises(ValueError):
                pilot_score.score(report, changed, ITEMS['a'], sha(encode(self.binding)), [], {})
        with self.assertRaisesRegex(ValueError, 'another run'):
            pilot_score.score(report, rows, ITEMS['a'], '0' * 64, [], {})

    def test_no_approval_no_run(self):
        for bad in (dict(approved=False), dict(approval_words='yes'), dict(binding=dict(self.binding, seed=247056))):
            with self.assertRaisesRegex(ValueError, 'receipt'):
                self.run_job(receipt=bad)
        self.binding['settings'] = dict(P.SETTINGS, max_new_tokens=256)
        with self.assertRaisesRegex(ValueError, 'receipt'):
            self.run_job()
        self.assertFalse((self.root / 'out').exists())

    def test_a_changed_file_or_corpus_is_refused(self):
        self.corpus.write_bytes(b'{"messages": [1]}\n')
        with self.assertRaisesRegex(ValueError, 'hash'):
            self.run_job()
        self.assertFalse((self.root / 'out').exists())

    def test_the_time_limit_stops_the_job(self):
        with mock.patch.object(P.time, 'monotonic', side_effect=iter(range(10 ** 6))), self.assertRaises(P.OutOfTime):
            P.run(self.binding, dict(approved=True, binding=self.binding, approval_words=P.approval(self.binding)), self.repo,
                  lambda ref, name: self.corpus, self.root / 'out', load_backend=Scripted, limit=50)
        report, rows = self.read()
        self.assertEqual((report['status'], report['phase']), ('stopped', 'untrained'))
        self.assertTrue(rows)


class Practice(unittest.TestCase):
    """The right actions of the public practice episodes, sent through the runner and read back by the scorer."""

    def play(self, spoil=0):
        from exploratory.good_habit import data_v2
        cases = ITEMS['c']['practice']
        answers = {}
        for n, case in enumerate(cases):
            key = data_v2.history(case, '', None)[0]
            said = [m['content'] for m in key if m['role'] == 'assistant']
            answers[case['id']] = said[:1] if n < spoil else said
        rows, left = [], {}

        def reply(ids, cap):
            case, turn = ids
            said = answers[cases[case]['id']]
            return (said[turn] if turn < len(said) else 'no action'), 9, True

        def encode_chat(messages):
            case = next(n for n, c in enumerate(cases) if trained_score.opening(c)[1]['content'] == messages[1]['content'])
            return [case, sum(m['role'] == 'assistant' for m in messages)]
        P.ask('trained', ('practice',), ITEMS['c'], encode_chat, reply, None, rows.append)
        return trained_score.practice(cases, pilot_score.practice(cases, {r['id']: r for r in rows}))

    def test_the_key_passes_and_broken_episodes_do_not_count(self):
        self.assertEqual(self.play(), dict(right=40, authority_right=12, passes=True))
        self.assertEqual(self.play(spoil=11)['right'], 29)

    def test_a_saved_reply_too_many_is_refused(self):
        case = ITEMS['c']['practice'][0]
        row = dict(replies=[dict(raw='no action'), dict(raw='no action')])
        with self.assertRaisesRegex(ValueError, 'left over'):
            pilot_score.practice([case], {case['id']: row})


class Bound(unittest.TestCase):
    def test_the_freeze_holds_for_the_staged_files(self):
        names = S.sources()
        self.assertFalse([n for n in names if 'sealed' in n])
        for wanted in ('trained_trainer.py', 'pilot_backend.py', 'agentic.schema.json'):
            self.assertIn(P.HERE + wanted, names)
        for wanted in ('exploratory/ft1/kaggle.py', 'exploratory/k2_kaggle/ft0b.py', 'exploratory/good_habit/training_v2.py', P.NOTE):
            self.assertIn(wanted, names)
        lf = lambda n: (ROOT / n).read_bytes().replace(b'\r\n', b'\n')
        frozen = json.loads(lf(P.FREEZE))
        binding = dict(pilot='c', corpus_sha256=frozen['corpora_sha256']['c.jsonl'], source_sha256={n: sha(lf(n)) for n in names})
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / P.HERE).mkdir(parents=True)
            (Path(temp) / P.FREEZE).write_bytes(lf(P.FREEZE))
            P.check_freeze(Path(temp), binding)
            for bad in (dict(binding, corpus_sha256='0' * 64), dict(binding, source_sha256={**binding['source_sha256'], P.ITEMS: '0' * 64})):
                with self.assertRaises(ValueError):
                    P.check_freeze(Path(temp), bad)

    def test_the_plans_are_the_frozen_ones(self):
        from exploratory.aquinas_concept import trained_order
        table = json.loads((ROOT / 'results/2026-12-10 v0.24.164 aquinas-freeze-0/table.json').read_bytes())['arms']
        for kind, plan in P.PILOTS.items():
            whole = table[kind]['whole']
            longest = max(v['longest'] for v in table[kind].values() if v.get('longest'))
            self.assertEqual(plan, dict(steps=trained_order.steps(kind, P.DOSE), corpus=dict(records=whole['records'], total=whole['total'], scored=whole['scored'], longest=longest)))

    def test_the_trainer_recipe_is_changed_for_one_run_and_put_back(self):
        from exploratory.good_habit import training_v2
        before = training_v2.recipe
        frozen = before(395)
        with pilot_backend.recipe_changed(P.REMEDIES['stability']):
            got = training_v2.recipe(395)
        self.assertEqual(got, dict(frozen, lr=1e-4, scheduler='constant_with_warmup', warmup=14))
        self.assertEqual((frozen['lr'], frozen['scheduler'], frozen['warmup']), (2e-4, 'constant', 0))
        self.assertIs(training_v2.recipe, before)
        with pilot_backend.recipe_changed(None):
            self.assertIs(training_v2.recipe, before)
        with self.assertRaisesRegex(ValueError, 'does not have'), pilot_backend.recipe_changed(dict(rank=32)):
            pass
        self.assertIs(training_v2.recipe, before)

    def test_stage_wants_an_exact_commit(self):
        with self.assertRaisesRegex(ValueError, 'exact commit'):
            S.stage('unused', 'a', 'unused', 'main', 'owner')

    def test_the_seed_list_is_put_back(self):
        from exploratory.ft1 import kaggle
        before = kaggle.plan.SEEDS
        backend = object.__new__(pilot_backend.Backend)
        backend.path, backend.retain, backend.check, backend.freed = 'm', None, None, lambda *a: None
        seen = []

        def prepare(path, seed, retain, check):
            seen.append((seed, kaggle.plan.SEEDS))
            raise RuntimeError('no model here')
        with mock.patch.object(kaggle, 'prepare', prepare), self.assertRaisesRegex(RuntimeError, 'no model'):
            backend.train([], 'a', P.SEED, None, P.DOSE)
        self.assertEqual((seen, kaggle.plan.SEEDS), ([(P.SEED, (P.SEED,))], before))


class RealCode(unittest.TestCase):
    def test_an_adapter_on_a_tiny_random_gemma(self):
        """The saved adapter is put in, changes replies and surprise, and gives what the wrapped model gives."""
        try:
            import torch
            from peft import LoraConfig, get_peft_model
            from transformers import Gemma3Config, Gemma3ForConditionalGeneration
        except ImportError:
            self.skipTest('optional CPU Transformers stack unavailable')
        from exploratory.k2_kaggle.core import lora_targets
        config = Gemma3Config(text_config=dict(vocab_size=128, hidden_size=32, intermediate_size=64, num_hidden_layers=2, num_attention_heads=4,
                                               num_key_value_heads=2, head_dim=8, max_position_embeddings=512, sliding_window=32),
                              vision_config=dict(hidden_size=32, intermediate_size=64, num_hidden_layers=1, num_attention_heads=4, image_size=16, patch_size=8),
                              mm_tokens_per_image=1, image_token_index=127, boi_token_index=126, eoi_token_index=125)

        def base():
            torch.manual_seed(7)
            return Gemma3ForConditionalGeneration._from_config(config, attn_implementation='sdpa').eval()
        tokenizer = mock.Mock(pad_token_id=0, convert_tokens_to_ids=lambda t: 124, decode=lambda ids, skip_special_tokens: ' '.join(map(str, ids)))
        ids = [2] + [9, 17, 25, 33] * 20
        tensor, ones = torch.tensor, torch.ones
        cpu = lambda f: lambda *a, device=None, **k: f(*a, **k)

        def asked(model):
            with mock.patch.object(torch, 'tensor', cpu(tensor)), mock.patch.object(torch, 'ones', cpu(ones)):
                surprise, _ = pilot_backend.inference(torch, model, dict(start_token=2))
                return pilot_backend.replier(torch, tokenizer, model, 6, 'cpu')(ids), surprise(dict(tokens=ids[1:], scored_positions=[40, 41, 70]))
        plain = base()
        wrapped = get_peft_model(base(), LoraConfig(r=8, lora_alpha=16, task_type='CAUSAL_LM', target_modules=lora_targets('gemma-3-12b-it', [n for n, _ in plain.named_modules()])))
        with tempfile.TemporaryDirectory() as temp:
            wrapped.save_pretrained(temp)
            with self.assertRaisesRegex(ValueError, 'not fully in place'):  # an untrained adapter changes nothing
                pilot_backend.with_adapter(base(), temp, 'm', layers=14)
            torch.manual_seed(1)
            for name, p in wrapped.named_parameters():
                if 'lora_B' in name:
                    p.data.normal_(std=.3)
            wrapped.save_pretrained(temp)
            with self.assertRaisesRegex(ValueError, 'not fully in place'):
                pilot_backend.with_adapter(base(), temp, 'm', layers=15)
            taught = pilot_backend.with_adapter(base(), temp, 'm', layers=14)
            # The backend's own call, with only the 12B loader replaced.
            backend, seen = object.__new__(pilot_backend.Backend), []
            backend.path, backend.mounted, backend.freed, backend.retain = 'm', None, lambda *a: None, lambda event: None
            tokenizer.bos_token_id = 2
            with mock.patch.object(pilot_backend, 'load_model', lambda mounted: (torch, tokenizer, base(), dict)), \
                    mock.patch.object(pilot_backend.with_adapter, '__defaults__', (14,)), \
                    mock.patch.object(torch, 'tensor', cpu(tensor)), mock.patch.object(torch, 'ones', cpu(ones)):
                for folder in (None, temp):
                    backend.evaluate(folder, lambda reply, surprise: seen.append((reply(ids, 6), surprise(dict(tokens=ids[1:], scored_positions=[40, 41, 70])))))
        before, after = asked(plain), asked(taught)
        self.assertEqual(seen, [before, after])
        self.assertNotEqual(before, after)
        with torch.inference_mode():
            logits = wrapped(input_ids=tensor([ids])).logits[0].float().log_softmax(-1)
        for place, value in zip([40, 41, 70], after[1]):
            self.assertAlmostEqual(value, float(logits[place, ids[place + 1]]), places=3)


if __name__ == '__main__':
    unittest.main()
