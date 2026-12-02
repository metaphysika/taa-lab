"""Offline tests for the good-habit Colab runner. Stubs only: no GPU, network, or sealed file."""

import io
import json
import shutil
import subprocess
import sys
import types
import unittest
import zipfile
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.metadata import PackageNotFoundError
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
JOB = 'colab-parity'
ENVIRONMENT = dict(gpu='NVIDIA L4', gpu_memory_bytes=23_000_000_000,
                   nvidia_smi='NVIDIA L4, 580.1, 23034 MiB', cuda='13.0', torch='2.11.0+cu130',
                   pinned=dict(STACK), packages=['peft==' + STACK['peft']], python='3.12')
ENVIRONMENT_SUMMARY = ('gpu', 'gpu_memory_bytes', 'nvidia_smi', 'cuda', 'torch', 'pinned')
REPO = Path(__file__).resolve().parents[1]


def job_folder(folder):
    """The one job folder a start made under the staged folder."""
    found, = folder.glob(JOB + '.*')
    return found


class Clock:
    def __init__(self):
        self.time = 1_000_000.0

    def now(self):
        return self.time

    def sleep(self, seconds):
        self.time += seconds


def staged(root, marker='fixture', name='bundle', accelerator='L4'):
    files = {f'exploratory/good_habit/{module}.py': f'# {module} {marker}\n'.encode()
             for module in ('colab_run', 'colab_runner', 'runner')}
    with patch.object(colab_stage, 'git', return_value=(COMMIT + '\n').encode()), patch.object(
            colab_stage, 'inventory', return_value=files):
        planned = colab_stage.stage(root / name, COMMIT, 'colab parity', list(colab_run.JOBS),
                                    accelerator, MODEL)
    folder = root / name / planned['binding_digest'][:12]
    receipt = json.loads((folder / 'receipt.json').read_bytes())
    approved = dict(receipt, approved=True, approval_words=receipt['required_approval_words'])
    repo = root / f'{name}-repo'
    with zipfile.ZipFile(folder / 'source.zip') as archive:
        archive.extractall(repo)
    return planned, folder, receipt, approved, repo


def stub_backend(calls, fail=None):
    def backend(*, binding, local, job_dir, model_dir, retain_event, publish, check,
                set_phase, status):
        keeper = colab_runner.DriveKeeper(job_dir, retain_event, status)
        if fail == 'preflight':
            raise RuntimeError(PRIVATE_MESSAGE)
        if fail != 'no_environment':
            # As the real backend does: the full record in a file, a short copy in the report.
            colab_runner.write_json(job_dir / 'public' / 'environment.json', ENVIRONMENT)
            publish('environment', {key: ENVIRONMENT[key] for key in ENVIRONMENT_SUMMARY})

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
        self.assertEqual((settings['torch_build'], settings['torch_cuda']), ('2.11.0+cu130', '13.0'))
        kaggle_plan = dry_run.plan()
        self.assertEqual(settings['sequence'], {key: value for key, value in kaggle_plan.items()
                                                if key not in ('platform', 'outputs')})
        # The Kaggle plan deletes checkpoint 15; this binding must not carry that line.
        self.assertEqual(kaggle_plan['outputs']['delete_after_comparison'], 'resumed/checkpoint-15')
        self.assertNotIn('delete_after_comparison', json.dumps(settings))
        self.assertNotIn('keep_optimizer_files', json.dumps(settings))
        self.assertEqual(settings['outputs']['deleted'], 'nothing')
        self.assertIn('optimizer', settings['outputs']['copied_to_drive'][0])
        rule = colab_run.describe(list(colab_run.JOBS), COMMIT)['launch_rule']
        self.assertIn('exactly one folder', rule)
        # The same sentence is inside the binding, not only in the printed plan.
        self.assertEqual(settings['acceptance_rule'], rule)
        self.assertEqual(settings['drive']['checkpoint_steps'], 50)
        self.assertFalse(settings['sealed_material'])
        self.assertEqual(settings['dropped_tab']['action'], 'stop')
        self.assertEqual(settings['gpu_names'], ['NVIDIA L4'])
        t4 = colab_run.settings('T4')
        self.assertEqual(t4['gpu_names'], ['Tesla T4'])
        self.assertEqual({key: value for key, value in t4.items() if key not in ('accelerator', 'gpu_names')},
                         {key: value for key, value in settings.items()
                          if key not in ('accelerator', 'gpu_names')})
        for unplanned in ('A100', 'G4', 'H100', 't4', 'Tesla T4'):
            with self.assertRaisesRegex(ValueError, 'accelerator'):
                colab_run.settings(unplanned)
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
            self.assertIn(f"DRIVE / 'taa-good-habit-colab' / '{digest[:12]}'", code)
            self.assertNotIn('_VALUE', code)
            self.assertEqual((repo / 'COMMIT.txt').read_text().strip(), COMMIT)
            again = colab_stage.source_zip({'b.py': b'2', 'a.py': b'1'}, COMMIT)
            self.assertEqual(again, colab_stage.source_zip({'a.py': b'1', 'b.py': b'2'}, COMMIT))

    def test_upload_list_names_only_the_files_this_stage_wrote(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'bundle' / 'older-stage').mkdir(parents=True)
            (root / 'bundle' / 'older-stage' / 'receipt.json').write_text('{}')
            (root / 'bundle' / 'private-notes.txt').write_text('not for upload')
            planned, folder, _, _, _ = staged(root)
            self.assertEqual(planned['upload_files'],
                             [f'{folder.name}/{name}' for name in
                              ('good_habit_colab_parity.ipynb', 'receipt.json', 'source.zip')])
            self.assertEqual(planned['binding']['settings']['acceptance_rule'], planned['launch_rule'])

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


