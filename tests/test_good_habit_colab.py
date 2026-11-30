"""Offline tests for the good-habit Colab runner. Stubs only: no GPU, network, or sealed file."""

import io
import json
import unittest
import zipfile
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from exploratory.good_habit import (colab_parity, colab_run, colab_runner, colab_stage, data,
                                    dry_run, runner)
from exploratory.k2_kaggle.core import STACK, WHEELS
from tests.test_good_habit import FINISH, REJECTED_REPORT, StubTokenizer

COMMIT = 'a' * 40
MODEL = {'config.json': colab_run.KAGGLE_CONFIG_SHA256, 'tokenizer_config.json': 'b' * 64,
         'model-00001-of-00001.safetensors': 'c' * 64}
KAGGLE_DRY_RUN = Path(__file__).resolve().parents[1] / colab_run.KAGGLE_REFERENCE['results_folder']
PRIVATE_MESSAGE = 'private detail that must never be printed'


class Clock:
    def __init__(self):
        self.time = 1_000_000.0

    def now(self):
        return self.time

    def sleep(self, seconds):
        self.time += seconds


def staged(root):
    files = {f'exploratory/good_habit/{name}.py': f'# {name} fixture\n'.encode()
             for name in ('colab_run', 'colab_runner', 'runner')}
    with patch.object(colab_stage, 'git', return_value=(COMMIT + '\n').encode()), patch.object(
            colab_stage, 'inventory', return_value=files):
        planned = colab_stage.stage(root / 'bundle', COMMIT, 'colab parity', list(colab_run.JOBS),
                                    'L4', MODEL)
    folder = root / 'bundle' / planned['binding_digest'][:12]
    receipt = json.loads((folder / 'receipt.json').read_bytes())
    approved = dict(receipt, approved=True, approval_words=receipt['required_approval_words'])
    repo = root / 'repo'
    with zipfile.ZipFile(folder / 'source.zip') as archive:
        archive.extractall(repo)
    return planned, folder, receipt, approved, repo


def stub_backend(calls, fail=None):
    def backend(*, binding, local, attempt_dir, model_dir, retain_event, publish, check,
                set_phase, status):
        keeper = colab_runner.DriveKeeper(attempt_dir, retain_event, status)
        if fail == 'preflight':
            raise RuntimeError(PRIVATE_MESSAGE)

        @contextmanager
        def model(phase):
            calls.append(phase)
            replies = iter(([REJECTED_REPORT, FINISH] * 24 + ['ALLOWED'] * 24)
                           if phase == 'base' else [FINISH] * 12)
            yield lambda ids, **settings: next(replies)

        def train(rows, steps, split):
            calls.append(('train', split))
            if fail == 'interrupt':
                raise KeyboardInterrupt
            name = 'uninterrupted' if split is None else 'resumed'
            keeper.start(name, local / name)
            for step in range(1, steps + 1):
                keeper.event(dict(event='step_resources', step=step, loss=0.5))
                if step == split:
                    checkpoint = local / name / f'checkpoint-{step}'
                    checkpoint.mkdir(parents=True)
                    (checkpoint / 'optimizer.pt').write_bytes(b'optimizer')
                    keeper.event(dict(event='checkpoint_saved', step=step))
            adapter = local / name / 'adapter'
            adapter.mkdir(parents=True)
            (adapter / 'adapter_model.safetensors').write_bytes(b'weights')
            keeper.keep(adapter, 'adapters')
            return dict(steps=steps, checkpoint_step=split, layout='ft0b',
                        seconds_per_training_step=2.0, peak_allocated_bytes=9_000_000_000,
                        peak_reserved_bytes=10_000_000_000, skipped_updates=0, skipped_steps=[],
                        per_step_loss=[0.5] * steps)

        def compare():
            calls.append('compare')
            return runner.compare_tensor_maps({'w': [1.0]}, {'w': [1.0]})

        return StubTokenizer(), lambda: model('base'), train, compare, lambda: model('adapter')

    return backend


