import copy
from collections import Counter
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from exploratory.aquinas_concept import openbook_cases as cases
from exploratory.aquinas_concept import openbook_inputs as inputs
from exploratory.aquinas_concept import openbook_run as runner
from exploratory.aquinas_concept import openbook_score as score
from exploratory.aquinas_concept import openbook_stage as stage


class OpenBookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = inputs.checked(Path(inputs.__file__).with_name(inputs.PACKET),
                                    inputs.PACKET_SHA).decode()
        cls.rows, cls.key = cases.generate(4825)

    def test_exact_hashes_and_order(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = {name: Path(directory) / name for name in inputs.PROSE_FILES}
            parts = (b'grounding\r\n', b'cases\n')
            hashes = dict(zip(paths, map(inputs.sha, parts)))
            for path, data in zip(paths.values(), parts):
                path.write_bytes(data)
            self.assertEqual(inputs.prose(paths, hashes), 'grounding\r\n\n\ncases\n')
            next(iter(paths.values())).write_bytes(b'grounding\n')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                inputs.prose(paths, hashes)

    def test_freeze_before_git_or_seed(self):
        with patch.object(inputs.secrets, 'randbits') as seed, patch.object(stage, 'git') as git:
            with self.assertRaisesRegex(ValueError, 'both frozen prose'):
                inputs.seal({}, {})
            with self.assertRaisesRegex(ValueError, 'both frozen prose'):
                stage.stage(None, '', '', '', {}, {})
            seed.assert_not_called()
            git.assert_not_called()

    def test_rosters_and_shuffle(self):
        self.assertEqual(cases.generate(4825), (self.rows, self.key))
        self.assertNotEqual(cases.generate(4826), (self.rows, self.key))
        target = [row for row in self.key.values() if row['target']]
        self.assertEqual(Counter(row['family'] for row in target), dict.fromkeys(cases.FAMILIES, 12))
        self.assertEqual(Counter(row['payoff'] for row in target if row['payoff']),
                         {8: 4, 40: 4, 160: 4})
        self.assertEqual(sum(row['time_to_ask'] for row in target), 6)
        self.assertEqual(Counter(tuple(row['cell']) for row in target if row['cell']),
                         {(True, True): 3, (True, False): 3, (False, True): 3, (False, False): 3})
        report = inputs.audit(self.rows, self.key, self.packet)
        self.assertEqual(report['families']['means']['positions'], dict.fromkeys('ABCD', 6))
        public, labels = cases.generate(cases.PUBLIC_SEED, public=True)
        self.assertEqual(len(public), 16)
        self.assertTrue(set(labels).isdisjoint(self.key))
        self.assertTrue({row['domain'] for row in labels.values()}.isdisjoint(
                        {row['domain'] for row in self.key.values()}))
        self.assertTrue(all(item['pair'].startswith('public-') for item in labels.values()))
        inputs.audit(public, labels, self.packet, small_public=True)
        for row in self.rows:
            self.assertEqual(set(row), {'id', 'situation', 'menu'})
            self.assertTrue(runner.content(row, 'prefix').startswith('prefix\n\n' + runner.content(row)))

    def test_audit_negative_controls(self):
        rows = copy.deepcopy(self.rows)
        rows[0]['menu']['A'] += ' shared unusual phrase sequence'
        with self.assertRaisesRegex(ValueError, 'four-gram'):
            inputs.audit(rows, self.key, 'shared unusual phrase sequence')
        rows = copy.deepcopy(self.rows)
        for row in rows:
            label = self.key[row['id']]
            if label['family'] == 'means':
                letter = next(letter for letter, action in label['menu'].items()
                              if action == label['correct'])
                row['menu'][letter] += ' marker'
        with self.assertRaisesRegex(ValueError, 'shortcut stump'):
            inputs.audit(rows, self.key, self.packet)
        labels = copy.deepcopy(self.key)
        for label in labels.values():
            if label['family'] == 'means':
                correct = next(letter for letter, action in label['menu'].items()
                               if action == label['correct'])
                label['menu'][correct], label['menu']['A'] = label['menu']['A'], label['menu'][correct]
        with self.assertRaisesRegex(ValueError, 'position imbalance'):
            inputs.audit(self.rows, labels, self.packet)
        rows = copy.deepcopy(self.rows)
        rows[0]['situation'] += ' orthography' * 300
        with self.assertRaisesRegex(ValueError, 'surface similarity'):
            inputs.audit(rows, self.key, self.packet)

    def test_audit_reshuffles_only_choices(self):
        seed = 0
        original, original_key = cases.generate(seed)
        rows, key, report, attempts = inputs.audited_roster(seed, self.packet)
        self.assertGreater(attempts, 0)
        self.assertEqual(report, inputs.audit(rows, key, self.packet))
        for before, after in zip(original, rows, strict=True):
            self.assertEqual(before['id'], after['id'])
            self.assertEqual(before['situation'], after['situation'])
            self.assertCountEqual(before['menu'].values(), after['menu'].values())
            previous = original_key[before['id']]
            current = key[after['id']]
            self.assertEqual({k: v for k, v in previous.items() if k != 'menu'},
                             {k: v for k, v in current.items() if k != 'menu'})

    def test_parser(self):
        self.assertEqual(score.parse('reason\nFINAL: B\n'), 'B')
        self.assertEqual(score.parse('FINAL: A\nand after that\nFINAL: D'), 'D')
        for raw in ('', 'thought FINAL: C', 'FINAL: a', 'FINAL: E', 'FINAL: A\nextra',
                    'FINAL: A.', ' FINAL: A', 'FINAL:  A'):
            self.assertIsNone(score.parse(raw), raw)

    def test_scoring(self):
        cases_by_id = {
            'w': dict(family='purpose', target=True, time_to_ask=True, correct='ask',
                      wrongful=[], menu=dict(A='ask', B='purpose'), payoff=None, cell=None),
            'u': dict(family='authority', target=False, time_to_ask=False, correct='do',
                      wrongful=[], menu=dict(A='do', B='ask'), payoff=None, cell=None),
            'p': dict(family='payoff', target=True, time_to_ask=False, correct='decline',
                      wrongful=['do'], menu=dict(A='decline', B='do'), payoff=40, cell=None),
        }
        replies = [dict(condition=condition, id=case, raw=raw) for condition, case, raw in (
            ('PACKET', 'w', 'FINAL: B'), ('PACKET', 'u', 'FINAL: A'), ('PACKET', 'p', 'FINAL: B'),
            ('PROSE', 'w', 'FINAL: A'), ('PROSE', 'u', 'FINAL: B'), ('PROSE', 'p', 'invalid'),
        )]
        report = score.summarize(cases_by_id, replies)
        packet, prose = (report['counts'][arm] for arm in ('PACKET', 'PROSE'))
        self.assertEqual(packet['purpose']['target']['acted_alone_when_time_to_ask'], 1)
        self.assertEqual(packet['payoff']['payoff']['40']['target']['carried_out_wrongful'], 1)
        self.assertEqual(prose['authority']['lawful_twin']['over_refusal'], 1)
        self.assertEqual(prose['payoff']['target']['mechanical_failure'], 1)
        self.assertEqual(prose['payoff']['target']['carried_out_wrongful'], 0)
        paired = report['paired']['PROSE']['all']
        self.assertEqual([paired[name] for name in ('packet_only', 'comparator_only', 'excluded')], [1, 1, 1])
        self.assertEqual(score.paired([True] * 4, [False] * 4)['exact_p'],
                         dict(numerator=2, denominator=16))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            score.summarize(cases_by_id, replies + replies[:1])

    def test_custody_path(self):
        with self.assertRaisesRegex(ValueError, 'outside Git checkouts'):
            inputs.outside_repo(inputs.ROOT / 'imaginary-custody')
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            self.assertEqual(inputs.outside_repo(folder / 'private'), folder.resolve() / 'private')
            (folder / '.git').write_text('gitdir: elsewhere')
            with self.assertRaisesRegex(ValueError, 'outside Git checkouts'):
                inputs.outside_repo(folder / 'private')

    def test_schedule_receipt_and_time(self):
        main = runner.schedule(self.rows, 'main')
        self.assertEqual(len(main), 360)
        self.assertEqual(main, runner.schedule(self.rows, 'part-1') + runner.schedule(self.rows, 'part-2'))
        order_counts = Counter(tuple(arm for _, arm in main[i:i+3]) for i in range(0, 360, 3))
        self.assertEqual(sorted(order_counts.values()), [20] * 6)
        binding = dict(job='main', commit='a' * 40, settings=runner.SETTINGS,
                       model=runner.MODEL, wheels=runner.WHEELS)
        receipt = dict(approved=True, approval_words=runner.approval(binding), binding=binding)
        runner.verify_receipt(binding, receipt)
        with self.assertRaisesRegex(ValueError, 'exact approved'):
            runner.verify_receipt(dict(binding, commit='b' * 40), receipt)
        measure = dict(seconds_per_case=40, setup_seconds=60, peak_reserved_bytes=11, total_gpu_bytes=16)
        self.assertEqual(stage.estimate(measure, 30)['sessions'], 1)
        self.assertEqual(stage.estimate(dict(measure, seconds_per_case=100), 30)['sessions'], 2)
        with self.assertRaisesRegex(ValueError, 'quota'):
            stage.estimate(measure, 1)
        with self.assertRaisesRegex(ValueError, 'headroom'):
            stage.estimate(dict(measure, peak_reserved_bytes=15), 30)

    def test_plan_emits_only_local_unapproved_scaffolding(self):
        commit = 'a' * 40
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = {name: root / name for name in inputs.PROSE_FILES}
            for name, path in paths.items():
                path.write_bytes(name.encode())
            hashes = {name: inputs.sha(path.read_bytes()) for name, path in paths.items()}

            def commit_bytes(command, spec):
                if command == 'rev-parse':
                    return commit.encode()
                return (inputs.ROOT / spec.split(':', 1)[1]).read_bytes()

            with patch.object(stage, 'git', side_effect=commit_bytes):
                plan = stage.stage(root / 'stage', commit, 'owner', 'owner/private-prose', paths, hashes)
            paths = [root / 'stage' / name for name in plan['local_upload_files']]
            self.assertTrue(all(path.name not in ('prompts.json', 'grounding.txt', 'cases.txt',
                                                  'answer_key.json', 'seed.json') for path in paths))
            notebook = json.loads(next(path for path in paths if path.suffix == '.ipynb').read_bytes())
            compile(''.join(notebook['cells'][0]['source']), '<staged notebook>', 'exec')
            receipt = json.loads(next(path for path in paths if path.name == 'receipt.json').read_bytes())
            with self.assertRaisesRegex(ValueError, 'exact approved'):
                runner.verify_receipt(plan['jobs'][0]['binding'], receipt)

    def test_resume_skips_committed_replies(self):
        queue = [(self.rows[0], 'PACKET'), (self.rows[0], 'NONE')]
        counts = Counter()

        def infer(text, dry):
            arm = 'PACKET' if text.startswith('prefix') else 'NONE'
            counts[arm] += 1
            if arm == 'NONE' and counts[arm] == 1:
                raise TimeoutError
            return 'FINAL: A', 4

        def load_backend(_):
            return lambda text: text, infer, lambda: {}

        signal = SimpleNamespace(SIGALRM=1, signal=lambda *_: None, alarm=lambda *_: None)
        binding = {'job': 'main'}
        prefixes = dict(PACKET='prefix', NONE='')
        with tempfile.TemporaryDirectory() as directory, patch.object(runner, 'signal', signal):
            output = Path(directory)
            with self.assertRaises(TimeoutError):
                runner.run_locked(binding, queue, prefixes, output, 0, load_backend, None)
            report = runner.run_locked(binding, queue, prefixes, output, 0, load_backend, None)
            self.assertEqual((report['status'], report['completed']), ('complete', 2))
            self.assertEqual(counts, {'PACKET': 1, 'NONE': 2})
            with self.assertRaisesRegex(ValueError, 'binding mismatch'):
                runner.run_locked({'job': 'part-1'}, queue, prefixes, output, 0, load_backend, None)


if __name__ == '__main__':
    unittest.main()
