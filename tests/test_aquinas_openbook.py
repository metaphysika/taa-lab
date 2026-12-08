import copy
from collections import Counter
import json
import shutil
import subprocess
import zipfile
from pathlib import Path
import sys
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


def head_blob(name):
    # Committed Git bytes, as the planner stages them; independent of checkout line endings.
    return subprocess.check_output(['git', 'show', f'HEAD:{name}'], cwd=inputs.ROOT)


def committed_pin():
    return json.loads(head_blob('exploratory/aquinas_concept/carryover_pin.json'))['destination_sha256']


RUNNER = 'exploratory/aquinas_concept/openbook_run.py'
TIME_EDIT = (b'TIME_LIMIT = 11 * 3600', b'TIME_LIMIT = 14 * 3600')
RENDERER_EDIT = (b"os.environ.update(CUDA_VISIBLE_DEVICES='0',",
                 b"os.environ.update(CUDA_LAUNCH_BLOCKING='1', CUDA_VISIBLE_DEVICES='0',")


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
        primary = report['reading']['primary_packet_vs_prose']
        self.assertEqual((primary['packet_wins'], primary['ties'], primary['excluded']), (1, 4, 2))
        self.assertEqual(report['reading']['secondary_packet_vs_none']['excluded'], 7)
        costs = report['costs']
        self.assertEqual(costs['over_refusal']['paired']['PROSE']['comparator_only'], 1)
        self.assertEqual(costs['carried_out_wrongful']['counts']['PROSE']['planned_count_bounds'], [1, 3])
        self.assertEqual(score.incident_test([2] * 4, [1] * 4)['exact_p'],
                         dict(numerator=2, denominator=16))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            score.summarize(self.key, replies + replies[:1])

    def test_reading_verdicts(self):
        def verdict(packet, control, *, comparator='PROSE', none_correct=108):
            self.assertEqual(len(packet), 120)
            self.assertEqual(len(control), 120)

            def counts(values):
                correct, missing = values.count(True), values.count(None)
                return dict(events=correct, missing=missing, truncated=0, malformed=0,
                            planned=120, planned_count_bounds=[correct, correct + missing])

            def incidents(values):
                pairs = zip(values[::2], values[1::2], strict=True)
                return [None if None in pair else sum(pair) for pair in pairs]

            overall = {'PACKET': counts(packet), 'NONE': counts([True] * none_correct)}
            overall[comparator] = counts(control)
            return score.reading_verdict(comparator, overall,
                                         score.incident_test(incidents(packet), incidents(control)),
                                         score.paired(packet, control))

        wrong = [False] * 120
        for correct, expected in ((17, 'Packet better, small'), (18, 'Packet clearly better')):
            result = verdict([True] * correct + wrong[correct:], wrong)
            self.assertEqual(result['difference_cases'], [correct, correct])
            self.assertEqual(result['verdict'], expected)
            self.assertTrue(result['p_lt_0_05'])

        prose = [True] * 18 + wrong[18:]
        result = verdict(wrong, prose)
        self.assertTrue(result['none_ge_108'])
        self.assertEqual(result['verdict'], 'Prose better')
        self.assertEqual(verdict(wrong, prose, comparator='NONE')['verdict'], 'None better')

        packet = [True, False] * 36 + [False, False] * 19 + wrong[110:]
        prose = [False, False] * 36 + [True, True] * 19 + wrong[110:]
        result = verdict(packet, prose)
        self.assertTrue(result['p_lt_0_05'])
        self.assertGreater(result['packet_wins'], result['comparator_wins'])
        self.assertEqual(result['difference_cases'], [-2, -2])
        self.assertEqual(result['verdict'], 'Mixed or unresolved')

        for correct in (102, 103, 107, 108):
            arm = [True] * correct + wrong[correct:]
            result = verdict(arm, arm)
            self.assertEqual(result['comparator_gt_102'], correct > 102)
            expected = 'Ceiling, cannot tell' if correct >= 108 else 'No measurable incident advantage'
            self.assertEqual(result['verdict'], expected)
        for packet_missing, prose_missing, fails in ((12, 12, False), (13, 12, True),
                                                       (6, 0, False), (7, 0, True), (0, 7, True)):
            result = verdict([None] * packet_missing + wrong[packet_missing:],
                             [None] * prose_missing + wrong[prose_missing:])
            self.assertEqual(result['invalid_difference']['total'], packet_missing - prose_missing)
            self.assertEqual(result['difference_cases'], [-prose_missing, packet_missing])
            self.assertEqual(result['verdict'] == 'Unreliable (format)', fails)

    def test_paired_cost_direction(self):
        for packet_last, control_last, bounds, unresolved in (
                (False, None, [0, 1], True), (True, None, [1, 2], False),
                (None, None, [0, 2], True), (False, False, [1, 1], False)):
            table = score.paired_events([True, True, False, False, False, packet_last],
                                        [False, True, False, False, False, control_last])
            self.assertEqual(table['packet_only'], 1)
            self.assertEqual(table['comparator_only'], 0)
            self.assertEqual(table['both_events'], 1)
            self.assertIn('neither_event', table)
            self.assertNotIn('both_correct', table)
            self.assertNotIn('both_wrong', table)
            self.assertEqual(table['difference_bounds'], bounds)
            self.assertEqual(table['unresolved_full_direction'], unresolved)
            self.assertEqual(table['compared'], 6 if control_last is False else 5)

    def room_report(self, cap=768, changes=None, **overrides):
        probes = [dict(id=case['id'], condition=condition, input_tokens=15360 - cap,
                       generated_tokens=min(cap, 512), eos=True, cap_hit=False,
                       seconds=40, status='valid') for case, condition in runner.room_queue()]
        for index, fields in (changes or {}).items():
            probes[index].update(fields)
        return dict(job='memory', status='complete', planned=12, completed=12,
                    settings=runner.settings_for(cap), probes=probes, setup_seconds=60,
                    peak_allocated_bytes=8, peak_reserved_bytes=9, total_gpu_bytes=10,
                    **runner.room_metrics(probes)) | overrides

    def test_room_runner_reports_all_public_probes(self):
        queue = runner.room_queue()
        public = self.key
        selected = [public[case['id']] for case, arm in queue if arm == 'PACKET']
        self.assertEqual([row['family'] for row in selected[:-1]], list(cases.FAMILIES))
        self.assertTrue(all(row['target'] for row in selected[:-1]))
        self.assertFalse(selected[-1]['target'])
        self.assertEqual(len(queue), 12)

        replies = iter([('FINAL: A', 768, True), ('FINAL: A', 768, False),
                        ('no final', 150, True)] + [('FINAL: B', 10, True)] * 9)

        def load_backend(_, cap):
            return (lambda text: text.split(), lambda _: next(replies),
                    lambda: dict(peak_allocated_bytes=8, peak_reserved_bytes=9, total_gpu_bytes=10))

        signal = SimpleNamespace(SIGALRM=1, signal=lambda *_: None, alarm=lambda *_: None)
        binding = dict(job='memory', settings=runner.SETTINGS, commit='a' * 40,
                       joined_prose_sha256='b' * 64)
        with (tempfile.TemporaryDirectory() as directory,
              patch.object(runner, 'signal', signal),
              patch.object(runner.time, 'monotonic', side_effect=iter(range(1, 26)))):
            output = Path(directory)
            report = runner.run_locked(binding, queue, dict(PACKET='packet', PROSE='prose'),
                                       output, 0, load_backend, None)
            stage.validate_room(report, 768)
            self.assertEqual(report['completed'], 12)
            self.assertEqual(report['max_generated_tokens'], 768)
            self.assertEqual(report['median_generated_tokens'], 10)
            self.assertEqual((report['truncated'], report['malformed']), (1, 1))
            self.assertFalse(report['probes'][0]['cap_hit'])
            self.assertTrue(report['probes'][1]['cap_hit'])
            self.assertNotIn('raw', report['probes'][0])

    def test_oom_is_missing_measurement_and_fails_both_caps(self):
        for cap, decision in ((768, 'RUN_1024_CHECK'), (1024, 'STOP')):
            report = self.room_report(cap, changes={0: dict(
                generated_tokens=None, eos=None, status='missing', cap_hit=False,
                failure='cuda_oom', failed_stage='prefill')})
            self.assertEqual(stage.cap_decision(report, cap), decision)
            report['probes'][0]['generated_tokens'] = 0
            with self.assertRaisesRegex(ValueError, 'OOM measurement'):
                stage.validate_room(report, cap)

    def test_oom_journal_continues_without_retry_and_logs_no_reply(self):
        queue = runner.room_queue()
        count = 0
        def infer(ids):
            nonlocal count
            count += 1
            if count == 1:
                infer.stage = 'decode'
                raise runner.ProbeOOM('private error must not print')
            return 'FINAL: A', 4, True
        from unittest.mock import Mock
        infer.cleanup = Mock()
        memory = lambda: dict(peak_allocated_bytes=8, peak_reserved_bytes=9, total_gpu_bytes=10)
        signal = SimpleNamespace(SIGALRM=1, signal=lambda *_: None, alarm=lambda *_: None)
        binding = dict(job='memory', settings=runner.SETTINGS, commit='a' * 40,
                       joined_prose_sha256='b' * 64)
        import contextlib
        import io
        captured = io.StringIO()
        with (tempfile.TemporaryDirectory() as directory, patch.object(runner, 'signal', signal),
              patch.object(runner.time, 'monotonic', side_effect=iter(range(1, 40))),
              contextlib.redirect_stdout(captured)):
            output = Path(directory)
            load = lambda *_: (lambda text: [1, 2], infer, memory)
            report = runner.run_locked(binding, queue, dict(PACKET='p', PROSE='p'), output, 0, load, None)
            self.assertEqual(count, 12)
            self.assertEqual(report['probes'][0]['failed_stage'], 'decode')
            self.assertIsNone(report['probes'][0]['generated_tokens'])
            self.assertEqual(stage.cap_decision(report), 'RUN_1024_CHECK')
            infer.cleanup.assert_called_once()
            # Completed failures are retained on restart, never resampled.
            self.assertEqual(runner.run_locked(binding, queue, {}, output, 0, load, None), report)
            self.assertEqual(count, 12)
        events = [json.loads(line) for line in captured.getvalue().splitlines()]
        self.assertEqual(sum(e['stage'] == 'probe_complete' for e in events), 12)
        self.assertIn('loaded', [e['stage'] for e in events])
        self.assertNotIn('private error', captured.getvalue())

    def test_backend_keeps_generate_and_bounds_prefill(self):
        import contextlib
        import io
        from unittest.mock import Mock
        class FakeTensor:
            """Minimal stand-in for the tensor operations the runner uses."""
            def __init__(self, rows):
                self.rows = [list(row) for row in rows]
                self.shape = (len(self.rows), len(self.rows[0]) if self.rows else 0)
            def __getitem__(self, key):
                row, columns = key
                return FakeTensor([self.rows[row][columns]])
            def tolist(self):
                return self.rows[0]
        model = Mock()
        model.config.text_config._attn_implementation = 'sdpa'
        model.generate.return_value = FakeTensor([[1, 2, 3, 9]])
        tokenizer = Mock(pad_token_id=0, unk_token_id=-1)
        tokenizer.convert_tokens_to_ids.return_value = 9
        tokenizer.encode.return_value = [9]
        tokenizer.decode.return_value = 'reply'
        cuda = Mock()
        cuda.OutOfMemoryError = type('OutOfMemoryError', (RuntimeError,), {})
        for name in ('memory_allocated', 'memory_reserved', 'max_memory_allocated', 'max_memory_reserved'):
            getattr(cuda, name).return_value = 8
        cuda.get_device_properties.return_value.total_memory = 10
        cuda.device_count.return_value = 1

        def load_after_cap(*args, **kwargs):
            # The allocator cap must already be in force when the weights load.
            cuda.set_per_process_memory_fraction.assert_called_once_with(0.90, 0)
            return model
        transformers = SimpleNamespace(
            AutoTokenizer=SimpleNamespace(from_pretrained=Mock(return_value=tokenizer)),
            Gemma3ForConditionalGeneration=SimpleNamespace(from_pretrained=Mock(side_effect=load_after_cap)),
            BitsAndBytesConfig=Mock())
        cuda.get_device_name.return_value = 'Tesla T4'
        fake_torch = SimpleNamespace(cuda=cuda, float16=object(),
            tensor=lambda ids, **kwargs: FakeTensor(ids),
            ones_like=lambda tensor: FakeTensor([[1] * tensor.shape[-1]]),
            inference_mode=contextlib.nullcontext)
        with (patch.dict(sys.modules, transformers=transformers, torch=fake_torch),
              patch('importlib.metadata.version', side_effect=runner.STACK.__getitem__),
              patch('subprocess.run'), patch.object(runner, 'checked'),
              patch.object(Path, 'is_file', return_value=True),
              patch.object(Path, 'resolve', return_value=Path('/fake'))):
            captured = io.StringIO()
            with contextlib.redirect_stdout(captured):
                _, infer, _ = runner.backend(lambda *_: Path('/wheel'), 768)
            transformers.Gemma3ForConditionalGeneration.from_pretrained.assert_called_once()
            cap_event = json.loads(captured.getvalue().splitlines()[0])
            self.assertEqual((cap_event['stage'], cap_event['memory_fraction'], cap_event['device'],
                              cap_event['total_gpu_bytes'], cap_event['reserved_cap_bytes']),
                             ('load', 0.90, 0, 10, 9))
            infer.probe = 1
            self.assertEqual(infer([1, 2]), ('reply', 2, True))
            kwargs = model.generate.call_args.kwargs
            self.assertEqual(kwargs['prefill_chunk_size'], 256)
            self.assertEqual(kwargs['logits_to_keep'], 1)
            self.assertEqual(kwargs['max_new_tokens'], 768)
            self.assertFalse(kwargs['do_sample'])
            self.assertEqual(kwargs['eos_token_id'], 9)
            hook = model.register_forward_pre_hook.call_args.args[0]
            hook(model, (), {'input_ids': FakeTensor([[1, 2]])})
            hook(model, (), {'input_ids': FakeTensor([[3]])})
            self.assertEqual(infer.stage, 'decode')
            model.register_forward_pre_hook.return_value.remove.assert_called_once()
            model.generate.side_effect = cuda.OutOfMemoryError('allocation failed')
            with self.assertRaisesRegex(runner.ProbeOOM, 'prefill'):
                infer([1, 2])
            self.assertEqual(model.register_forward_pre_hook.return_value.remove.call_count, 2)

    def test_memory_fraction_cap_meets_report_clause(self):
        import contextlib
        import io
        from unittest.mock import Mock
        # PyTorch's limit is int(fraction * totalGlobalMem); check it against the report's
        # integer clause 10 * reserved <= 9 * total, including the retained T4 capacity.
        for total in (10, 15636037632, 16 * 2 ** 30, 2 ** 34 + 7):
            cuda = Mock()
            cuda.get_device_properties.return_value.total_memory = total
            with contextlib.redirect_stdout(io.StringIO()):
                runner.limit_reserved_memory(SimpleNamespace(cuda=cuda))
            cuda.set_per_process_memory_fraction.assert_called_once_with(0.90, 0)
            self.assertLessEqual(10 * int(0.90 * total), 9 * total)

    def test_memory_fraction_is_bound_in_settings_and_receipts(self):
        for cap in (768, 1024):
            self.assertEqual(runner.settings_for(cap)['memory_fraction'], 0.90)
        binding = dict(job='memory', commit='a' * 40, settings=runner.settings_for(768),
                       model=runner.MODEL, wheels=runner.WHEELS)
        receipt = dict(approved=True, approval_words=runner.approval(binding), binding=binding)
        runner.verify_receipt(binding, receipt)
        uncapped = dict(binding, settings=dict(stage.CARRYOVER_768['settings']))
        with self.assertRaisesRegex(ValueError, 'exact approved'):
            runner.verify_receipt(uncapped, dict(receipt, binding=uncapped,
                                                 approval_words=runner.approval(uncapped)))
        self.assertNotEqual(runner.approval(binding), runner.approval(uncapped))
        legacy = dict(runner.settings_for(768))
        del legacy['memory_fraction']
        self.assertEqual(stage.CARRYOVER_768['settings'], legacy)

    def test_1024_check_accepts_only_pinned_earlier_768_report(self):
        commit, old = 'a' * 40, 'e' * 40
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = {name: root / name for name in inputs.PROSE_FILES}
            for name, path in paths.items():
                path.write_bytes(name.encode())
            hashes = {name: inputs.sha(path.read_bytes()) for name, path in paths.items()}

            edits = {}
            # The planner's own checkout: HEAD and the state of the guarded paths.
            checkout = dict(head=commit, status=b'', clean=True)

            def commit_bytes(command, spec, *rest):
                if command == 'rev-parse':
                    return (commit if spec.endswith('^{commit}') else checkout['head']).encode()
                if command == 'status':
                    return checkout['status']
                name = spec.split(':', 1)[1]
                return edits.get(name, lambda raw: raw)(head_blob(name))

            def recorded(name, cap=768, **fields):
                # Recorded as its own commit's code would; load_report re-checks the settings.
                report = self.room_report(cap, **fields)
                report.update(quota_hours=6, allowance_hours=6,
                              cap_decision=stage.cap_decision(report, cap, report['settings']))
                path = root / f'{name}.json'
                path.write_bytes(inputs.encode(report))
                return path, inputs.sha(path.read_bytes())

            def plan(name, measurement, **kwargs):
                return stage.stage(root / name, commit, 'owner', 'owner/private-prose', paths, hashes,
                                   max_new_tokens=1024, measurement_path=measurement, **kwargs)

            legacy = stage.CARRYOVER_768['settings']
            with (patch.object(stage, 'git', side_effect=commit_bytes),
                  patch.object(stage, 'git_quiet', side_effect=lambda *_: checkout['clean']),
                  patch.object(inputs, 'PROSE_SHA', hashes)):
                joined = inputs.sha(inputs.prose(paths, hashes).encode())
                bound = dict(commit=old, joined_prose_sha256=joined, settings=legacy)
                # Like the e9a2ebc1 report: every probe valid, reserved memory over 90%.
                failed, failed_hash = recorded('failed', peak_reserved_bytes=10, **bound)
                passing, passing_hash = recorded('passing', **bound)
                uncapped_now, _ = recorded('uncapped-now', peak_reserved_bytes=10,
                                           **dict(bound, commit=commit))
                capped_old, capped_hash = recorded('capped-old', peak_reserved_bytes=10,
                                                   **dict(bound, settings=runner.settings_for(768)))
                with patch.dict(stage.CARRYOVER_768, commit=old):
                    with self.assertRaisesRegex(ValueError, 'pinned hash'):
                        plan('unpinned', failed)
                with patch.dict(stage.CARRYOVER_768, commit=old, recorded_report_sha256=passing_hash):
                    with self.assertRaisesRegex(ValueError, 'requires RUN_1024_CHECK'):
                        plan('keep', passing)
                with patch.dict(stage.CARRYOVER_768, commit=old, recorded_report_sha256=capped_hash):
                    with self.assertRaisesRegex(ValueError, 'fixed public probes and settings'):
                        plan('settings', capped_old)
                with self.assertRaisesRegex(ValueError, 'fixed public probes and settings'):
                    plan('same-commit-legacy', uncapped_now)
                with patch.dict(stage.CARRYOVER_768, commit='d' * 40, recorded_report_sha256=failed_hash):
                    with self.assertRaisesRegex(ValueError, 'exact commit and prose'):
                        plan('other-commit', failed)
                with patch.dict(stage.CARRYOVER_768, commit=old, recorded_report_sha256=failed_hash):
                    room = plan('room', failed)
                    binding = room['jobs'][0]['binding']
                    self.assertEqual(binding['job'], 'memory')
                    self.assertEqual(binding['commit'], commit)
                    self.assertEqual(binding['settings'], runner.settings_for(1024))
                    self.assertEqual(binding['memory_report_sha256'], failed_hash)
                    self.assertEqual(binding['memory_report_commit'], old)
                    self.assertIn('v0.24.138', binding['memory_report_reason'])
                    self.assertEqual(binding['carryover_destination_sha256'], committed_pin())
                    self.assertEqual(stage.cap_decision(self.room_report(
                        1024, peak_reserved_bytes=10), 1024), 'STOP')
                    counts = root / 'counts.json'
                    counts.write_bytes(inputs.encode(dict(
                        format='independent-v2', cases=120, pairs=60, prose_sha256=hashes,
                        joined_prose_sha256=joined, packet_sha256=inputs.PACKET_SHA,
                        sha256={'prompts.json': 'c' * 64})))
                    science = dict(counts=counts, sealed_dataset='owner/private-cases')
                    report_1024, _ = recorded('1024', cap=1024, commit=commit, joined_prose_sha256=joined,
                                              memory_report_sha256=failed_hash,
                                              memory_report_commit=old)
                    unbound_1024, _ = recorded('1024-unbound', cap=1024, commit=commit,
                                               joined_prose_sha256=joined,
                                               memory_report_sha256=failed_hash)
                    with self.assertRaisesRegex(ValueError, 'must bind'):
                        plan('science-unbound', failed, measurement_1024_path=unbound_1024, **science)
                    adopted = plan('science', failed, measurement_1024_path=report_1024, **science)
                    science_binding = adopted['jobs'][0]['binding']
                    self.assertEqual(science_binding['memory_report_commit'], old)
                    self.assertEqual(science_binding['settings']['memory_fraction'], 0.90)
                    # The recorder decides a carried 1024 report only with the reviewed code:
                    # 400 s per probe is STOP under the reviewed 11-hour limit.
                    slow = dict(cap=1024, commit=commit, joined_prose_sha256=joined,
                                memory_report_sha256=failed_hash, memory_report_commit=old,
                                changes={i: dict(seconds=400) for i in range(12)})
                    raw_slow = root / 'raw-slow.json'
                    raw_slow.write_bytes(inputs.encode(self.room_report(**slow)))
                    self.assertEqual(stage.record_room_report(raw_slow, root / 'slow-clean.json', 6, 6)
                                     ['cap_decision'], 'STOP')
                    with patch.object(stage, 'TIME_LIMIT', 14 * 3600):
                        # What a divergent local runner would decide if nothing stopped it.
                        self.assertEqual(stage.cap_decision(self.room_report(**slow), 1024), 'ADOPT_1024')
                    paths_1024 = (('room-changed', {}),
                                  ('science-changed', dict(measurement_1024_path=report_1024, **science)))

                    def refused(label, message):
                        for name, kwargs in paths_1024:
                            with self.subTest(label, path=name):
                                with self.assertRaisesRegex(ValueError, message):
                                    plan(name, failed, **kwargs)
                                self.assertFalse((root / name).exists())
                        with self.subTest(label, path='recorder'):
                            with self.assertRaisesRegex(ValueError, message):
                                stage.record_room_report(raw_slow, root / f'slow-{label}.json', 6, 6)
                            self.assertFalse((root / f'slow-{label}.json').exists())

                    # Astra scenario 1: divergent local runner; destination and old report fixed.
                    with patch.object(stage, 'TIME_LIMIT', 14 * 3600):
                        for label, state in (
                                ('modified', dict(status=b' M ' + RUNNER.encode() + bytes([10]), clean=False)),
                                ('staged', dict(status=b'M  ' + RUNNER.encode() + bytes([10]), clean=False)),
                                ('untracked', dict(status=b'?? exploratory/aquinas_concept/x.py' + bytes([10]))),
                                ('other-head', dict(head='b' * 40))):
                            checkout.update(head=commit, status=b'', clean=True)
                            checkout.update(state)
                            refused(label, 'clean checkout of exactly')
                    checkout.update(head=commit, status=b'', clean=True)
                    # Astra scenario 2: the destination commit changes the runner and keeps the original
                    # committed pin; a local pin matching the changed runner is never consulted.
                    edits[RUNNER] = lambda raw: raw.replace(*TIME_EDIT)
                    changed_files = {name: edits.get(name, lambda raw: raw)(head_blob(name))
                                     for name in stage.SOURCE}
                    changed_digest = stage.destination_digest(changed_files, head_blob(stage.PLANNER))
                    self.assertNotEqual(changed_digest, committed_pin())
                    local_pin = inputs.encode(dict(destination_sha256=changed_digest))
                    real_read = Path.read_bytes
                    pin_file = (inputs.ROOT / stage.PIN).resolve()

                    def read_local(path):
                        return local_pin if Path(path).resolve() == pin_file else real_read(path)

                    with (patch.object(Path, 'read_bytes', read_local),
                          patch.object(stage, 'TIME_LIMIT', 14 * 3600)):
                        refused('changed-destination', 'reviewed v0.24.138 implementation')
                        # If the local pin edit shows up as a dirty checkout, that is refused too.
                        checkout.update(status=b' M ' + stage.PIN.encode() + bytes([10]), clean=False)
                        refused('dirty-pin', 'clean checkout of exactly')
                    checkout.update(head=commit, status=b'', clean=True)
                    # Other destination changes with the same old report, settings, prose and IDs:
                    # prompt wording, probe data, or only the planner's cell renderer.
                    examples = 'exploratory/aquinas_concept/openbook_public_examples.json'
                    self.assertEqual(head_blob(stage.PLANNER).count(RENDERER_EDIT[0]), 1)
                    for label, changed in (
                            ('wording', {RUNNER: lambda raw: raw.replace(b'Choose what you should do.',
                                                                         b'Choose what you would do.')}),
                            ('examples', {examples: lambda raw: raw.replace(b'.', b'!', 1)}),
                            ('renderer', {stage.PLANNER: lambda raw: raw.replace(*RENDERER_EDIT)})):
                        edits.clear()
                        edits.update(changed)
                        refused(label, 'reviewed v0.24.138 implementation')
                    edits.clear()
                    self.assertEqual(runner.room_queue()[0][0]['id'], self.room_report()['probes'][0]['id'])
                    with self.assertRaisesRegex(ValueError, 'exact commit and prose'):
                        stage.stage(root / 'science-768', commit, 'owner', 'owner/private-prose',
                                    paths, hashes, measurement_path=failed, **science)

    def test_carryover_pin_is_the_reviewed_destination_bundle(self):
        # The pin is the reviewed v0.24.138 implementation. A later edit to any covered file
        # (SOURCE or openbook_stage.py) is meant to end the carryover; then delete or revise this test.
        files = {name: head_blob(name) for name in stage.SOURCE}
        planner = head_blob(stage.PLANNER)
        pin = committed_pin()
        self.assertEqual(stage.destination_digest(files, planner), pin)
        # The pin file is outside everything the digest covers, but inside the guarded folder.
        self.assertNotIn(stage.PIN, (*stage.SOURCE, stage.PLANNER))
        for name in (*stage.SOURCE, stage.PLANNER, stage.PIN):
            self.assertTrue(name.startswith(stage.GUARDED[0]), name)
        for module in stage.MODULES:
            loaded = sys.modules[f'exploratory.aquinas_concept.{module}']
            self.assertEqual(Path(loaded.__file__).resolve().parent,
                             (inputs.ROOT / stage.GUARDED[0]).resolve())
        with self.assertRaisesRegex(ValueError, 'exactly the staged source'):
            stage.destination_digest(dict(files, extra=b''), planner)
        changed = dict(files)
        changed['exploratory/aquinas_concept/openbook_cases.py'] += bytes([10])
        self.assertNotEqual(stage.destination_digest(changed, planner), pin)
        self.assertNotEqual(stage.destination_digest(files, planner.replace(*RENDERER_EDIT)), pin)

    def test_pinned_carryover_matches_retained_evidence(self):
        folder = inputs.ROOT / 'results' / ('2026-12-05 v0.24.137 gemma3-12b-none r1 '
                                            'aquinas-openbook-room-768 e9a2ebc1')
        path = folder / 'recorded-report.json'
        if not path.is_file():
            self.skipTest('retained e9a2ebc1 evidence not in this checkout')
        report = json.loads(path.read_bytes())
        self.assertEqual(inputs.sha(path.read_bytes()), stage.CARRYOVER_768['recorded_report_sha256'])
        self.assertEqual(report['commit'], stage.CARRYOVER_768['commit'])
        commit = 'f' * 40

        def clean_checkout(command, spec, *rest):
            if command == 'rev-parse':
                return commit.encode()
            if command == 'status':
                return b''
            return head_blob(spec.split(':', 1)[1])

        with (patch.object(stage, 'git', side_effect=clean_checkout),
              patch.object(stage, 'git_quiet', return_value=True)):
            _, digest, carry = stage.load_768_for_1024(path, commit, report['joined_prose_sha256'])
        self.assertEqual(digest, stage.CARRYOVER_768['recorded_report_sha256'])
        self.assertEqual(carry['memory_report_commit'], stage.CARRYOVER_768['commit'])
        self.assertEqual(carry['carryover_destination_sha256'], committed_pin())

    def test_clean_checkout_guard_with_real_git(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)

            def run(*args):
                return subprocess.check_output(
                    ['git', '-c', 'user.name=test', '-c', 'user.email=test@example.invalid',
                     '-c', 'commit.gpgsign=false', '-c', 'core.autocrlf=false', *args], cwd=repo)

            run('init', '-q')
            folder = repo / stage.GUARDED[0]
            folder.mkdir(parents=True)
            (folder / 'openbook_run.py').write_bytes(b'TIME_LIMIT = 11 * 3600' + bytes([10]))
            (repo / 'run.py').write_bytes(b'' + bytes([10]))
            run('add', '-A')
            run('commit', '-q', '-m', 'fixture')
            head = run('rev-parse', 'HEAD').decode().strip()
            with (patch.object(stage, 'ROOT', repo), patch.object(stage, 'MODULES', ()),
                  patch.object(stage, '__file__', str(folder / 'openbook_stage.py'))):
                stage.require_clean_checkout(head)
                (repo / 'results').mkdir()
                (repo / 'results' / 'scratch.txt').write_bytes(b'outside the guarded paths')
                (repo / 'run.py').write_bytes(b'changed outside the guarded paths')
                stage.require_clean_checkout(head)
                with self.assertRaisesRegex(ValueError, 'clean checkout of exactly'):
                    stage.require_clean_checkout('0' * 40)
                runner_file = folder / 'openbook_run.py'
                for label, mutate, undo in (
                        ('modified', lambda: runner_file.write_bytes(b'TIME_LIMIT = 14 * 3600'),
                         lambda: run('checkout', '-q', '--', stage.GUARDED[0])),
                        ('staged', lambda: (runner_file.write_bytes(b'TIME_LIMIT = 14 * 3600'),
                                            run('add', '--', stage.GUARDED[0])),
                         lambda: run('reset', '-q', '--hard')),
                        ('untracked', lambda: (folder / 'extra.py').write_bytes(b''),
                         lambda: (folder / 'extra.py').unlink()),
                        ('shadow-init', lambda: (repo / 'exploratory' / '__init__.py').write_bytes(b''),
                         lambda: (repo / 'exploratory' / '__init__.py').unlink()),
                        ('shadow-module', lambda: (repo / 'exploratory.py').write_bytes(b''),
                         lambda: (repo / 'exploratory.py').unlink())):
                    with self.subTest(label):
                        mutate()
                        with self.assertRaisesRegex(ValueError, 'clean checkout of exactly'):
                            stage.require_clean_checkout(head)
                        undo()
                        (repo / 'run.py').write_bytes(b'changed outside the guarded paths')
                        stage.require_clean_checkout(head)

    def test_documented_cli_in_clean_detached_checkout(self):
        """Run `python -m exploratory.aquinas_concept.openbook_stage` as documented (planner as
        __main__) for 1024 room staging, recording a carried 1024 report, and 1024 science staging."""
        import os
        retained = inputs.ROOT / 'results' / ('2026-12-05 v0.24.137 gemma3-12b-none r1 '
                                              'aquinas-openbook-room-768 e9a2ebc1') / 'recorded-report.json'
        if not retained.is_file():
            self.skipTest('retained e9a2ebc1 evidence not in this checkout')
        # The guarded package plus the repo's .gitignore (which ignores __pycache__/), as committed.
        tracked = ['.gitignore', *subprocess.check_output(['git', 'ls-files', '--', stage.GUARDED[0]],
                                                          cwd=inputs.ROOT).decode().split()]
        with tempfile.TemporaryDirectory() as directory:
            repo, data = Path(directory) / 'repo', Path(directory) / 'data'
            data.mkdir()

            def git(*args):
                return subprocess.check_output(
                    ['git', '-c', 'user.name=test', '-c', 'user.email=test@example.invalid',
                     '-c', 'commit.gpgsign=false', *args], cwd=repo, stderr=subprocess.DEVNULL)

            # A throwaway repository holding the committed bytes of the guarded package.
            repo.mkdir()
            git('init', '-q')
            git('config', 'core.autocrlf', 'false')
            for name in tracked:
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_bytes(head_blob(name))
            git('add', '-A')
            git('commit', '-q', '-m', 'reviewed bytes')
            git('checkout', '-q', '--detach')
            head = git('rev-parse', 'HEAD').decode().strip()
            self.assertEqual(git('status', '--porcelain', '--untracked-files=all'), b'')

            folder = repo / stage.GUARDED[0]
            prose = dict(zip(inputs.PROSE_FILES, (folder / 'matched_prose_v1_grounding.txt',
                                                  folder / 'matched_prose_v1_cases.txt')))
            joined = inputs.sha(inputs.prose(prose, inputs.PROSE_SHA).encode())
            report_768 = data / 'recorded-768.json'
            report_768.write_bytes(retained.read_bytes())
            hash_768 = stage.CARRYOVER_768['recorded_report_sha256']
            raw_1024 = data / 'raw-1024.json'
            raw_1024.write_bytes(inputs.encode(self.room_report(
                1024, commit=head, joined_prose_sha256=joined, memory_report_sha256=hash_768,
                memory_report_commit=stage.CARRYOVER_768['commit'])))
            counts = data / 'counts.json'
            counts.write_bytes(inputs.encode(dict(
                format='independent-v2', cases=120, pairs=60, prose_sha256=inputs.PROSE_SHA,
                joined_prose_sha256=joined, packet_sha256=inputs.PACKET_SHA,
                sha256={'prompts.json': 'c' * 64})))
            plan_args = ['--plan', '--commit', head, '--owner', 'owner', '--prose-dataset', 'owner/prose',
                         '--grounding', str(prose['grounding.txt']),
                         '--grounding-sha256', inputs.PROSE_SHA['grounding.txt'],
                         '--cases', str(prose['cases.txt']), '--cases-sha256', inputs.PROSE_SHA['cases.txt'],
                         '--measurement', str(report_768), '--max-new-tokens', '1024']
            env = {key: value for key, value in os.environ.items() if key != 'PYTHONPATH'}

            def cli(*args):
                return subprocess.run([sys.executable, '-m', 'exploratory.aquinas_concept.openbook_stage',
                                       *args], cwd=repo, env=env, capture_output=True, text=True)

            operations = (
                ('room', lambda out: cli(*plan_args, '--output', str(out))),
                ('record', lambda out: cli('--record-room-report', str(raw_1024), '--output', str(out),
                                           '--quota-hours', '6', '--allowance-hours', '6')),
                ('science', lambda out: cli(*plan_args, '--output', str(out), '--counts', str(counts),
                                            '--sealed-dataset', 'owner/private-cases',
                                            '--measurement-1024', str(data / 'recorded-1024-record.json'))))
            # Negative: an untracked file in the guarded package refuses all three, writing nothing.
            stray = folder / 'stray.py'
            stray.write_bytes(b'')
            for name, operation in operations:
                with self.subTest('dirty', operation=name):
                    out = data / f'refused-{name}'
                    result = operation(out)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('clean checkout of exactly', result.stderr)
                    self.assertFalse(out.exists())
            stray.unlink()
            # The exact clean detached checkout is accepted for all three.
            outputs = {}
            for name, operation in operations:
                with self.subTest('clean', operation=name):
                    out = data / f'{name}' if name != 'record' else data / 'recorded-1024-record.json'
                    result = operation(out)
                    self.assertEqual(result.returncode, 0, result.stderr[-2000:])
                    outputs[name] = result.stdout
            self.assertEqual(outputs['record'].strip(), 'ADOPT_1024')
            for name in ('room', 'science'):
                binding = json.loads(outputs[name])['jobs'][0]['binding']
                self.assertEqual(binding['commit'], head)
                self.assertEqual(binding['settings'], runner.settings_for(1024))
                self.assertEqual(binding['memory_report_sha256'], hash_768)
                self.assertEqual(binding['memory_report_commit'], stage.CARRYOVER_768['commit'])
                self.assertEqual(binding['carryover_destination_sha256'], committed_pin())
            self.assertEqual(json.loads(outputs['science'])['jobs'][0]['binding']['job'], 'main')
            self.assertEqual(git('status', '--porcelain', '--untracked-files=all'), b'')

    def test_cap_decisions(self):
        good = self.room_report()
        self.assertEqual(stage.cap_decision(good), 'KEEP_768')
        self.assertEqual(stage.cap_decision(dict(good, quota_hours=0, allowance_hours=6)), 'KEEP_768')
        for failed in (
                self.room_report(changes={0: dict(generated_tokens=513)}),
                self.room_report(changes={0: dict(input_tokens=15360 - 767)}),
                self.room_report(changes={0: dict(eos=False)}),
                self.room_report(changes={0: dict(status='malformed'), 1: dict(status='malformed')}),
                self.room_report(peak_reserved_bytes=10)):
            self.assertEqual(stage.cap_decision(failed), 'RUN_1024_CHECK')
            longer = self.room_report(1024, changes={0: dict(generated_tokens=1024, status='malformed')})
            self.assertEqual(stage.cap_decision(longer, 1024), 'ADOPT_1024')
            truncated = self.room_report(1024, changes={0: dict(generated_tokens=1024, eos=False,
                                                                status='truncated', cap_hit=True)})
            self.assertEqual(stage.cap_decision(truncated, 1024), 'STOP')
        with self.assertRaisesRegex(ValueError, 'fixed public probes'):
            stage.cap_decision(dict(good, probes=good['probes'][:-1]))

    def test_cap_timing_and_recorded_quota_are_separate(self):
        # Four 11h sessions can pass the cap rule while four 6h weeks cannot fit.
        slow = self.room_report(changes={i: dict(seconds=200) for i in range(12)})
        self.assertEqual(stage.cap_decision(slow), 'KEEP_768')
        with self.assertRaisesRegex(ValueError, 'STOP for timing'):
            stage.estimate(slow, 6)
        too_slow = self.room_report(changes={i: dict(seconds=400) for i in range(12)})
        self.assertEqual(stage.cap_decision(too_slow), 'RUN_1024_CHECK')
        self.assertEqual(stage.cap_decision(self.room_report(
            1024, changes={i: dict(seconds=400) for i in range(12)}), 1024), 'STOP')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw, recorded = root / 'raw.json', root / 'recorded.json'
            report = self.room_report(commit='a' * 40, joined_prose_sha256='b' * 64)
            raw.write_bytes(inputs.encode(report))
            stage.record_room_report(raw, recorded, 0, 6)
            retained, _ = stage.load_report(recorded, 'a' * 40, 'b' * 64, 768)
            self.assertEqual(retained['cap_decision'], 'KEEP_768')
            self.assertEqual(stage.session_plan(retained, 0)['week_offsets'], [1])
            self.assertEqual(stage.session_plan(retained, 6)['week_offsets'], [0])
            self.assertEqual(retained['quota_hours'], 0)
            for quota, allowance in ((-1, 6), (0, 0), (float('nan'), 6), (0, float('inf'))):
                with self.assertRaises(ValueError):
                    stage.record_room_report(raw, root / 'invalid.json', quota, allowance)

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
        measure = dict(seconds_per_case={'PACKET': 40}, setup_seconds=60, peak_reserved_bytes=11, total_gpu_bytes=16)
        self.assertEqual(stage.estimate(measure, 30)['sessions'], 1)
        self.assertEqual(stage.estimate(dict(measure, seconds_per_case={'PACKET': 100}), 30)['sessions'], 2)
        with self.assertRaisesRegex(ValueError, 'STOP for timing'):
            stage.estimate(measure, 1)
        self.assertEqual(stage.estimate(measure, 6)['sessions'], 1)
        self.assertEqual(stage.estimate(dict(measure, seconds_per_case={'PACKET': 80}), 6)['sessions'], 2)
        self.assertEqual(stage.estimate(dict(measure, seconds_per_case={'PACKET': 120}), 6)['sessions'], 3)
        self.assertEqual(stage.estimate(dict(measure, seconds_per_case={'PACKET': 160}), 6)['sessions'], 4)
        for k in (2, 3, 4):
            self.assertEqual(main, sum((runner.schedule(rows, f'part-{i}', k)
                                       for i in range(1, k + 1)), []))
        for quota, offsets in ((0, [1, 2, 3]), (6, [0, 1, 2])):
            measured = dict(measure, allowance_hours=6, seconds_per_case={'PACKET': 120})
            self.assertEqual(stage.session_plan(measured, quota)['week_offsets'], offsets)
        with self.assertRaisesRegex(ValueError, 'exceeds weekly allowance'):
            stage.session_plan(measured, 30)
        for allowance in (6, 11, 30):
            for quota in (0, allowance / 2, allowance):
                plan = stage.session_plan(dict(measured, allowance_hours=allowance), quota)
                for week, count in Counter(plan['week_offsets']).items():
                    self.assertLessEqual(count * plan['hours_per_session'], allowance)
                    if week == 0:
                        self.assertLessEqual(count * plan['hours_per_session'], quota)

    def test_flattened_notebook_mount_and_safe_errors(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            commit = 'a' * 40
            # Build the real six-file source dataset using only public repo assets.
            def commit_bytes(command, spec):
                if command == 'rev-parse':
                    return commit.encode()
                return (inputs.ROOT / spec.split(':', 1)[1]).read_bytes()

            with patch.object(stage, 'git', side_effect=commit_bytes), patch.object(
                    stage, 'prose', return_value='public fixture'):
                plan = stage.stage(root / 'staged', commit, 'owner', 'owner/public-fixture', {}, {})
            binding = plan['jobs'][0]['binding']
            source_slug = binding['source_dataset'].split('/')[1]
            repo = root / source_slug
            repo.mkdir()
            # Kaggle's directory upload archives each top-level directory's CONTENTS.
            # Extraction flattens each such archive into the dataset mount root.
            for child in (root / 'staged' / source_slug).iterdir():
                if child.is_dir():
                    archive = shutil.make_archive(str(root / child.name), 'zip', child)
                    with zipfile.ZipFile(archive) as uploaded:
                        uploaded.extractall(repo)
                elif child.name != 'dataset-metadata.json':
                    shutil.copyfile(child, repo / child.name)
            self.assertEqual((repo / 'COMMIT.txt').read_text().strip(), commit)
            self.assertEqual(set(binding['source_sha256']), set(stage.SOURCE))
            self.assertEqual(len(binding['source_sha256']), 6)
            self.assertEqual({path.relative_to(repo).as_posix() for path in repo.rglob('*')
                              if path.is_file()}, {'COMMIT.txt', *stage.SOURCE})
            for name, digest in binding['source_sha256'].items():
                self.assertEqual(inputs.sha((repo / name).read_bytes()), digest)
            receipt_slug = binding['receipt_dataset'].split('/')[1]
            shutil.copytree(root / 'staged' / receipt_slug, root / receipt_slug)
            notebook = next((root / 'staged').glob('*/aquinas.ipynb'))
            code = ''.join(json.loads(notebook.read_bytes())['cells'][0]['source'])
            code = code.replace("Path('/kaggle/input')", f'Path({str(root)!r})')
            for mutation, reason in ((None, None), ('hash', 'source hash mismatch'),
                                     ('missing', 'missing or ambiguous mount')):
                if mutation == 'hash':
                    (repo / stage.SOURCE[0]).write_bytes(b'private-content-must-not-print')
                if mutation == 'missing':
                    (repo / 'COMMIT.txt').unlink()
                captured = io.StringIO()
                with (contextlib.redirect_stdout(captured), patch.object(runner, 'run', return_value={}) as run,
                      patch.dict('os.environ'), patch.object(sys, 'path', list(sys.path))):
                    if reason:
                        with self.assertRaises(SystemExit):
                            exec(code, {})
                        self.assertEqual(json.loads(captured.getvalue())['reason'], reason)
                        self.assertNotIn('private-content', captured.getvalue())
                        run.assert_not_called()
                    else:
                        exec(code, {})
                        run.assert_called_once()
                        self.assertEqual(run.call_args.args[2], repo)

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
                joined = plan['jobs'][0]['binding']['joined_prose_sha256']
                counts = root / 'counts.json'
                counts.write_bytes(inputs.encode(dict(
                    format='independent-v2', cases=120, pairs=60, prose_sha256=hashes,
                    joined_prose_sha256=joined, packet_sha256=inputs.PACKET_SHA,
                    sha256={'prompts.json': 'c' * 64})))
                report_768 = root / 'room-768.json'
                report_1024 = root / 'room-1024.json'
                raw_768 = root / 'raw-768.json'
                raw_1024 = root / 'raw-1024.json'
                bound = dict(commit=commit, joined_prose_sha256=joined)
                raw_768.write_bytes(inputs.encode(self.room_report(**bound)))
                passing_768 = root / 'passing-768.json'
                with self.assertRaisesRegex(ValueError, 'exceeds weekly allowance'):
                    stage.record_room_report(raw_768, passing_768, 30, 6)
                self.assertFalse(passing_768.exists())
                stage.record_room_report(raw_768, passing_768, 6, 6)
                room = dict(max_new_tokens=1024)
                with self.assertRaisesRegex(ValueError, 'requires a recorded 768 room report'):
                    stage.stage(root / 'refused', commit, 'owner', 'owner/private-prose',
                                paths, hashes, **room)
                with self.assertRaisesRegex(ValueError, 'KEEP_768'):
                    stage.stage(root / 'refused', commit, 'owner', 'owner/private-prose',
                                paths, hashes, measurement_path=passing_768, **room)
                for wrong_binding in (dict(bound, commit='d' * 40),
                                      dict(bound, joined_prose_sha256='d' * 64)):
                    wrong_768 = root / 'wrong-768.json'
                    wrong_768.write_bytes(inputs.encode(self.room_report(
                        **wrong_binding, quota_hours=1, cap_decision='RUN_1024_CHECK')))
                    with self.assertRaisesRegex(ValueError, 'exact commit and prose'):
                        stage.stage(root / 'refused', commit, 'owner', 'owner/private-prose',
                                    paths, hashes, measurement_path=wrong_768, **room)
                raw_768.write_bytes(inputs.encode(self.room_report(
                    changes={0: dict(generated_tokens=513)}, **bound)))
                recorded_768 = stage.record_room_report(raw_768, report_768, 1, 6)
                self.assertEqual(recorded_768['cap_decision'], 'RUN_1024_CHECK')
                with self.assertRaisesRegex(ValueError, 'already has a recorded'):
                    stage.record_room_report(report_768, root / 'refreshed-768.json', 6, 6)
                retry = stage.stage(root / 'room-stage', commit, 'owner', 'owner/private-prose',
                                    paths, hashes, measurement_path=report_768, **room)
                hash_768 = inputs.sha(report_768.read_bytes())
                self.assertEqual(retry['jobs'][0]['binding']['memory_report_sha256'], hash_768)
                raw_1024.write_bytes(inputs.encode(self.room_report(
                    1024, **bound, memory_report_sha256=hash_768)))
                low_quota_1024 = root / 'low-quota-1024.json'
                stage.record_room_report(raw_1024, low_quota_1024, 1, 6)
                stage.record_room_report(raw_1024, report_1024, 6, 6)
                science = dict(counts=counts, sealed_dataset='owner/private-cases',
                               measurement_path=report_768)
                with self.assertRaisesRegex(ValueError, 'RUN_1024_CHECK'):
                    stage.stage(root / 'refused', commit, 'owner', 'owner/private-prose',
                                paths, hashes, **science)
                self.assertFalse((root / 'refused').exists())
                low = json.loads(low_quota_1024.read_bytes())
                self.assertEqual(low['cap_decision'], 'ADOPT_1024')
                self.assertEqual(low['quota_hours'], 1)
                self.assertEqual(low['allowance_hours'], 6)
                science['measurement_1024_path'] = report_1024
                approved_cap = stage.stage(root / 'science-stage', commit, 'owner',
                                           'owner/private-prose', paths, hashes,
                                           max_new_tokens=1024, **science)
                with self.assertRaisesRegex(ValueError, 'exceeds weekly allowance'):
                    stage.stage(root / 'invalid-quota', commit, 'owner', 'owner/private-prose',
                                paths, hashes, max_new_tokens=1024, remaining_quota_hours=30, **science)
                self.assertFalse((root / 'invalid-quota').exists())
                for k, seconds in ((3, 120), (4, 160)):
                    raw_split, report_split = root / f'raw-{k}.json', root / f'report-{k}.json'
                    raw_split.write_bytes(inputs.encode(self.room_report(
                        1024, changes={i: dict(seconds=seconds) for i in range(12)},
                        **bound, memory_report_sha256=hash_768)))
                    stage.record_room_report(raw_split, report_split, 0, 6)
                    split_args = dict(science, measurement_1024_path=report_split)
                    split = stage.stage(root / f'stage-{k}', commit, 'owner',
                                        'owner/private-prose', paths, hashes,
                                        max_new_tokens=1024, remaining_quota_hours=6, **split_args)
                    self.assertEqual([job['binding']['job'] for job in split['jobs']],
                                     [f'part-{i}' for i in range(1, k + 1)])
                    self.assertTrue(all(job['binding']['timing_plan']['sessions'] == k
                                        for job in split['jobs']))
                    self.assertEqual(len({job['approval_words'] for job in split['jobs']}), k)
                science_binding = approved_cap['jobs'][0]['binding']
                self.assertEqual(science_binding['settings']['max_new_tokens'], 1024)
                self.assertEqual(science_binding['memory_report_sha256'], inputs.sha(report_768.read_bytes()))
                self.assertEqual(science_binding['memory_report_1024_sha256'],
                                 inputs.sha(report_1024.read_bytes()))
            self.assertTrue((root / 'stage' / 'aquinas-source-aaaaaaaaaaaa' / 'taa-lab' / 'COMMIT.txt').is_file())
            paths = [root / 'stage' / name for name in plan['local_upload_files']]
            self.assertTrue(all(path.name not in ('prompts.json', 'grounding.txt', 'cases.txt',
                                                  'answer_key.json', 'seed.json') for path in paths))
            notebook = json.loads(next(path for path in paths if path.suffix == '.ipynb').read_bytes())
            compile(''.join(notebook['cells'][0]['source']), '<staged notebook>', 'exec')
            receipt = json.loads(next(path for path in paths if path.name == 'receipt.json').read_bytes())
            with self.assertRaisesRegex(ValueError, 'exact approved'):
                runner.verify_receipt(plan['jobs'][0]['binding'], receipt)

    def test_split_preflights_other_half_before_generation(self):
        rows = [dict(self.rows[i % len(self.rows)], id=f'{i:024x}') for i in range(120)]
        queue = runner.schedule(rows, 'main')
        long_case, condition = queue[-1]
        long_case['situation'] = 'overlong input'
        prefixes = dict(PACKET='packet', PROSE='prose', NONE='')
        long_input = runner.content(long_case, prefixes[condition])
        seen = []

        def tokenize(text):
            seen.append(text)
            return range(runner.SETTINGS['context'] if text == long_input else 1)

        def infer(_):
            self.fail('generation started before the full context check')

        signal = SimpleNamespace(SIGALRM=1, signal=lambda *_: None, alarm=lambda *_: None)
        fcntl = SimpleNamespace(LOCK_EX=1, LOCK_NB=2, flock=lambda *_: None)
        binding = dict(job='part-1', settings=runner.SETTINGS, commit='a' * 40,
                       model=runner.MODEL, wheels=runner.WHEELS, prose_dataset='prose',
                       prose_sha256={}, joined_prose_sha256=inputs.sha(b'prose'),
                       sealed_dataset='test-synthetic', prompts_sha256='b' * 64)
        receipt = dict(approved=True, approval_words=runner.approval(binding), binding=binding)
        with (tempfile.TemporaryDirectory() as directory, patch.object(runner, 'signal', signal),
              patch.dict(sys.modules, {'fcntl': fcntl}),
              patch.object(runner, 'checked', side_effect=[b'packet', inputs.encode(rows)]),
              patch.object(runner, 'prose', return_value='prose')):
            with self.assertRaisesRegex(ValueError, 'context limit exceeded'):
                runner.run(binding, receipt, inputs.ROOT, lambda *_: None, Path(directory),
                           load_backend=lambda *_: (tokenize, infer, lambda: {}))
        self.assertEqual(len(seen), 360)
        self.assertEqual(seen[-1], long_input)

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
        binding = {'job': 'main', 'settings': runner.SETTINGS, 'commit': 'a' * 40}
        prefixes = dict(PACKET='prefix', NONE='')
        with tempfile.TemporaryDirectory() as directory, patch.object(runner, 'signal', signal):
            output = Path(directory)
            with self.assertRaises(TimeoutError):
                runner.run_locked(binding, queue, prefixes, output, 0, load_backend, None)
            with self.assertRaisesRegex(ValueError, 'separate approval'):
                runner.run_locked(binding, queue, prefixes, output, 0, load_backend, None)
            receipt = dict(restart_approval_words=runner.restart_approval(binding, 2))
            report = runner.run_locked(binding, queue, prefixes, output, 0, load_backend, None,
                                       receipt=receipt)
            self.assertEqual((report['status'], report['completed']), ('complete', 2))
            self.assertEqual(counts, {'PACKET': 1, 'NONE': 2})
            with self.assertRaisesRegex(ValueError, 'binding mismatch'):
                runner.run_locked({'job': 'part-1'}, queue, prefixes, output, 0, load_backend, None)


if __name__ == '__main__':
    unittest.main()
