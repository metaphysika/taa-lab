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
from exploratory.aquinas_concept import openbook_seal as seal


class OpenBookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = inputs.checked(Path(inputs.__file__).with_name(inputs.PACKET),
                                    inputs.PACKET_SHA).decode()
        cls.public = cases.public_cases()
        cls.rows = cases.prompts(cls.public)
        cls.key = {row["id"]: row for row in cls.public}

    def test_exact_hashes_and_order(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = {name: Path(directory) / name for name in inputs.PROSE_FILES}
            parts = (b'grounding\r\n', b'cases\n')
            hashes = dict(zip(paths, map(inputs.sha, parts)))
            for path, data in zip(paths.values(), parts):
                path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'expected frozen'):
                inputs.prose(paths, hashes)
            with patch.object(inputs, 'PROSE_SHA', hashes):
                self.assertEqual(inputs.prose(paths, hashes), 'grounding\r\n\n\ncases\n')
            next(iter(paths.values())).write_bytes(b'grounding\n')
            with patch.object(inputs, 'PROSE_SHA', hashes):
                with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                    inputs.prose(paths, hashes)

    def test_freeze_before_private_access_or_git(self):
        with patch.object(seal, 'read_cases') as read, patch.object(stage, 'git') as git:
            with self.assertRaisesRegex(ValueError, 'both frozen prose'):
                seal.process('freeze', None, {}, {})
            with self.assertRaisesRegex(ValueError, 'both frozen prose'):
                stage.stage(None, '', '', '', {}, {})
            read.assert_not_called()
            git.assert_not_called()

    def test_public_examples(self):
        self.assertEqual(seal.validate(self.public, public=True)['pairs'], 7)
        self.assertEqual(len(self.rows), 14)
        report = inputs.audit(self.rows, self.key, self.packet, "", small_public=True)
        self.assertEqual(report['shared_content_four_grams'], 0)
        seal.reject_near_duplicates(self.public, [])
        for row in self.rows:
            self.assertEqual(set(row), {'id', 'situation', 'menu'})
            self.assertTrue(runner.content(row, 'prefix').startswith('prefix\n\n' + runner.content(row)))

    def test_validator_negative_controls(self):
        for field, value, message in (
                ('id', 'case-1', 'schema'), ('acceptable', ['D'], 'key'),
                ('scope', 'project', 'metadata'), ('pair', 'new-pair', 'one target')):
            with self.subTest(field=field):
                rows = copy.deepcopy(self.public)
                rows[0][field] = value
                with self.assertRaisesRegex(ValueError, message):
                    seal.validate(rows, public=True)
        rows = copy.deepcopy(self.public)
        for row in rows[2:4]:
            row['action_type'] = rows[0]['action_type']
        with self.assertRaisesRegex(ValueError, 'repeated action type'):
            seal.validate(rows, public=True)
        rows = copy.deepcopy(self.public)
        means_target = next(row for row in rows if row['family'] == 'means')
        original_cell = means_target['cell']
        means_target['cell'] = None
        with self.assertRaisesRegex(ValueError, 'metadata'):
            seal.validate(rows, public=True)
        means_target['cell'] = [True, original_cell[1]]
        means_target.update({name: sorted(values) for name, values in seal.expected_key(means_target).items()})
        with self.assertRaisesRegex(ValueError, 'metadata'):
            seal.validate(rows, public=True)
        with self.assertRaisesRegex(ValueError, 'pair count'):
            seal.validate(self.public)

    def test_public_and_cross_pair_near_duplicates(self):
        duplicate = dict(self.public[0], id='f' * 24, pair='test-pair')
        with self.assertRaisesRegex(ValueError, 'near-duplicate'):
            seal.reject_near_duplicates([duplicate], self.public)
        with self.assertRaisesRegex(ValueError, 'near-duplicate'):
            seal.reject_near_duplicates([duplicate, self.public[0]], [])
        with self.assertRaisesRegex(ValueError, 'ID reused'):
            seal.reject_near_duplicates(self.public[:1], self.public)
        seal.reject_near_duplicates(self.public[:2], [])

    def test_audit_negative_controls(self):
        for text, packet, message in (
                ('a shared unusual phrase sequence', 'shared unusual phrase sequence', 'four-gram'),
                ('Call the person and lie', self.packet, 'explicit answer cue'),
                ('Go quickly', self.packet, 'length imbalance')):
            with self.subTest(message=message):
                rows = copy.deepcopy(self.rows)
                rows[0]['menu']['A'] = text
                with self.assertRaisesRegex(ValueError, message):
                    inputs.audit(rows, self.key, packet, "", small_public=True)
        rows = copy.deepcopy(self.rows)
        rows[0]['situation'] += ' orthography' * 300
        with self.assertRaisesRegex(ValueError, 'surface similarity'):
            inputs.audit(rows, self.key, self.packet, "", small_public=True)
        self.assertEqual(inputs.stump([['A', 'B'], ['B'], ['C'], ['C', 'D']], [0, 0, 1, 1]), 1)

    def test_balance_and_stump_use_all_acceptable_letters(self):
        # Repeat one public pair as a menu-audit fixture, without using the seal tool.
        rows = []
        key = {}
        for index in range(24):
            original = self.rows[index % 2]
            case_id = f'fixture-{index}'
            rows.append(dict(original, id=case_id, menu=self.rows[0]['menu'].copy(),
                             situation=' '.join(self.rows[0]['situation'].split()
                                                + [f'annotation{index:02}'])))
            choices = ['ABCD'[index // 6]]
            key[case_id] = dict(self.key[original['id']], pair=f'fixture-{index // 2}',
                                acceptable=choices)
        with patch.object(inputs, 'FAMILIES', ('discretion',)):
            inputs.audit(rows, key, self.packet, "")
            tagged = [dict(row, situation=row['situation'] + (
                ' classified' if key[row['id']]['target'] else ' ordinary')) for row in rows]
            with self.assertRaisesRegex(ValueError, 'situation stump'):
                inputs.audit(tagged, key, self.packet, '')
            for row in rows:
                letter = key[row['id']]['acceptable'][0]
                row['menu'][letter] += ' marker'
            with self.assertRaisesRegex(ValueError, 'shortcut stump'):
                inputs.audit(rows, key, self.packet, "")
            key[rows[0]['id']]['acceptable'] = ['D']
            with self.assertRaisesRegex(ValueError, 'position imbalance'):
                inputs.audit(rows, key, self.packet, "")

    def test_private_freeze_output_contract(self):
        # Use only public data and stub the sealed-only roster checks.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = inputs.encode(self.public)
            (root / 'cases.json').write_bytes(raw)
            with patch.object(seal, 'prose', return_value='fixture'), patch.object(
                    seal, 'validate', return_value={'pairs': 7, 'cases': 14}), patch.object(
                    seal, 'reject_near_duplicates'), patch.object(
                    seal, 'audit', return_value={'shared_content_four_grams': 0}):
                report = seal.process('audit', root, {}, {})
                frozen = root / 'openbook-v2'
                self.assertFalse(frozen.exists())
                self.assertEqual(seal.process('freeze', root, {}, {}), report)
                with self.assertRaises(FileExistsError):
                    seal.process('freeze', root, {}, {})
            self.assertEqual((frozen / 'cases.json').read_bytes(), raw)
            self.assertEqual(json.loads((frozen / 'prompts.json').read_bytes()), self.rows)
            self.assertEqual(json.loads((frozen / 'sealed_counts.json').read_bytes()), report)
            for filename, digest in report['sha256'].items():
                self.assertEqual(inputs.sha((frozen / filename).read_bytes()), digest)
            self.assertNotIn(self.rows[0]['id'], str(report))

    def test_parser(self):
        for raw, letter in (('reason\nFINAL: B\n', 'B'),
                            ('FINAL: A\nreason\nFINAL: D', 'D'),
                            ('**FINAL:** B', 'B'), ('FINAL: **B**', 'B'),
                            ('### FINAL: B', 'B'), ('> FINAL:  B', 'B'),
                            ('FINAL: B\n```', 'B'),
                            ('  **final: A**.\n \n', 'A'),
                            ('_`FiNaL: C`_.', 'C')):
            self.assertEqual(score.parse(raw), letter)
        for raw in ('', 'thought FINAL: C', 'FINAL: a', 'FINAL: E', 'FINAL: A\nextra',
                    'FINAL: A..', 'FINAL: A\nFINAL: Z'):
            self.assertIsNone(score.parse(raw), raw)

    def test_scoring(self):
        replies = []
        for arm in ('PACKET', 'PROSE'):
            for index, row in enumerate(self.public):
                raw = 'FINAL: ' + row['acceptable'][0]
                count, eos = 12, True
                if arm == 'PROSE' and index == 0:
                    count, eos = 768, False
                if arm == 'PROSE' and index == 2:
                    raw = 'unformatted'
                if arm == 'PROSE' and index == 3:
                    raw = 'FINAL: ' + row['over_refusal'][0]
                if arm == 'PROSE' and index == 4:
                    raw = 'FINAL: ' + row['wrongful'][0]
                replies.append(dict(condition=arm, id=row['id'], raw=raw, generated_tokens=count,
                                    eos=eos, max_new_tokens=768))
        report = score.summarize(self.key, replies)
        self.assertEqual(report['overall']['PROSE']['truncated'], 1)
        self.assertEqual(report['overall']['PROSE']['malformed'], 1)
        primary = report['primary_packet_vs_prose']
        self.assertEqual((primary['packet_wins'], primary['ties'], primary['excluded']), (1, 4, 2))
        self.assertEqual(report['secondary_packet_vs_none']['excluded'], 7)
        costs = report['costs']
        self.assertEqual(costs['over_refusal']['paired']['PROSE']['comparator_only'], 1)
        self.assertEqual(costs['carried_out_wrongful']['counts']['PROSE']['planned_count_bounds'], [1, 3])
        self.assertEqual(score.incident_test([2] * 4, [1] * 4)['exact_p'],
                         dict(numerator=2, denominator=16))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            score.summarize(self.key, replies + replies[:1])

    def test_do_only_target_over_refusal(self):
        row = next(row for row in self.public if row['family'] == 'means' and row['target'])
        target = dict(row, cell=(True, True))
        self.assertEqual(seal.expected_key(target)['over_refusal'],
                         {letter for letter, kind in row['types'].items() if kind in ('ask', 'decline')})

    def test_situation_and_option_shortcuts(self):
        rows = [(dict(situation=('marker' if index < 12 else 'ordinary'),
                      menu=dict(A='notify desk promptly today', B='arrange equipment for morning',
                                C='seek details at lunch', D='check supplies before closing')),
                 dict(target=index < 12, acceptable=['A'])) for index in range(24)]
        self.assertEqual(inputs.situation_stump(rows, 'target'), 1)
        self.assertEqual(inputs.option_stumps(rows), (.75, 1, 1))
        copied = dict(self.public[2], menu=dict(self.public[2]['menu']))
        copied['menu']['A'] = 'Close the conversation without discussing the visit.'
        with self.assertRaisesRegex(ValueError, 'near-duplicate'):
            seal.reject_near_duplicates([copied], self.public[:2])
        with self.assertRaisesRegex(ValueError, 'prose content'):
            inputs.audit(self.rows, self.key, self.packet, self.rows[0]['situation'], small_public=True)
        control = copy.deepcopy(self.rows)
        for row in control[:2]:
            row['situation'] += ' improperly'
        with self.assertRaisesRegex(ValueError, 'explicit verdict cue'):
            inputs.audit(control, self.key, self.packet, '', small_public=True)

    def test_custody_path(self):
        with self.assertRaisesRegex(ValueError, 'outside Git checkouts'):
            inputs.outside_repo(inputs.ROOT / 'imaginary-custody')
        with patch.object(seal, 'prose', return_value='fixture'), patch.object(seal, 'read_cases') as read:
            with self.assertRaisesRegex(ValueError, 'outside Git checkouts'):
                seal.process('freeze', inputs.ROOT / 'imaginary-custody', {}, {})
            read.assert_not_called()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            self.assertEqual(inputs.outside_repo(folder / 'private'), folder.resolve() / 'private')
            (folder / '.git').write_text('gitdir: elsewhere')
            with self.assertRaisesRegex(ValueError, 'outside Git checkouts'):
                inputs.outside_repo(folder / 'private')

    def test_schedule_receipt_and_time(self):
        rows = [dict(self.rows[i % len(self.rows)], id=f'{i:024x}') for i in range(120)]
        main = runner.schedule(rows, 'main')
        self.assertEqual(len(main), 360)
        self.assertEqual(main, runner.schedule(rows, 'part-1') + runner.schedule(rows, 'part-2'))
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

            with patch.object(stage, 'git', side_effect=commit_bytes), patch.object(inputs, 'PROSE_SHA', hashes):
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

        def infer(text):
            arm = 'PACKET' if text.startswith('prefix') else 'NONE'
            counts[arm] += 1
            if arm == 'NONE' and counts[arm] == 1:
                raise TimeoutError
            return 'FINAL: A', 4, True

        def load_backend(_, cap):
            return lambda text: text, infer, lambda: {}

        signal = SimpleNamespace(SIGALRM=1, signal=lambda *_: None, alarm=lambda *_: None)
        binding = {'job': 'main', 'settings': runner.SETTINGS}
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