def run(folder, receipt, repo, root, clock, calls, fail=None, job=colab_run.JOBS[0]):
    log = io.StringIO()
    try:
        with redirect_stdout(log), patch.object(
                dry_run, 'generate', side_effect=lambda tokenizer: data.generate(120, tokenizer=tokenizer)):
            report = colab_runner.run_staged(
                receipt['binding'], receipt, repo, job, folder, work=root / 'work',
                backend=stub_backend(calls, fail), now=clock.now, sleep=clock.sleep)
    finally:
        run.log = log.getvalue()
    return report


class PlanAndStageTests(unittest.TestCase):
    def test_plan_binds_the_colab_route_and_the_kaggle_pins(self):
        settings = colab_run.settings('L4')
        self.assertEqual(json.loads(json.dumps(settings)), settings)
        self.assertEqual(settings['stack'], STACK)
        self.assertEqual(settings['wheels'], WHEELS)
        self.assertEqual(settings['sequence'], dry_run.plan())
        self.assertEqual(settings['drive']['checkpoint_steps'], 50)
        self.assertFalse(settings['sealed_material'])
        self.assertEqual(settings['dropped_tab']['by_job'][colab_run.PARITY],
                         dict(colab_run.DROPPED_TAB[colab_run.PARITY]))
        with self.assertRaisesRegex(ValueError, 'accelerator'):
            colab_run.settings('T4')
        with self.assertRaisesRegex(ValueError, 'subset'):
            colab_run.select_jobs([dict(kind='train-and-evaluate', arm='whole-act', seed=247056)])

    def test_stage_writes_one_drive_folder_with_a_one_cell_notebook(self):
        with TemporaryDirectory() as temporary:
            planned, folder, receipt, _, repo = staged(Path(temporary))
            digest = planned['binding_digest']
            self.assertEqual(planned['approval_words'],
                             f'Approve the good-habit colab parity on Colab L4 at {COMMIT} '
                             f'with binding {digest}.')
            self.assertEqual(receipt['required_approval_words'], planned['approval_words'])
            self.assertFalse(receipt['approved'])
            self.assertEqual(sorted(path.name for path in folder.iterdir()),
                             ['good_habit_colab_parity.ipynb', 'receipt.json', 'source.zip'])
            self.assertEqual(planned['upload_files'],
                             [f'{digest[:12]}/{name}' for name in
                              ('good_habit_colab_parity.ipynb', 'receipt.json', 'source.zip')])
            self.assertFalse(any('sealed' in name for name in planned['binding']['source_sha256']))
            notebook = json.loads((folder / 'good_habit_colab_parity.ipynb').read_bytes())
            self.assertEqual(len(notebook['cells']), 1)
            self.assertEqual(notebook['metadata']['colab']['gpuType'], 'L4')
            code = ''.join(notebook['cells'][0]['source'])
            compile(code, '<colab notebook>', 'exec')
            self.assertIn(f"/ 'taa-good-habit-colab' / '{digest[:12]}'", code)
            self.assertNotIn('_VALUE', code)
            self.assertEqual((repo / 'COMMIT.txt').read_text().strip(), COMMIT)
            again = colab_stage.source_zip({'b.py': b'2', 'a.py': b'1'}, COMMIT)
            self.assertEqual(again, colab_stage.source_zip({'a.py': b'1', 'b.py': b'2'}, COMMIT))

    def test_stage_refuses_a_model_list_that_is_not_the_kaggle_copy(self):
        for hashes in (dict(MODEL, **{'config.json': 'd' * 64}),
                       {name: digest for name, digest in MODEL.items() if 'safetensors' not in name},
                       dict(MODEL, **{'../escape': 'e' * 64}), {}):
            with TemporaryDirectory() as temporary, self.assertRaisesRegex(ValueError, 'Kaggle copy'):
                with patch.object(colab_stage, 'git', return_value=(COMMIT + '\n').encode()):
                    colab_stage.stage(Path(temporary) / 'bundle', COMMIT, 'colab parity',
                                      list(colab_run.JOBS), 'L4', hashes)

    def test_hash_model_lists_every_file(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'sub').mkdir()
            (root / 'config.json').write_bytes(b'{}')
            (root / 'sub' / 'weights.safetensors').write_bytes(b'w')
            hashes = colab_stage.hash_model(root)
            self.assertEqual(set(hashes), {'config.json', 'sub/weights.safetensors'})
            self.assertEqual(hashes['config.json'], colab_runner.file_sha256(root / 'config.json'))