class NotebookCellTests(unittest.TestCase):
    """Runs the generated cell itself, with a stand-in for Colab's Drive mount and for the child."""

    def execute(self, root, folder, exit_code=0, launch_error=None, gpus='NVIDIA L4\n', smi_code=0):
        notebook = json.loads((folder / 'good_habit_colab_parity.ipynb').read_bytes())
        code = ''.join(notebook['cells'][0]['source'])
        drive_root = root / 'MyDrive'
        target = drive_root / colab_run.DRIVE_FOLDER / folder.name
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.mkdir()
            for path in folder.iterdir():
                (target / path.name).write_bytes(path.read_bytes())
        self.assertIn("DRIVE = Path('/content/drive/MyDrive')", code)
        code = code.replace("DRIVE = Path('/content/drive/MyDrive')", f'DRIVE = Path({str(drive_root)!r})')
        launches = []

        class Child:
            stdout = iter(['child line\n'])

            def __init__(self, command, **options):
                if launch_error is not None:
                    raise launch_error
                launches.append((command, options))

            def wait(self):
                return exit_code

        self.mounts = []
        colab = types.ModuleType('google.colab')
        colab.drive = types.SimpleNamespace(mount=self.mounts.append)

        def smi(command, **options):
            self.assertEqual(command, ['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'])
            if gpus is None:
                raise FileNotFoundError('nvidia-smi')
            return types.SimpleNamespace(returncode=smi_code, stdout=gpus)
        google = types.ModuleType('google')
        google.colab = colab
        log = io.StringIO()
        try:
            with patch.dict(sys.modules, {'google': google, 'google.colab': colab}), patch(
                    'subprocess.Popen', Child), patch('subprocess.run', smi), redirect_stdout(log), \
                    patch.dict('os.environ'):
                exec(compile(code, '<colab notebook>', 'exec'), {'__name__': '__main__'})
        finally:
            self.log = log.getvalue()
        return target, launches

    def approve(self, target):
        receipt = json.loads((target / 'receipt.json').read_bytes())
        (target / 'receipt.json').write_text(json.dumps(
            dict(receipt, approved=True, approval_words=receipt['required_approval_words'])))

    def test_cell_refuses_a_wrong_gpu_before_touching_drive(self):
        # Colab gave a T4 when no L4 was free (2026-12-01); that must use up nothing.
        cases = (('Tesla T4\n', 0), ('NVIDIA L40\n', 0), ('NVIDIA L4\nNVIDIA L4\n', 0), ('', 0),
                 ('NVIDIA L4\n', 9), (None, 0))
        for gpus, code in cases:
            with TemporaryDirectory() as temporary, self.subTest(gpus=gpus, code=code):
                root = Path(temporary)
                _, folder, _, approved, _ = staged(root)
                (folder / 'receipt.json').write_text(json.dumps(approved))
                with self.assertRaises(SystemExit) as stop:
                    target, launches = self.execute(root, folder, gpus=gpus, smi_code=code)
                self.assertEqual(stop.exception.code, 1)
                self.assertEqual(json.loads(self.log.splitlines()[0])['reason'], 'wrong_gpu')
                self.assertEqual(self.mounts, [])
                target = root / 'MyDrive' / colab_run.DRIVE_FOLDER / folder.name
                self.assertEqual(sorted(path.name for path in target.iterdir()),
                                 sorted(path.name for path in folder.iterdir()))

    def test_t4_stage_cell_accepts_exactly_one_tesla_t4(self):
        for gpus in ('NVIDIA L4\n', 'Tesla T4\nTesla T4\n', 'NVIDIA T4\n'):
            with TemporaryDirectory() as temporary, self.subTest(gpus=gpus):
                root = Path(temporary)
                planned, folder, _, approved, _ = staged(root, accelerator='T4')
                self.assertIn(' on Colab T4 at ', planned['approval_words'])
                notebook = json.loads((folder / 'good_habit_colab_parity.ipynb').read_bytes())
                self.assertEqual(notebook['metadata']['colab']['gpuType'], 'T4')
                (folder / 'receipt.json').write_text(json.dumps(approved))
                with self.assertRaises(SystemExit):
                    self.execute(root, folder, gpus=gpus)
                self.assertEqual(json.loads(self.log.splitlines()[0])['reason'], 'wrong_gpu')
                self.assertEqual(self.mounts, [])
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, folder, _, approved, _ = staged(root, accelerator='T4')
            (folder / 'receipt.json').write_text(json.dumps(approved))
            target, launches = self.execute(root, folder, gpus='  Tesla T4  \r\n')
            self.assertEqual(len(self.mounts), 1)
            self.assertEqual(len(launches), 1)

    def test_cell_runs_only_verified_bytes_in_a_fresh_folder_and_a_clean_process(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repos = []
            for marker in ('first bundle', 'second bundle'):
                _, folder, _, _, _ = staged(root, marker=marker, name=marker.replace(' ', '-'))
                with self.assertRaises(SystemExit):
                    self.execute(root, folder)   # the receipt is not approved yet
                self.assertEqual(json.loads(self.log)['report_unavailable'], 'runner_not_entered')
                self.approve(root / 'MyDrive' / colab_run.DRIVE_FOLDER / folder.name)
                target, launches = self.execute(root, folder)
                self.assertEqual(self.log, 'child line\n')
                (command, options), = launches
                self.assertEqual(command[1:4], ['-I', '-B', '-c'])
                self.assertIn('colab_runner import main', command[4])
                repo, launch = Path(command[5]), json.loads(Path(command[6]).read_bytes())
                self.assertEqual(Path(options['cwd']), repo.parent)
                self.assertEqual((launch['repo'], launch['stage_dir']), (str(repo), str(target)))
                # The fresh folder passes the runner's own exact-inventory check.
                colab_runner.verify_sources(launch['binding'], repo)
                self.assertIn(marker, (repo / 'exploratory/good_habit/runner.py').read_text())
                repos.append(repo)
            self.assertNotEqual(repos[0], repos[1])
            self.assertIn('first bundle', (repos[0] / 'exploratory/good_habit/runner.py').read_text())

    def test_cell_passes_on_the_child_exit_code_and_admits_an_interrupted_launch(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, folder, _, _, _ = staged(root)
            target = root / 'MyDrive' / colab_run.DRIVE_FOLDER / folder.name
            target.mkdir(parents=True)
            for path in folder.iterdir():
                (target / path.name).write_bytes(path.read_bytes())
            self.approve(target)
            with self.assertRaises(SystemExit) as caught:
                self.execute(root, folder, exit_code=3)
            self.assertEqual(caught.exception.code, 3)
            with self.assertRaises(SystemExit) as caught:
                self.execute(root, folder, launch_error=KeyboardInterrupt)
            self.assertEqual(caught.exception.code, 1)
            self.assertEqual(json.loads(self.log)['report_unavailable'],
                             'interrupted_during_launch_child_state_unknown')

    def test_cell_refuses_a_changed_duplicated_or_unsafe_archive(self):
        def rewrite(path, change):
            with zipfile.ZipFile(path) as archive:
                entries = [(info, archive.read(info)) for info in archive.infolist()]
            with zipfile.ZipFile(path, 'w') as archive:
                change(archive, entries)

        def changed_bytes(archive, entries):
            for info, raw in entries:
                archive.writestr(info, raw + b'#' if info.filename.endswith('runner.py') else raw)

        def duplicate(archive, entries):
            for info, raw in entries + entries[:1]:
                archive.writestr(info, raw)

        def extra(archive, entries):
            for info, raw in entries:
                archive.writestr(info, raw)
            archive.writestr('extra.py', b'')

        def link(archive, entries):
            for info, raw in entries:
                info.external_attr = 0o120777 << 16
                archive.writestr(info, raw)

        for change in (changed_bytes, duplicate, extra, link):
            with TemporaryDirectory() as temporary, self.subTest(change=change.__name__):
                root = Path(temporary)
                _, folder, _, _, _ = staged(root)
                target = root / 'MyDrive' / colab_run.DRIVE_FOLDER / folder.name
                target.mkdir(parents=True)
                for path in folder.iterdir():
                    (target / path.name).write_bytes(path.read_bytes())
                self.approve(target)
                with self.assertWarns(UserWarning) if change is duplicate else self.subTest():
                    rewrite(target / 'source.zip', change)
                with self.assertRaises(SystemExit):
                    self.execute(root, folder)
                self.assertEqual(json.loads(self.log)['last_phase'], 'source')


class RunnerTests(unittest.TestCase):
    def test_complete_run_writes_report_status_and_drive_copies_then_refuses_any_second_start(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)
            report = run(folder, approved, repo, root, clock, calls)
            self.assertEqual(calls, ['base', ('train', 15), ('train', None), 'compare', 'adapter'])
            self.assertEqual(report['status'], 'complete')
            self.assertEqual(report['route'], dict(platform='Colab', accelerator='L4'))
            job = job_folder(folder)
            self.assertEqual(job.name, f"{JOB}.{report['session']}")
            self.assertGreaterEqual(report['elapsed_seconds'], 0)
            self.assertEqual(json.loads((job / 'public' / 'report.json').read_bytes()), report)
            self.assertEqual(json.loads(run.log), report)
            self.assertEqual(report['public_sha256'], {
                name: colab_runner.file_sha256(job / 'public' / name)
                for name in ('events.jsonl', 'public_transcripts.jsonl', 'environment.json')})
            self.assertNotIn('raw_replies', json.dumps(report))
            self.assertEqual(report['training']['comparison']['max_abs_diff'], 0.0)
            self.assertEqual(report['toy_plumbing']['episodes'], 12)
            status = json.loads((job / 'status.json').read_bytes())
            self.assertEqual((status['state'], status['step']), ('complete', 30))
            self.assertEqual(status['last_checkpoint'], 'checkpoints/resumed/checkpoint-15')
            self.assertEqual(status['binding_digest'], report['binding_digest'])
            self.assertEqual(set(status), set(colab_runner.STATUS_FIELDS))
            for copy in ('checkpoints/resumed/checkpoint-15', 'adapters/resumed/adapter',
                         'adapters/uninterrupted/adapter'):
                self.assertIsNotNone(colab_runner.verified(job / copy), copy)
            # The local checkpoint is kept, unlike the Kaggle dry run, which deleted it.
            self.assertTrue(next((root / 'work').glob('*/resumed/checkpoint-15/optimizer.pt')).is_file())
            events = colab_parity.read_lines(job / 'public' / 'events.jsonl')
            copies = [event for event in events if event['event'] == 'drive_copy']
            self.assertEqual(len(copies), 3)
            self.assertTrue(all(event['seconds'] >= 0 for event in copies))
            before = {path: path.read_bytes() for path in job.rglob('*') if path.is_file()}
            clock.time += 10 * colab_run.STALE_SECONDS
            with self.assertRaisesRegex(colab_runner.StartRefused, 'already started'):
                run(folder, approved, repo, root, clock, calls)
            self.assertEqual(json.loads(run.log)['status'], 'refused')
            self.assertEqual({path: path.read_bytes() for path in job.rglob('*') if path.is_file()}, before)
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
                (changed(route=dict(platform='Colab', accelerator='A100')), 'accelerator'),
                (changed(route=dict(platform='Colab', accelerator='T4')), 'settings'),
                (changed(jobs=[]), 'subset'),
                (changed(settings=dict(approved['binding']['settings'], sealed_material=True)), 'settings'),
                (changed(settings=dict(approved['binding']['settings'], torch_build='2.11.0+cu128')), 'settings'),
                (changed(model_sha256=dict(MODEL, **{'config.json': 'f' * 64})), 'Kaggle copy'),
                (changed(source_sha256=dict(approved['binding']['source_sha256'],
                                            **{'exploratory/good_habit/sealed.py': 'f' * 64})), 'forbidden'),
                (changed(repo_commit='b' * 40), 'commit'),
            ]
            for candidate, message in cases:
                with self.assertRaisesRegex(ValueError, message):
                    run(folder, candidate, repo, root, clock, calls)
                self.assertEqual(json.loads(run.log)['report_unavailable'], 'job_not_started')
            (repo / 'stray.py').write_bytes(b'# not in the bound list\n')
            with self.assertRaisesRegex(ValueError, 'differs from the bound file list'):
                run(folder, approved, repo, root, clock, calls)
            (repo / 'stray.py').unlink()
            (repo / 'exploratory/good_habit/runner.py').write_bytes(b'# changed\n')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                run(folder, approved, repo, root, clock, calls)
            self.assertEqual(calls, [])
            self.assertEqual(colab_runner.job_folders(folder, JOB), [])

    def test_a_job_that_looks_dropped_is_never_started_again(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)
            job, status, guard = colab_runner.claim(folder, JOB, dict(job=JOB), settle_seconds=5,
                                                    now=clock.now, sleep=clock.sleep)
            status.update(phase='sequence', step=7)
            before = (job / 'status.json').read_bytes()
            for wait in (1, 10 * colab_run.STALE_SECONDS):
                clock.time += wait
                with self.assertRaisesRegex(colab_runner.StartRefused, 'already started'):
                    run(folder, approved, repo, root, clock, calls)
            self.assertEqual((job / 'status.json').read_bytes(), before)
            self.assertEqual(colab_runner.job_folders(folder, JOB), [job.name])
            self.assertEqual(calls, [])
            # Even an empty or unreadable job folder blocks a start: the runner cannot know who made it.
            (job / 'status.json').write_text('not json')
            with self.assertRaisesRegex(colab_runner.StartRefused, 'already started'):
                run(folder, approved, repo, root, clock, calls)
            (job / 'status.json').unlink()
            with self.assertRaisesRegex(colab_runner.StartRefused, 'already started'):
                run(folder, approved, repo, root, clock, calls)

    def test_two_starts_never_share_a_folder_and_neither_is_marked_complete(self):
        # Drive may let a second machine start before it can see the first one's folder.
        # The second start is simulated by making its folder appear at a chosen moment.
        def rival_appears(folder):
            rival = folder / f'{JOB}.rival'
            (rival / 'public').mkdir(parents=True)
            (rival / 'public' / 'report.json').write_text('{"status": "running", "owner": "rival"}')
            return rival

        with TemporaryDirectory() as temporary:   # seen during the settle wait
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)
            with redirect_stdout(io.StringIO()) as log, self.assertRaisesRegex(
                    colab_runner.StartRefused, 'every start must stop'):
                colab_runner.run_staged(approved['binding'], approved, repo, colab_run.JOBS[0], folder,
                                        work=root / 'work', backend=stub_backend(calls),
                                        now=clock.now, sleep=lambda seconds: rival_appears(folder))
            self.assertEqual(json.loads(log.getvalue())['status'], 'refused')
            mine, = (path for path in folder.glob(JOB + '.*') if path.name != f'{JOB}.rival')
            status = colab_runner.read_status(mine)
            self.assertEqual((status['state'], status['reason']), ('error', 'duplicate_start'))
            self.assertEqual(sorted(path.name for path in mine.iterdir()), ['status.json'])
            self.assertEqual(calls, [])

        with TemporaryDirectory() as temporary:   # seen only later, in the middle of the run
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)
            made = []

            def backend(**context):
                made.append(rival_appears(folder))
                return stub_backend(calls)(**context)

            with redirect_stdout(io.StringIO()), self.assertRaises(colab_runner.DuplicateStart):
                colab_runner.run_staged(approved['binding'], approved, repo, colab_run.JOBS[0], folder,
                                        work=root / 'work', backend=backend,
                                        now=clock.now, sleep=clock.sleep)
            mine, = (path for path in folder.glob(JOB + '.*') if path != made[0])
            report = json.loads((mine / 'public' / 'report.json').read_bytes())
            self.assertEqual((report['status'], report['reason']), ('error', 'duplicate_start'))
            self.assertEqual(colab_runner.read_status(mine)['state'], 'error')
            # The other start's files are untouched: each start writes only inside its own folder.
            self.assertEqual((made[0] / 'public' / 'report.json').read_text(),
                             '{"status": "running", "owner": "rival"}')

    def test_an_interrupt_during_the_settle_wait_is_recorded_and_blocks_a_restart(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)

            def interrupted(seconds):
                raise KeyboardInterrupt

            with redirect_stdout(io.StringIO()), self.assertRaises(KeyboardInterrupt):
                colab_runner.run_staged(approved['binding'], approved, repo, colab_run.JOBS[0], folder,
                                        work=root / 'work', backend=stub_backend(calls),
                                        now=clock.now, sleep=interrupted)
            status = colab_runner.read_status(job_folder(folder))
            self.assertEqual((status['state'], status['reason']), ('stopped', 'interrupted_at_start'))
            with self.assertRaisesRegex(colab_runner.StartRefused, 'already started'):
                run(folder, approved, repo, root, clock, calls)

    def test_error_and_interrupt_end_the_job_without_recording_the_message(self):
        for fail, state, reason, error in (('preflight', 'error', 'error', RuntimeError),
                                           ('interrupt', 'stopped', 'interrupted', KeyboardInterrupt)):
            with TemporaryDirectory() as temporary:
                root, clock, calls = Path(temporary), Clock(), []
                _, folder, _, approved, repo = staged(root)
                with self.assertRaises(error):
                    run(folder, approved, repo, root, clock, calls, fail=fail)
                job = job_folder(folder)
                report = json.loads((job / 'public' / 'report.json').read_bytes())
                status = json.loads((job / 'status.json').read_bytes())
                self.assertEqual((report['status'], report['reason'], report['exception_class']),
                                 (state, reason, error.__name__))
                self.assertEqual((status['state'], status['reason']), (state, reason))
                written = run.log + ''.join(path.read_text(encoding='utf-8')
                                            for path in job.rglob('*') if path.is_file())
                self.assertNotIn(PRIVATE_MESSAGE, written)
                with self.assertRaisesRegex(colab_runner.StartRefused, 'already started'):
                    run(folder, approved, repo, root, clock, calls)

    def test_child_entry_point_exits_without_a_traceback_or_message(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            launch = root / 'launch.json'
            launch.write_text(json.dumps(dict(binding={}, job={}, repo=str(root), stage_dir=str(root))))
            for result, code in ((dict(status='complete'), 0), (dict(status='stopped'), 1),
                                 (dict(status='complete', status_unavailable='status_write_failed'), 3),
                                 (RuntimeError(PRIVATE_MESSAGE), 1)):
                with patch.object(colab_runner, 'run_staged', side_effect=[result]), self.assertRaises(
                        SystemExit) as caught:
                    colab_runner.main(launch)
                self.assertEqual(caught.exception.code, code)
                self.assertIsNone(caught.exception.__cause__)
                if isinstance(result, Exception):
                    # `raise ... from None`: the original error and its message are not shown.
                    self.assertTrue(caught.exception.__suppress_context__)

    def test_deadline_stops_the_job_and_keeps_the_report(self):
        with TemporaryDirectory() as temporary:
            root, clock = Path(temporary), Clock()
            _, folder, _, approved, repo = staged(root)

            def backend(**context):
                raise colab_runner.DeadlineExceeded

            with redirect_stdout(io.StringIO()):
                report = colab_runner.run_staged(approved['binding'], approved, repo, colab_run.JOBS[0],
                                                 folder, work=root / 'work', backend=backend,
                                                 now=clock.now, sleep=clock.sleep)
            self.assertEqual((report['status'], report['reason'], report['last_phase']),
                             ('stopped', 'deadline', 'preflight'))
            self.assertEqual(colab_runner.read_status(job_folder(folder))['state'], 'stopped')

    def test_a_failed_report_write_never_leaves_the_status_complete(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)
            real = colab_runner.write_json
            finished = []

            def failing(path, value):
                if path.name == 'report.json' and value.get('status') == 'complete':
                    finished.append(True)
                    raise OSError(PRIVATE_MESSAGE)
                return real(path, value)

            with patch.object(colab_runner, 'write_json', failing):
                report = run(folder, approved, repo, root, clock, calls)
            self.assertTrue(finished)
            self.assertEqual((report['status'], report['reason']), ('error', 'report_write_failed'))
            self.assertEqual(colab_runner.read_status(job_folder(folder))['state'], 'error')
            self.assertNotIn(PRIVATE_MESSAGE, run.log)
            self.assertEqual(json.loads(run.log)['report_unavailable'], 'report_write_failed')

    def test_a_failed_final_status_write_is_reported_and_the_folder_still_blocks_a_restart(self):
        with TemporaryDirectory() as temporary:
            root, clock, calls = Path(temporary), Clock(), []
            _, folder, _, approved, repo = staged(root)
            real = colab_runner.write_json

            def failing(path, value):
                if path.name == 'status.json' and value.get('state') == 'complete':
                    raise OSError(PRIVATE_MESSAGE)
                return real(path, value)

            with patch.object(colab_runner, 'write_json', failing):
                report = run(folder, approved, repo, root, clock, calls)
            self.assertEqual(report['status'], 'complete')
            self.assertEqual(json.loads(run.log.splitlines()[-1]),
                             dict(status_unavailable='status_write_failed'))
            self.assertEqual(colab_runner.read_status(job_folder(folder))['state'], 'running')
            self.assertEqual(report['status_unavailable'], 'status_write_failed')
            with self.assertRaisesRegex(colab_runner.StartRefused, 'already started'):
                run(folder, approved, repo, root, clock, calls)

    def test_a_job_with_no_environment_record_is_never_complete(self):
        with TemporaryDirectory() as temporary:
            root, clock = Path(temporary), Clock()
            _, folder, _, approved, repo = staged(root)
            with self.assertRaises(FileNotFoundError):
                run(folder, approved, repo, root, clock, [], fail='no_environment')
            report = json.loads((job_folder(folder) / 'public' / 'report.json').read_bytes())
            self.assertEqual((report['status'], report['reason']), ('error', 'error'))
            self.assertNotIn('public_sha256', report)

    def test_status_holds_only_its_fixed_fields(self):
        with TemporaryDirectory() as temporary:
            status = colab_runner.Status(Path(temporary) / 'status.json', dict(job=JOB), lambda: 1.0)
            status.update(phase='sequence')
            with self.assertRaisesRegex(ValueError, 'fixed fields'):
                status.update(case_id='P01-W')


class DriveCopyTests(unittest.TestCase):
    def test_mirror_marks_only_complete_copies(self):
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

    def link_or_skip(self, link, target, folder=False):
        try:
            link.symlink_to(target, target_is_directory=folder)
        except OSError:
            self.skipTest('this machine does not allow creating links')

    def outside(self, root):
        (root / 'outside').mkdir()
        (root / 'outside' / 'secret.bin').write_bytes(b'outside the folder')
        (root / 'source').mkdir()
        (root / 'source' / 'file.bin').write_bytes(b'inside')
        return root / 'outside', root / 'source'

    def refused(self, source, root):
        for check in (lambda: colab_runner.plain_files(source),
                      lambda: colab_runner.mirror(source, root / 'target'),
                      lambda: colab_runner.fetch_model(source, root / 'local', {'file.bin': '0' * 64}),
                      lambda: colab_stage.hash_model(source)):
            with self.assertRaisesRegex(ValueError, 'link'):
                check()
        self.assertFalse((root / 'target').exists())
        self.assertFalse((root / 'local').exists())

    def test_a_link_to_a_file_is_refused(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside, source = self.outside(root)
            self.link_or_skip(source / 'link.bin', outside / 'secret.bin')
            self.refused(source, root)

    def test_a_link_to_a_folder_is_refused(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside, source = self.outside(root)
            self.link_or_skip(source / 'folder-link', outside, folder=True)
            self.refused(source, root)

    def test_a_folder_that_is_itself_a_link_is_refused(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside, _ = self.outside(root)
            self.link_or_skip(root / 'root-link', outside, folder=True)
            self.refused(root / 'root-link', root)

    def test_a_link_in_a_parent_folder_below_the_drive_folder_is_refused(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            real = root / 'elsewhere' / 'gemma'
            real.mkdir(parents=True)
            (real / 'file.bin').write_bytes(b'model')
            drive = root / 'drive'
            (drive / 'taa').mkdir(parents=True)
            self.link_or_skip(drive / 'taa' / 'models', root / 'elsewhere', folder=True)
            model = drive / 'taa' / 'models' / 'gemma'
            expected = {'file.bin': colab_runner.file_sha256(real / 'file.bin')}
            with self.assertRaisesRegex(ValueError, 'links are not allowed above'):
                colab_runner.fetch_model(model, root / 'local', expected, below=drive)
            self.assertFalse((root / 'local').exists())
            # With real folders all the way down, the same call succeeds.
            (drive / 'real' / 'models' / 'gemma').mkdir(parents=True)
            (drive / 'real' / 'models' / 'gemma' / 'file.bin').write_bytes(b'model')
            colab_runner.fetch_model(drive / 'real' / 'models' / 'gemma', root / 'local', expected, below=drive)

    def test_a_linked_source_file_is_refused_before_any_source_file_is_opened(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, _, _, approved, repo = staged(root)
            target = repo / 'exploratory/good_habit/runner.py'
            elsewhere = root / 'elsewhere.py'
            elsewhere.write_bytes(target.read_bytes())   # same bytes, so only the link is wrong
            target.unlink()
            self.link_or_skip(target, elsewhere)
            opened = []
            with patch.object(Path, 'read_bytes', lambda path: opened.append(path)), patch.object(
                    Path, 'read_text', lambda path, **options: opened.append(path)):
                with self.assertRaisesRegex(ValueError, 'links are not allowed'):
                    colab_runner.verify_sources(approved['binding'], repo)
            self.assertEqual(opened, [])

    def test_a_linked_marker_is_not_opened(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'source').mkdir()
            (root / 'source' / 'weights.bin').write_bytes(b'weights')
            hashes = colab_runner.mirror(root / 'source', root / 'copy')
            marker = root / 'copy' / colab_runner.OK_FILE
            elsewhere = root / 'elsewhere.json'
            elsewhere.write_bytes(marker.read_bytes())
            marker.unlink()
            self.link_or_skip(marker, elsewhere)
            opened = []
            real = Path.read_bytes
            with patch.object(Path, 'read_bytes', lambda path: opened.append(path) or real(path)):
                self.assertIsNone(colab_runner.verified(root / 'copy'))
            self.assertEqual(opened, [])
            self.assertEqual(set(hashes), {'weights.bin'})

    def test_a_folder_that_cannot_be_listed_is_an_error_not_a_shorter_list(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'source' / 'sub').mkdir(parents=True)
            (root / 'source' / 'sub' / 'weights.bin').write_bytes(b'weights')
            real = colab_runner.os.scandir

            def scandir(path):
                if Path(path).name == 'sub':
                    raise PermissionError('cannot list')
                return real(path)

            with patch.object(colab_runner.os, 'scandir', scandir):
                with self.assertRaisesRegex(ValueError, 'could not be listed'):
                    colab_runner.plain_files(root / 'source')
                with self.assertRaisesRegex(ValueError, 'could not be listed'):
                    colab_stage.hash_model(root / 'source')
                self.assertIsNone(colab_runner.verified(root / 'source'))

    def test_a_nested_file_named_like_the_marker_is_copied_and_checked(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'source' / 'nested').mkdir(parents=True)
            (root / 'source' / 'weights.bin').write_bytes(b'weights')
            (root / 'source' / 'nested' / colab_runner.OK_FILE).write_bytes(b'not the marker')
            hashes = colab_runner.mirror(root / 'source', root / 'target')
            self.assertEqual(set(hashes), {'weights.bin', 'nested/' + colab_runner.OK_FILE})
            (root / 'target' / 'nested' / colab_runner.OK_FILE).write_bytes(b'changed')
            self.assertIsNone(colab_runner.verified(root / 'target'))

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

    def test_base_model_is_copied_into_a_new_folder_and_must_match_file_for_file(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            drive = root / 'drive'
            (drive / 'sub').mkdir(parents=True)
            (drive / 'config.json').write_bytes(b'config')
            (drive / 'sub' / 'weights.safetensors').write_bytes(b'weights')
            expected = colab_stage.hash_model(drive)
            target = colab_runner.fetch_model(drive, root / 'local', expected)
            self.assertEqual(colab_stage.hash_model(target), expected)
            # A folder left by an earlier run is never reused, read, or written into.
            (target / 'generation_config.json').write_bytes(b'left over')
            with self.assertRaises(FileExistsError):
                colab_runner.fetch_model(drive, root / 'local', expected)
            self.assertEqual((target / 'generation_config.json').read_bytes(), b'left over')
            with self.assertRaisesRegex(ValueError, 'failed SHA-256'):
                colab_runner.fetch_model(drive, root / 'other', dict(expected, **{'config.json': '0' * 64}))
            (drive / 'extra.txt').write_bytes(b'extra')
            with self.assertRaisesRegex(ValueError, 'file list differs'):
                colab_runner.fetch_model(drive, root / 'third', expected)
            self.assertFalse((root / 'third').exists())

    def test_only_the_exact_approved_gpu_name_is_accepted(self):
        allowed = colab_run.settings('L4')['gpu_names']
        colab_runner.check_gpu(1, 'NVIDIA L4', allowed)
        for count, name in ((1, 'NVIDIA L40'), (1, 'NVIDIA L40S'), (1, 'Tesla T4'), (1, 'L4'),
                            (2, 'NVIDIA L4'), (0, 'NVIDIA L4')):
            with self.assertRaisesRegex(ValueError, 'approved device name'):
                colab_runner.check_gpu(count, name, allowed)
        allowed = colab_run.settings('T4')['gpu_names']
        colab_runner.check_gpu(1, 'Tesla T4', allowed)
        for count, name in ((1, 'NVIDIA L4'), (1, 'T4'), (1, 'NVIDIA T4'), (1, 'Tesla T4 '),
                            (2, 'Tesla T4'), (0, 'Tesla T4')):
            with self.assertRaisesRegex(ValueError, 'approved device name'):
                colab_runner.check_gpu(count, name, allowed)


class GpuOrderTests(unittest.TestCase):
    """Neon's note 4(b): the GPU count is read before torch is asked for a device name."""

    @staticmethod
    def cuda(count):
        asked = []

        def name(index):
            asked.append(index)
            if index >= count:
                raise AssertionError('torch was asked for a device that does not exist')
            return 'NVIDIA L4'
        return types.SimpleNamespace(device_count=lambda: count, get_device_name=name), asked

    def test_the_count_is_checked_before_the_name_is_asked_for(self):
        allowed = colab_run.settings('L4')['gpu_names']
        for count in (0, 2):
            cuda, asked = self.cuda(count)
            with self.assertRaisesRegex(ValueError, 'exactly one GPU'):
                colab_runner.checked_gpu(cuda, allowed)
            self.assertEqual(asked, [])
        cuda, asked = self.cuda(1)
        self.assertEqual(colab_runner.checked_gpu(cuda, allowed), 'NVIDIA L4')
        self.assertEqual(asked, [0])

    def test_the_real_backend_gives_its_own_error_on_a_runtime_with_no_gpu(self):
        from exploratory.k2_kaggle import core, ft0b

        cuda, asked = self.cuda(0)
        torch = types.ModuleType('torch')
        torch.cuda = cuda
        with TemporaryDirectory() as temporary:
            job_dir = Path(temporary) / 'job'
            (job_dir / 'public').mkdir(parents=True)
            with (patch.object(colab_runner, 'install_stack'),
                  patch.object(core, 'install_wheels', return_value={}) as wheels,
                  patch.object(core, 'check_stack', return_value={}),
                  patch.object(ft0b, 'check_internals'),
                  patch.dict(sys.modules, {'torch': torch,
                                           'transformers': types.ModuleType('transformers')}),
                  self.assertRaisesRegex(ValueError, 'exactly one GPU')):
                colab_runner.local_backend(
                    binding=dict(settings=colab_run.settings('L4')), local=Path(temporary),
                    job_dir=job_dir, model_dir=Path(temporary) / 'model',
                    retain_event=lambda event: None, publish=lambda *args: None,
                    check=lambda: None, set_phase=lambda phase: None, status=None)
            self.assertEqual(asked, [])
            self.assertFalse((job_dir / 'public' / 'environment.json').exists())
            # The Kaggle loader is told to look in the Colab wheel folder, not /kaggle/input.
            wheels.assert_called_once_with(root=colab_runner.WHEEL_ROOT)

    def test_the_shared_loaders_install_the_wheel_from_the_colab_folder(self):
        # Astra's review of 89ff075c: load_base and prepare call core.install_wheels() with no
        # folder; on Colab that must mean the Colab wheel folder, and each call is hash-checked.
        import hashlib
        from exploratory.ft1 import evaluate_runner, kaggle
        from exploratory.k2_kaggle import core

        class Reached(Exception):
            pass

        with TemporaryDirectory() as temporary:
            folder = Path(temporary) / 'wheels'
            folder.mkdir()
            name = 'stand-in-1.0-py3-none-any.whl'
            (folder / name).write_bytes(b'stand-in wheel')
            pins = {name: hashlib.sha256(b'stand-in wheel').hexdigest()}
            installs = []
            with (patch.object(colab_runner, 'WHEEL_ROOT', folder),
                  patch.object(core, 'WHEELS', pins),
                  patch.object(core, 'install_wheels', core.install_wheels),
                  patch.object(core, 'check_stack', side_effect=Reached),
                  patch('subprocess.run', lambda command, **options: installs.append(command))):
                # Without the Colab folder, the Kaggle default finds no wheel here.
                with self.assertRaisesRegex(ValueError, 'missing or ambiguous wheel'):
                    core.install_wheels(root=Path(temporary) / 'kaggle-input')
                colab_runner.use_colab_wheel_folder(core)
                wrapped = core.install_wheels
                colab_runner.use_colab_wheel_folder(core)   # a second call does not wrap twice
                self.assertIs(core.install_wheels, wrapped)
                self.assertEqual(wrapped.colab_wheel_root, folder)
                with self.assertRaises(Reached):
                    evaluate_runner.load_base(Path(temporary), lambda row: None, lambda: None)
                with self.assertRaises(Reached):
                    kaggle.prepare(Path(temporary), data.SEEDS[0], lambda row: None)
                (folder / name).write_bytes(b'tampered wheel')
                with self.assertRaisesRegex(ValueError, 'wheel hash mismatch'):
                    evaluate_runner.load_base(Path(temporary), lambda row: None, lambda: None)
            self.assertEqual([command[-1] for command in installs], [str(folder / name)] * 2)
            self.assertTrue(all('--no-index' in command and '--no-deps' in command
                                for command in installs))

    def test_the_wheel_folder_is_outside_the_read_only_kaggle_mount(self):
        # On Colab /kaggle/input is a read-only mount (first parity start, 2026-12-01).
        self.assertEqual(colab_runner.WHEEL_ROOT.as_posix(), '/content/good-habit-wheels')
        self.assertIs(colab_runner.install_stack.__defaults__[-1], colab_runner.WHEEL_ROOT)


class ChildProcessTests(unittest.TestCase):
    """Starts the real child command (a new Python process) on a small stand-in bundle."""

    RUNNER = ('import pathlib, sys\n'
              'def main(launch):\n'
              '    pathlib.Path(launch).write_text("ran: " + __file__)\n')

    def bundle(self, root):
        repo = root / 'repo'
        (repo / 'exploratory' / 'good_habit').mkdir(parents=True)
        (repo / 'exploratory' / 'good_habit' / '__init__.py').write_text('')
        (repo / 'exploratory' / 'good_habit' / 'colab_runner.py').write_text(self.RUNNER)
        (repo / 'formation').mkdir()
        (repo / 'formation' / 'thing.py').write_text('')
        (repo / 'LICENSE').write_text('text')
        return repo

    def start(self, root, repo, extra_path=None):
        code = colab_stage.CHILD
        if extra_path is not None:
            # Put another folder on the child's search path, as an installed package would be.
            code = f'import sys\nsys.path.insert(0, {str(extra_path)!r})\n' + code
        launch = root / 'launch.txt'
        done = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(repo), str(launch)],
                              cwd=root, capture_output=True, text=True)
        return done, launch

    def test_child_imports_the_verified_runner(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            repo = self.bundle(root)
            done, launch = self.start(root, repo)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, '', ''))
            self.assertEqual(Path(launch.read_text().removeprefix('ran: ')),
                             repo / 'exploratory' / 'good_habit' / 'colab_runner.py')
            self.assertEqual(list(repo.rglob('*.pyc')), [])

    def test_child_refuses_when_an_installed_package_would_take_its_place(self):
        for layout in ('regular package', 'second namespace part'):
            with TemporaryDirectory() as temporary, self.subTest(layout=layout):
                root = Path(temporary).resolve()
                repo = self.bundle(root)
                other = root / 'site'
                (other / 'exploratory' / 'good_habit').mkdir(parents=True)
                proof = root / 'foreign-code-ran'
                foreign = f'import pathlib\npathlib.Path({str(proof)!r}).write_text("ran")\n'
                if layout == 'regular package':
                    (other / 'exploratory' / '__init__.py').write_text(foreign)
                (other / 'exploratory' / 'good_habit' / '__init__.py').write_text(foreign)
                (other / 'exploratory' / 'good_habit' / 'colab_runner.py').write_text(
                    foreign + 'def main(launch):\n    pass\n')
                done, launch = self.start(root, repo, extra_path=other)
                self.assertEqual(done.returncode, 1)
                self.assertEqual(json.loads(done.stdout)['report_unavailable'],
                                 'another_package_shadows_the_verified_source')
                self.assertFalse(proof.exists())
                self.assertFalse(launch.exists())


class StackTests(unittest.TestCase):
    def install(self, versions, wheels=False):
        commands = []
        with TemporaryDirectory() as temporary, patch('importlib.metadata.version', side_effect=versions):
            if wheels:
                for name in WHEELS:
                    (Path(temporary) / name).write_bytes(b'wheel')

            def fake(command, check):
                if '--constraint' in command:
                    command = [*command[:-1], Path(command[-1]).read_text()]
                commands.append(command[3:])

            colab_runner.install_stack(run=fake, wheel_root=Path(temporary))
        return commands

    @staticmethod
    def exact(name):
        return {'torch': '2.11.0+cu130', 'torchvision': '0.26.0+cu130'}.get(name) or STACK[name]

    def test_install_uses_only_the_kaggle_pins_and_the_exact_torch_build(self):
        commands = self.install(lambda name: '0.0.1')
        self.assertEqual(commands[0], ['install', 'torch==2.11.0+cu130', '--index-url',
                                       colab_run.TORCH_INDEX])
        # Colab's own torchvision is built for a newer torch; it is replaced by the matching build.
        self.assertEqual(commands[1], ['install', 'torchvision==0.26.0+cu130', '--index-url',
                                       colab_run.TORCH_INDEX, '--no-deps', '--constraint',
                                       'torch==2.11.0+cu130\n'])
        self.assertEqual(commands[2], ['install', *(f'{name}=={STACK[name]}' for name in
                                                    ('transformers', 'peft', 'accelerate')),
                                       '--constraint', 'torch==2.11.0+cu130\n'])
        self.assertEqual(commands[3][:2], ['download', 'bitsandbytes==' + STACK['bitsandbytes']])
        self.assertEqual(len(commands), 3 + len(WHEELS))
        # The right version number built for another CUDA is not accepted as installed.
        other_cuda = self.install(
            lambda name: STACK[name] + '+cu128' if name == 'torch' else self.exact(name), True)
        self.assertEqual(other_cuda, [['install', 'torch==2.11.0+cu130', '--index-url', colab_run.TORCH_INDEX]])
        self.assertEqual(self.install(self.exact, True), [])

        # No torchvision on the machine: none is added.
        def absent(name):
            if name == 'torchvision':
                raise PackageNotFoundError(name)
            return self.exact(name)
        self.assertEqual(self.install(absent, True), [])

    def test_environment_record_needs_the_driver_and_the_exact_torch_build(self):
        def torch(version='2.11.0+cu130', cuda='13.0'):
            module = types.ModuleType('torch')
            module.__version__ = version
            module.version = types.SimpleNamespace(cuda=cuda)
            module.cuda = types.SimpleNamespace(
                get_device_name=lambda index: 'NVIDIA L4', device_count=lambda: 1,
                get_device_properties=lambda index: types.SimpleNamespace(total_memory=23_000_000_000))
            module.backends = types.SimpleNamespace(cudnn=types.SimpleNamespace(version=lambda: 9))
            return module

        def smi(code, text):
            return lambda *args, **options: types.SimpleNamespace(returncode=code, stdout=text)

        binding = dict(repo_commit=COMMIT)
        with patch('importlib.metadata.version', side_effect=StackTests.exact):
            with patch.dict(sys.modules, {'torch': torch()}):
                record = colab_runner.environment(binding, run=smi(0, 'NVIDIA L4, 580.1, 23034 MiB\n'))
                self.assertEqual((record['gpu'], record['nvidia_smi'], record['torch'], record['cuda'],
                                  record['torchvision']),
                                 ('NVIDIA L4', 'NVIDIA L4, 580.1, 23034 MiB', '2.11.0+cu130', '13.0',
                                  '0.26.0+cu130'))
                for failed in (smi(1, ''), smi(0, ' \n')):
                    with self.assertRaisesRegex(ValueError, 'driver record'):
                        colab_runner.environment(binding, run=failed)
                # torch sees one GPU because the notebook hides the rest; the driver lists two.
                two = smi(0, 'NVIDIA L4, 580.1, 23034 MiB\nNVIDIA L4, 580.1, 23034 MiB\n')
                with self.assertRaisesRegex(ValueError, 'exactly one GPU, hidden ones included'):
                    colab_runner.environment(binding, run=two)
            def colab_torchvision(name):
                return '0.29.1+cu130' if name == 'torchvision' else StackTests.exact(name)
            with patch('importlib.metadata.version', side_effect=colab_torchvision), \
                    patch.dict(sys.modules, {'torch': torch()}), self.assertRaisesRegex(
                        ValueError, 'torchvision does not match'):
                colab_runner.environment(binding, run=smi(0, 'NVIDIA L4, 580.1, 23034 MiB\n'))
            for wrong in (torch(version='2.11.0+cu128'), torch(cuda='12.8')):
                with patch.dict(sys.modules, {'torch': wrong}), self.assertRaisesRegex(
                        ValueError, 'torch build differs'):
                    colab_runner.environment(binding, run=smi(0, 'NVIDIA L4, 580.1, 23034 MiB\n'))


class ParityComparisonTests(unittest.TestCase):
    def test_kaggle_reference_hashes_match_the_committed_evidence(self):
        manifest = (KAGGLE_DRY_RUN / 'MANIFEST.sha256').read_text()
        for name, digest in colab_run.KAGGLE_REFERENCE['sha256'].items():
            self.assertEqual(colab_parity.reference_sha256(KAGGLE_DRY_RUN / name), digest)
            self.assertIn(f'{digest} *{name}', manifest)

    def test_kaggle_dry_run_evidence_compares_equal_to_itself(self):
        result = colab_parity.compare(KAGGLE_DRY_RUN, KAGGLE_DRY_RUN)
        self.assertTrue(result['tokenizer_totals_equal'])
        for name in colab_parity.RUNS:
            self.assertEqual(result['training'][name]['steps'], 30)
            self.assertEqual(result['training'][name]['largest_loss_gap'], 0.0)
        self.assertEqual(result['training']['uninterrupted']['skipped_steps']['kaggle'], [1, 2])
        self.assertEqual(result['resume']['kaggle'], dict(
            save_step=15, d0=0.0, after=0.0, limit_after=0.01, adapter_relative_diff=0.0,
            steps_before_save=True, saved_step=15, first_resumed_step=16))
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
            public = job_folder(folder) / 'public'
            self.assertEqual(colab_parity.compare(public, public)['replies']['base episode']['identical'], 24)
            other = root / 'other'
            other.mkdir()
            report = json.loads((public / 'report.json').read_bytes())
            report['training']['resumed']['per_step_loss'][4] += 0.25
            report['training']['resumed']['per_step_loss'][20] += 0.125
            (other / 'report.json').write_text(json.dumps(report))
            (other / 'events.jsonl').write_bytes((public / 'events.jsonl').read_bytes())
            rows = colab_parity.read_lines(public / 'public_transcripts.jsonl')
            changed = next(row for row in rows if row['kind'] == 'episode')
            changed['raw_replies'] = [FINISH]
            (other / 'public_transcripts.jsonl').write_text(
                ''.join(json.dumps(row) + '\n' for row in rows))
            result = colab_parity.compare(public, other)
            self.assertEqual((result['training']['resumed']['largest_loss_gap'],
                              result['training']['resumed']['largest_loss_gap_step']), (0.25, 5))
            self.assertEqual(result['resume']['colab'], dict(
                save_step=15, d0=0.25, after=0.125, limit_after=0.51, adapter_relative_diff=0.0,
                steps_before_save=True, saved_step=15, first_resumed_step=16))
            self.assertGreaterEqual(result['elapsed_seconds'], 0)
            # A resumed run that did not continue at step 16 is visible in the events.
            events = colab_parity.read_lines(public / 'events.jsonl')
            skipped = [event for event in events
                       if not (event.get('event') == 'step_resources' and event['step'] == 16)]
            self.assertEqual(colab_parity.observed_resume(skipped)['first_resumed_step'], 17)
            self.assertFalse(colab_parity.observed_resume(events[3:])['steps_before_save'])
            no_save = [event for event in events if event.get('event') != 'checkpoint_saved']
            self.assertEqual(colab_parity.observed_resume(no_save), dict(
                steps_before_save=False, saved_step=None, first_resumed_step=None))
            # A report counts only as the one job folder of its stage folder, under that
            # stage's approved receipt.
            with self.assertRaisesRegex(ValueError, 'no approved receipt'):
                colab_parity.sole_job_public(folder)   # the staged receipt is not approved
            (folder / 'receipt.json').write_text(json.dumps(approved))
            self.assertEqual(colab_parity.sole_job_public(folder), public)
            # The same complete job folder, placed under a stage approved for another binding.
            _, elsewhere, _, other_approval, _ = staged(root, marker='another approval', name='other-stage')
            self.assertNotEqual(other_approval['binding'], approved['binding'])
            (elsewhere / 'receipt.json').write_text(json.dumps(other_approval))
            shutil.copytree(public.parent, elsewhere / public.parent.name)
            with self.assertRaisesRegex(ValueError, 'different approval'):
                colab_parity.sole_job_public(elsewhere)

            # The full check used for real evidence: which approval, which logs, which reference.
            digest = colab_runner.binding_digest(approved['binding'])
            evidence = colab_parity.compare_stage(KAGGLE_DRY_RUN, folder, digest)
            report = json.loads((public / 'report.json').read_bytes())
            self.assertEqual(evidence['colab'], dict(binding_digest=digest, repo_commit=COMMIT,
                                                   session=report['session']))
            self.assertEqual(evidence['kaggle_reference']['sha256'],
                             colab_run.KAGGLE_REFERENCE['sha256'])
            self.assertEqual(evidence['replies']['base episode']['items'], 24)
            # A genuine, complete stage that is not the one the pre-run note names.
            with self.assertRaisesRegex(ValueError, 'not the approval named in the pre-run note'):
                colab_parity.compare_stage(KAGGLE_DRY_RUN, folder, 'f' * 64)
            # A Kaggle folder that is not the reference named in the binding.
            substitute = root / 'substitute-reference'
            shutil.copytree(KAGGLE_DRY_RUN, substitute)
            with (substitute / 'events.jsonl').open('ab') as stream:
                stream.write(b'{"event": "added"}\n')
            with self.assertRaisesRegex(ValueError, 'not the reference named in the binding'):
                colab_parity.compare_stage(substitute, folder, digest)
            # Another run's log placed beside a genuine report.
            with (public / 'events.jsonl').open('ab') as stream:
                stream.write(b'{"event": "added"}\n')
            with self.assertRaisesRegex(ValueError, 'not the ones this report was written with'):
                colab_parity.compare_stage(KAGGLE_DRY_RUN, folder, digest)
            twin = folder / f'{JOB}.second'
            twin.mkdir()
            with self.assertRaisesRegex(ValueError, 'exactly one colab-parity job folder, found 2'):
                colab_parity.sole_job_public(folder)
            twin.rmdir()
            moved = public.parent.rename(folder / f'{JOB}.renamed')
            with self.assertRaisesRegex(ValueError, 'does not belong'):
                colab_parity.sole_job_public(folder)
            public = moved / 'public'
            with self.assertRaisesRegex(ValueError, 'found 0'):
                colab_parity.sole_job_public(root)
            self.assertEqual(result['replies']['base episode'],
                             dict(items=24, identical=23, same_first_reply=23))
            (other / 'public_transcripts.jsonl').write_text(
                ''.join(json.dumps(row) + '\n' for row in rows + [changed]))
            with self.assertRaisesRegex(ValueError, 'appears twice'):
                colab_parity.compare(public, other)
            report['status'] = 'stopped'
            (other / 'report.json').write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, 'complete'):
                colab_parity.compare(public, other)


class ParityEvidenceTests(unittest.TestCase):
    """Neon's note 4(a) and 4(c): the evidence entry point through its command line, and tampering."""

    def approved_stage(self, root):
        _, folder, _, approved, repo = staged(root)
        run(folder, approved, repo, root, Clock(), [])
        (folder / 'receipt.json').write_text(json.dumps(approved))
        return folder, colab_runner.binding_digest(approved['binding'])

    @staticmethod
    def command(folder, digest, kaggle=KAGGLE_DRY_RUN):
        # The same command a person runs: a new Python process, from the repository root.
        return subprocess.run(
            [sys.executable, '-m', 'exploratory.good_habit.colab_parity', '--kaggle', str(kaggle),
             '--binding', digest, '--colab-stage', str(folder)],
            cwd=REPO, capture_output=True, text=True, encoding='utf-8')

    def test_command_line_prints_the_comparison_for_the_named_approval_only(self):
        with TemporaryDirectory() as temporary:
            folder, digest = self.approved_stage(Path(temporary))
            done = self.command(folder, digest)
            self.assertEqual(done.returncode, 0, done.stderr)
            printed = json.loads(done.stdout)
            self.assertEqual(printed['colab']['binding_digest'], digest)
            self.assertEqual(printed['replies']['base episode']['items'], 24)
            self.assertEqual(printed['colab_environment_file'], ENVIRONMENT)
            self.assertEqual(printed, json.loads(json.dumps(
                colab_parity.compare_stage(KAGGLE_DRY_RUN, folder, digest))))
            refused = self.command(folder, 'f' * 64)
            self.assertNotEqual(refused.returncode, 0)
            self.assertEqual(refused.stdout, '')
            self.assertIn('not the approval named in the pre-run note', refused.stderr)

    def test_a_changed_public_file_is_refused(self):
        changes = {
            'public_transcripts.jsonl': lambda text: text.replace('"case_id"', '"case_id" ', 1),
            'environment.json': lambda text: text.replace('NVIDIA L4', 'NVIDIA L40', 1),
        }
        for name, change in changes.items():
            with TemporaryDirectory() as temporary, self.subTest(file=name):
                folder, digest = self.approved_stage(Path(temporary))
                path = job_folder(folder) / 'public' / name
                before = path.read_text(encoding='utf-8')
                path.write_text(change(before), encoding='utf-8')
                self.assertNotEqual(path.read_text(encoding='utf-8'), before)
                with self.assertRaisesRegex(ValueError, 'not the ones this report was written with'):
                    colab_parity.compare_stage(KAGGLE_DRY_RUN, folder, digest)
                done = self.command(folder, digest)
                self.assertNotEqual(done.returncode, 0)
                self.assertEqual(done.stdout, '')
                self.assertIn('not the ones this report was written with', done.stderr)

    def test_a_report_whose_environment_summary_disagrees_with_the_file_is_refused(self):
        with TemporaryDirectory() as temporary:
            folder, digest = self.approved_stage(Path(temporary))
            path = job_folder(folder) / 'public' / 'report.json'
            report = json.loads(path.read_bytes())
            report['environment']['torch'] = '2.11.0+cu128'
            path.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, 'report and environment.json disagree'):
                colab_parity.compare_stage(KAGGLE_DRY_RUN, folder, digest)
            del report['environment']
            path.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, 'report and environment.json disagree'):
                colab_parity.compare_stage(KAGGLE_DRY_RUN, folder, digest)


if __name__ == '__main__':
    unittest.main()