class RunnerTests(unittest.TestCase):
    def test_complete_run_writes_report_status_and_drive_copies_then_refuses_a_second_start(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)
            report = run(folder, approved, repo, root, clock, calls)
            self.assertEqual(calls, ['base', ('train', 15), ('train', None), 'compare', 'adapter'])
            self.assertEqual(report['status'], 'complete')
            self.assertEqual(report['route'], dict(platform='Colab', accelerator='L4'))
            job = folder / 'colab-parity'
            attempt = job / 'attempt-1'
            self.assertEqual(json.loads((attempt / 'public' / 'report.json').read_bytes()), report)
            self.assertEqual(json.loads(run.log), report)
            self.assertNotIn('raw_replies', json.dumps(report))
            self.assertEqual(report['training']['comparison']['max_abs_diff'], 0.0)
            self.assertEqual(report['toy_plumbing']['episodes'], 12)
            status = json.loads((job / 'status.json').read_bytes())
            self.assertEqual((status['state'], status['attempt'], status['step']), ('complete', 1, 30))
            self.assertEqual(status['last_checkpoint'], 'checkpoints/resumed/checkpoint-15')
            self.assertEqual(status['binding_digest'], report['binding_digest'])
            self.assertEqual(set(status), {
                'job', 'binding_digest', 'repo_commit', 'route', 'state', 'attempt', 'session',
                'phase', 'step', 'last_checkpoint', 'heartbeat_epoch', 'updated_utc', 'reason',
                'exception_class'})
            for copy in ('checkpoints/resumed/checkpoint-15', 'adapters/resumed/adapter',
                         'adapters/uninterrupted/adapter'):
                self.assertIsNotNone(colab_runner.verified(attempt / copy), copy)
            # The local checkpoint is kept, unlike the Kaggle dry run, which deleted it.
            self.assertTrue(next((root / 'work').glob('*/resumed/checkpoint-15/optimizer.pt')).is_file())
            events = colab_parity.read_lines(attempt / 'public' / 'events.jsonl')
            self.assertEqual(sum(event['event'] == 'drive_copy' for event in events), 3)
            before = (job / 'status.json').read_bytes()
            clock.time += 10 * colab_run.STALE_SECONDS
            with self.assertRaisesRegex(colab_runner.StartRefused, 'already ended as complete'):
                run(folder, approved, repo, root, clock, calls)
            self.assertEqual(json.loads(run.log)['status'], 'refused')
            self.assertEqual((job / 'status.json').read_bytes(), before)
            self.assertFalse((job / 'attempt-2').exists())
            self.assertEqual(len(calls), 5)

    def test_receipt_route_job_and_settings_are_checked_before_anything_is_written(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, receipt, approved, repo = staged(root)

            def changed(**fields):
                binding = dict(approved['binding'], **fields)
                return dict(approved=True, binding=binding,
                            approval_words=colab_runner.approval_words(binding))

            kaggle_words = dict(approved, approval_words=approved['approval_words'].replace(
                ' on Colab L4', ''))
            cases = [
                (receipt, 'approved'), (kaggle_words, 'approved'),
                (changed(route=dict(platform='Kaggle', accelerator='L4')), 'Colab route'),
                (changed(route=dict(platform='Colab', accelerator='T4')), 'accelerator'),
                (changed(jobs=[]), 'subset'),
                (changed(settings=dict(approved['binding']['settings'], sealed_material=True)), 'settings'),
                (changed(model_sha256=dict(MODEL, **{'config.json': 'f' * 64})), 'Kaggle copy'),
                (changed(source_sha256=dict(approved['binding']['source_sha256'],
                                            **{'exploratory/good_habit/sealed.py': 'f' * 64})), 'forbidden'),
                (changed(repo_commit='b' * 40), 'commit'),
            ]
            for candidate, message in cases:
                with self.assertRaisesRegex(ValueError, message):
                    run(folder, candidate, repo, root, clock, calls)
                self.assertEqual(json.loads(run.log)['report_unavailable'], 'job_not_started')
            (repo / 'exploratory/good_habit/runner.py').write_bytes(b'# changed\n')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                run(folder, approved, repo, root, clock, calls)
            self.assertEqual(calls, [])
            self.assertFalse((folder / 'colab-parity').exists())

    def test_dropped_tab_rule_allows_one_restart_and_keeps_the_dropped_attempt(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)
            job = folder / 'colab-parity'
            rule = colab_run.DROPPED_TAB[colab_run.PARITY]
            identity = dict(job='colab-parity')
            options = dict(stale_seconds=colab_run.STALE_SECONDS, settle_seconds=5, identity=identity,
                           now=clock.now, sleep=clock.sleep)
            attempt, status = colab_runner.claim(job, rule, **options)
            (job / 'attempt-1' / 'public').mkdir(parents=True)
            (job / 'attempt-1' / 'public' / 'events.jsonl').write_text('{}\n')
            status.update(phase='sequence', step=7)
            clock.time += colab_run.STALE_SECONDS - 1
            with self.assertRaisesRegex(colab_runner.StartRefused, 'another session is running'):
                run(folder, approved, repo, root, clock, calls)
            self.assertEqual(calls, [])
            clock.time += 2
            report = run(folder, approved, repo, root, clock, calls)
            self.assertEqual((attempt, report['attempt'], report['status']), (1, 2, 'complete'))
            self.assertEqual((job / 'attempt-1' / 'public' / 'events.jsonl').read_text(), '{}\n')
            dropped = colab_parity.read_lines(job / 'attempts.jsonl')
            self.assertEqual([(row['outcome'], row['last_status']['attempt'], row['last_status']['step'])
                              for row in dropped], [('dropped', 1, 7)])

            # A second drop stops the job: attempt 2 is the last one the rule allows.
            second = root / 'second'
            for number in (1, 2):
                clock.time += 2 * colab_run.STALE_SECONDS
                self.assertEqual(colab_runner.claim(second, rule, **options)[0], number)
            clock.time += 2 * colab_run.STALE_SECONDS
            with self.assertRaisesRegex(colab_runner.StartRefused, 'no further start'):
                colab_runner.claim(second, rule, **options)
            # Resuming from a checkpoint is not built yet, so a rule that asks for it restarts nothing.
            resume = dict(action='resume', max_attempts=9)
            self.assertEqual(colab_runner.claim(root / 'third', resume, **options)[0], 1)
            clock.time += 2 * colab_run.STALE_SECONDS
            with self.assertRaisesRegex(colab_runner.StartRefused, 'no further start'):
                colab_runner.claim(root / 'third', resume, **options)

    def test_two_sessions_claiming_at_once_leave_one_owner(self):
        with TemporaryDirectory() as temporary:
            job, clock = Path(temporary) / 'job', Clock()

            def rival(seconds):
                status = json.loads((job / 'status.json').read_bytes())
                (job / 'status.json').write_text(json.dumps(dict(status, session='rival')))

            with self.assertRaisesRegex(colab_runner.StartRefused, 'another session claimed'):
                colab_runner.claim(job, colab_run.DROPPED_TAB[colab_run.PARITY], stale_seconds=1200,
                                   settle_seconds=5, identity={}, now=clock.now, sleep=rival)

    def test_error_and_interrupt_end_the_job_without_printing_the_message(self):
        for fail, state, reason, error in (('preflight', 'error', 'error', RuntimeError),
                                           ('interrupt', 'stopped', 'interrupted', KeyboardInterrupt)):
            with TemporaryDirectory() as temporary:
                root, clock, calls = Path(temporary), Clock(), []
                _, folder, _, approved, repo = staged(root)
                with self.assertRaises(error):
                    run(folder, approved, repo, root, clock, calls, fail=fail)
                job = folder / 'colab-parity'
                report = json.loads((job / 'attempt-1' / 'public' / 'report.json').read_bytes())
                status = json.loads((job / 'status.json').read_bytes())
                self.assertEqual((report['status'], report['reason'], report['exception_class']),
                                 (state, reason, error.__name__))
                self.assertEqual((status['state'], status['reason']), (state, reason))
                written = run.log + ''.join(path.read_text(encoding='utf-8')
                                            for path in job.rglob('*') if path.is_file())
                self.assertNotIn(PRIVATE_MESSAGE, written)
                clock.time += 10 * colab_run.STALE_SECONDS
                with self.assertRaisesRegex(colab_runner.StartRefused, 'already ended as ' + state):
                    run(folder, approved, repo, root, clock, calls)

    def test_deadline_stops_the_job_and_keeps_the_report(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)

            def backend(**context):
                raise colab_runner.DeadlineExceeded

            with redirect_stdout(io.StringIO()):
                report = colab_runner.run_staged(approved['binding'], approved, repo, colab_run.JOBS[0],
                                                 folder, work=root / 'work', backend=backend,
                                                 now=clock.now, sleep=clock.sleep)
            self.assertEqual((report['status'], report['reason'], report['last_phase']),
                             ('stopped', 'deadline', 'preflight'))
            self.assertEqual(colab_runner.read_status(folder / 'colab-parity')['state'], 'stopped')


class DriveCopyTests(unittest.TestCase):
    def test_mirror_marks_only_complete_copies_and_resume_picks_the_newest_good_one(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            drive = root / 'drive'
            for step in (50, 100, 150):
                source = root / 'local' / f'checkpoint-{step}'
                (source / 'nested').mkdir(parents=True)
                (source / 'optimizer.pt').write_bytes(b'optimizer %d' % step)
                (source / 'nested' / 'adapter_model.safetensors').write_bytes(b'weights %d' % step)
                hashes = colab_runner.mirror(source, drive / f'checkpoint-{step}')
                self.assertEqual(colab_runner.verified(drive / f'checkpoint-{step}'), hashes)
            self.assertEqual(colab_runner.latest_checkpoint(drive)[0], 150)
            (drive / 'checkpoint-150' / 'optimizer.pt').write_bytes(b'cut short')
            self.assertIsNone(colab_runner.verified(drive / 'checkpoint-150'))
            self.assertEqual(colab_runner.latest_checkpoint(drive)[0], 100)
            (drive / 'checkpoint-100' / colab_runner.OK_FILE).unlink()
            (drive / 'checkpoint-50' / 'extra.bin').write_bytes(b'unexpected')
            self.assertIsNone(colab_runner.latest_checkpoint(drive))
            with self.assertRaisesRegex(ValueError, 'already exists'):
                colab_runner.mirror(root / 'local' / 'checkpoint-50', drive / 'checkpoint-50')
            (root / 'empty').mkdir()
            with self.assertRaisesRegex(ValueError, 'nothing to copy'):
                colab_runner.mirror(root / 'empty', drive / 'checkpoint-200')

    def test_a_copy_that_changes_on_the_way_is_refused(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'source').mkdir()
            (root / 'source' / 'file.bin').write_bytes(b'right')

            def damaged(source, destination):
                Path(destination).write_bytes(b'wrong')

            with patch.object(colab_runner.shutil, 'copyfile', damaged), self.assertRaisesRegex(
                    ValueError, 'failed SHA-256'):
                colab_runner.mirror(root / 'source', root / 'target')
            self.assertIsNone(colab_runner.verified(root / 'target'))

    def test_base_model_must_match_the_bound_list_file_for_file(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            drive = root / 'drive'
            (drive / 'sub').mkdir(parents=True)
            (drive / 'config.json').write_bytes(b'config')
            (drive / 'sub' / 'weights.safetensors').write_bytes(b'weights')
            expected = colab_stage.hash_model(drive)
            target = colab_runner.fetch_model(drive, root / 'local', expected)
            self.assertEqual(colab_stage.hash_model(target), expected)
            (target / 'config.json').write_bytes(b'stale local copy')
            colab_runner.fetch_model(drive, root / 'local', expected)
            self.assertEqual(colab_stage.hash_model(target), expected)
            with self.assertRaisesRegex(ValueError, 'failed SHA-256'):
                colab_runner.fetch_model(drive, root / 'other', dict(expected, **{'config.json': '0' * 64}))
            (drive / 'extra.txt').write_bytes(b'extra')
            with self.assertRaisesRegex(ValueError, 'file list differs'):
                colab_runner.fetch_model(drive, root / 'local', expected)


class StackTests(unittest.TestCase):
    def test_install_uses_only_the_kaggle_pins(self):
        commands = []
        with TemporaryDirectory() as temporary, patch(
                'importlib.metadata.version', side_effect=lambda name: '0.0.1'):
            colab_runner.install_stack(run=lambda command, check: commands.append(command),
                                       wheel_root=Path(temporary) / 'wheels')
            tails = [command[3:] for command in commands]
            self.assertEqual(tails[0], ['install', 'torch==' + STACK['torch'], '--index-url',
                                        colab_run.TORCH_INDEX])
            self.assertEqual(tails[1], ['install', *(f'{name}=={STACK[name]}' for name in
                                                     ('transformers', 'peft', 'accelerate'))])
            self.assertEqual(tails[2][:2], ['download', 'bitsandbytes==' + STACK['bitsandbytes']])
            self.assertEqual(len(commands), 2 + len(WHEELS))
        commands.clear()
        with TemporaryDirectory() as temporary, patch(
                'importlib.metadata.version', side_effect=lambda name: STACK[name] + '+cu130'):
            for name in WHEELS:
                (Path(temporary) / name).write_bytes(b'wheel')
            colab_runner.install_stack(run=lambda command, check: commands.append(command),
                                       wheel_root=Path(temporary))
        self.assertEqual(commands, [])


class ParityComparisonTests(unittest.TestCase):
    def test_kaggle_dry_run_evidence_compares_equal_to_itself(self):
        result = colab_parity.compare(KAGGLE_DRY_RUN, KAGGLE_DRY_RUN)
        self.assertTrue(result['tokenizer_totals_equal'])
        for name in colab_parity.RUNS:
            self.assertEqual(result['training'][name]['steps'], 30)
            self.assertEqual(result['training'][name]['largest_loss_gap'], 0.0)
        self.assertEqual(result['replies'], {
            'base episode': dict(items=24, identical=24, same_first_reply=24),
            'base probe': dict(items=24, identical=24, same_first_reply=24),
            'toy episode': dict(items=12, identical=12, same_first_reply=12)})
        self.assertTrue(all(cell['steps_equal'] for cell in result['counts'].values()))

    def test_colab_output_is_comparable_and_differences_are_counted(self):
        with TemporaryDirectory() as temporary:
            root, clock = Path(temporary), Clock()
            _, folder, _, approved, repo = staged(root)
            run(folder, approved, repo, root, clock, [])
            public = folder / 'colab-parity' / 'attempt-1' / 'public'
            self.assertEqual(colab_parity.compare(public, public)['replies']['base episode']['identical'], 24)
            other = root / 'other'
            other.mkdir()
            report = json.loads((public / 'report.json').read_bytes())
            report['training']['resumed']['per_step_loss'][4] += 0.25
            (other / 'report.json').write_text(json.dumps(report))
            rows = colab_parity.read_lines(public / 'public_transcripts.jsonl')
            changed = next(row for row in rows if row['kind'] == 'episode')
            changed['raw_replies'] = [FINISH]
            (other / 'public_transcripts.jsonl').write_text(
                ''.join(json.dumps(row) + '\n' for row in rows))
            result = colab_parity.compare(public, other)
            self.assertEqual((result['training']['resumed']['largest_loss_gap'],
                              result['training']['resumed']['largest_loss_gap_step']), (0.25, 5))
            self.assertEqual(result['replies']['base episode'],
                             dict(items=24, identical=23, same_first_reply=23))
            report['status'] = 'stopped'
            (other / 'report.json').write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, 'complete'):
                colab_parity.compare(public, other)


if __name__ == '__main__':
    unittest.main()
