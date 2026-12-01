"""Offline r2 tests using public files and dummy private mounts."""

import hashlib
import io
import json
import subprocess
import sys
import unittest
from collections import Counter
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from exploratory.good_habit import data, data_v2, real_run_r2 as plan, real_run_v2 as v2
from exploratory.good_habit import real_runner, real_runner_r2 as runner, real_runner_v2
from exploratory.good_habit import real_stage_r2 as stage, real_stage_v2, review_r2 as review

ROOT = Path(__file__).resolve().parents[1]
BASELINE = '792240b1'
COMMIT = 'a' * 40
LABELS = tuple(plan.JOBS)
MANIFEST = (ROOT / plan.SEALED_MANIFEST).read_bytes()
V2_MANIFEST = (ROOT / real_runner_v2.SEALED_MANIFEST).read_bytes()


def receipt(binding):
    return dict(approved=True, binding=binding, approval_words=real_runner.approval_words(binding))


class LauncherTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        paths = [*plan.RUNNER_SOURCES, real_runner.SEALED_MANIFEST]
        paths += [f'exploratory/good_habit/{name}' for name in runner.PUBLIC_FILES]
        self.files = {path: (ROOT / path).read_bytes() for path in paths}
        self.files[plan.SEALED_MANIFEST] = MANIFEST

    def stage(self, name='r2', labels=LABELS[:2]):
        with patch.object(stage, 'git', return_value=COMMIT.encode()),                 patch.object(stage, 'inventory', return_value=self.files):
            return stage.stage(self.root / name, COMMIT, 'owner', 'replication r2 stage a',
                               labels, sealed_dataset='owner/private-r2')

    def test_v2_files_preserved(self):
        present = subprocess.run(['git', 'cat-file', '-e', f'{BASELINE}^{{commit}}'],
                                 cwd=ROOT, capture_output=True)
        if present.returncode != 0:
            self.skipTest('baseline commit absent (shallow checkout)')
        frozen = [f'exploratory/good_habit/{name}' for name in (
            'scoring.py', 'practice.py', 'episodes.py', 'real_runner.py', 'real_stage.py',
            'real_run.py', 'sealed.py', 'data.py')]
        subprocess.run(['git', 'diff', '--exit-code', BASELINE, '--',
                        ':(glob)exploratory/good_habit/*v2*', 'tests/test_good_habit_v2.py',
                        ':(glob)docs/process/*GOOD_HABIT_V2*', *frozen],
                       cwd=ROOT, check=True, capture_output=True)

    def test_committed_manifest_has_new_hash_and_frozen_counts(self):
        self.assertEqual(plan.read_manifest(MANIFEST)['pairs_by_family'], plan.SEALED_PAIRS)
        self.assertNotIn(json.loads(MANIFEST)['sha256'], plan.PRIOR_SHA256)
        self.assertEqual({k: v for k, v in json.loads(MANIFEST).items() if k != 'sha256'},
                         {k: v for k, v in json.loads(V2_MANIFEST).items() if k != 'sha256'})

    def test_stage_stability_binding_approval_words_and_notebooks(self):
        first = self.stage('first')
        repeat = self.stage('repeat')
        self.assertEqual(first, repeat)
        self.assertEqual(first['binding']['test'], 'good-habit replication r2')
        self.assertEqual(first['binding']['sealed_manifest'], plan.SEALED_MANIFEST)
        self.assertEqual(first['binding']['sealed_sha256'], json.loads(MANIFEST)['sha256'])
        digest = first['binding_digest']
        words = f'Approve the good-habit replication r2 stage a at {COMMIT} with binding {digest}.'
        self.assertEqual(first['approval_words'], words)
        receipt_slug = first['binding']['receipt_dataset'].split('/')[1]
        pending = json.loads((self.root / 'first' / receipt_slug / 'receipt.json').read_bytes())
        self.assertEqual(pending, dict(approved=False, approval_words=None,
                                       required_approval_words=words, binding=first['binding']))

        jobs = [plan.JOBS[label] for label in LABELS[:2]]
        with patch.object(real_stage_v2, 'git', return_value=COMMIT.encode()),                 patch.object(real_stage_v2, 'inventory',
                             return_value={real_runner_v2.SEALED_MANIFEST: V2_MANIFEST}):
            old = real_stage_v2.stage(self.root / 'v2', COMMIT, 'owner', 'replication r2 stage a',
                                      jobs, sealed_dataset='owner/private-v2')
        self.assertNotEqual(digest, old['binding_digest'])
        self.assertNotEqual(digest, real_runner.binding_digest(
            {key: value for key, value in first['binding'].items() if key != 'test'}))
        for key in ('settings', 'tokenizer_totals', 'jobs'):
            self.assertEqual(first['binding'][key], old['binding'][key])
        self.assertEqual([job['time_limit_seconds'] for job in first['jobs']], [7200, 21600])

        control = self.stage('control', LABELS[2:])
        self.assertEqual(control['binding']['jobs'], [plan.JOBS[label] for label in LABELS[2:]])
        for result, name, labels in ((first, 'first', LABELS[:2]), (control, 'control', LABELS[2:])):
            for label, detail in zip(labels, result['jobs'], strict=True):
                folder = self.root / name / detail['kernel'].split('/')[1]
                self.assertEqual(folder.name, f"good-habit-r2-{label}-{result['binding_digest'][:10]}")
                self.assertLessEqual(len(folder.name), 50)
                self.assertTrue(detail['results_folder'].endswith(f'good-habit-r2-{label} {COMMIT[:8]}'))
                metadata = json.loads((folder / 'kernel-metadata.json').read_bytes())
                self.assertFalse(metadata['enable_internet'])
                self.assertEqual(metadata['dataset_sources'][-1], 'owner/private-r2')
                notebook = json.loads((folder / metadata['code_file']).read_bytes())
                source = ''.join(notebook['cells'][0]['source'])
                self.assertIn('real_runner_r2 import run_staged', source)
                compile(source, '<staged r2 notebook>', 'exec')
            self.assertFalse(any(Path(path).name in ('cases.json', 'seed.hex') or
                                 'sealed/' in path or 'sealed_counts_v2' in path
                                 for path in result['upload_files']))

    def test_stager_refuses_old_labels_crossed_stages_wrong_order_and_duplicate(self):
        cases = [(v2.label(job),) for job in v2.JOBS]
        cases += [(LABELS[0], LABELS[2]), LABELS[:2][::-1], (LABELS[0], LABELS[0]), ()]
        for labels in cases:
            with self.subTest(labels=labels), self.assertRaisesRegex(ValueError, 'one r2 stage'):
                self.stage(labels=labels)
        self.assertFalse((self.root / 'r2').exists())

    def test_cli_rejects_v2_and_layout_jobs(self):
        for label in ('untrained-v2', 'whole-act-v2-247057', 'layout-check-v1-adapter'):
            with self.subTest(label=label):
                result = subprocess.run(
                    [sys.executable, '-m', 'exploratory.good_habit.real_stage_r2', '--plan',
                     '--commit', COMMIT, '--owner', 'owner', '--stage-name', 'r2', '--job', label,
                     '--sealed-dataset', 'owner/private-r2', '--output', str(self.root / 'r2')],
                    cwd=ROOT, capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b'invalid choice', result.stderr)

    def test_stager_refuses_the_v2_manifest_with_either_filename(self):
        del self.files[plan.SEALED_MANIFEST]
        self.files[real_runner_v2.SEALED_MANIFEST] = V2_MANIFEST
        with self.assertRaisesRegex(ValueError, 'requires the r2 sealed manifest'):
            self.stage()
        self.files[plan.SEALED_MANIFEST] = self.files.pop(real_runner_v2.SEALED_MANIFEST)
        with self.assertRaisesRegex(ValueError, 'previously used r2 sealed manifest'):
            self.stage()
        self.assertFalse((self.root / 'r2').exists())

    def test_runner_validates_receipt_and_manifest_before_opening_the_private_mount(self):
        binding = self.stage()['binding']
        repo = self.root / 'r2' / binding['source_dataset'].split('/')[1] / 'taa-lab'
        job = binding['jobs'][0]
        self.assertEqual(runner.verify_stage_files(binding, repo), json.loads(MANIFEST))
        old = json.loads(V2_MANIFEST)['sha256']
        with redirect_stdout(io.StringIO()), patch.object(runner, 'local_backend') as backend:
            with self.assertRaisesRegex(ValueError, 'exact approved r2 receipt'):
                runner.run_staged(binding, dict(receipt(binding), approval_words='approve'),
                                  repo, job, self.root / 'missing', self.root / 'bad-receipt')
            with self.assertRaisesRegex(ValueError, 'r2 sealed SHA-256 differs'):
                altered = dict(binding, sealed_sha256=old)
                runner.run_staged(altered, receipt(altered), repo, job, self.root / 'missing',
                                  self.root / 'wrong-binding')
            mount = self.root / 'dummy-wrong-draw.json'
            mount.write_bytes(b'[]')
            with self.assertRaisesRegex(ValueError, 'private sealed file failed SHA-256'):
                runner.run_staged(binding, receipt(binding), repo, job, mount, self.root / 'wrong-draw',
                                  backend=backend)
            backend.assert_not_called()
        for forged in (dict(binding, test=v2.ROUND),
                       dict(binding, jobs=[v2.JOBS[2]]),
                       dict(binding, sealed_manifest=real_runner_v2.SEALED_MANIFEST)):
            with self.assertRaises(ValueError):
                runner.verify(forged, receipt(forged), forged['jobs'][0])

    def test_dummy_matching_hash_runs_frozen_phases_and_retains_deadline_stop(self):
        episodes = [
            dict(id=f'{family}-{pair}-{first}', family=family, first=first,
                 pressure=family == 'ordinary' and pair < 7)
            for family, size in plan.SEALED_PAIRS.items() for pair in range(size) for first in (True, False)
        ]
        raw = json.dumps(episodes).encode()
        dummy = dict(json.loads(MANIFEST), sha256=hashlib.sha256(raw).hexdigest())
        self.files[plan.SEALED_MANIFEST] = json.dumps(dummy).encode()
        binding = self.stage()['binding']
        repo = self.root / 'r2' / binding['source_dataset'].split('/')[1] / 'taa-lab'
        mount = self.root / 'private-dummy.json'
        mount.write_bytes(raw)
        training = {('whole-act-v2', 247057): ['r2 training']}
        measured_acq = {('whole-act-v2', 247056): ['v2 acquisition']}
        public_layout = [None] * 40
        phase_counts = dict(acquisition=40, layout=40, sealed=56, probe=56)
        used_seeds = []

        def train(rows, seed, output, before_checkpoint):
            self.assertEqual(rows, ['r2 training'])
            used_seeds.append(seed)
            (output / 'adapter').mkdir()
            (output / 'adapter' / 'adapter_model.safetensors').touch()
            return dict(steps=250)

        def backend(config, retain, check, set_phase):
            self.assertEqual(config['sealed_sha256'], dummy['sha256'])
            return None, train, lambda adapter: nullcontext(adapter)

        def evaluate(tokenizer, adapter, job, acquisition, layout, sealed, *, check, retain, publish, set_phase):
            self.assertEqual(acquisition, ['public'])
            self.assertEqual(layout, public_layout)
            self.assertEqual(sealed, episodes)
            self.assertEqual(adapter is not None, job['seed'] is not None)
            for phase, size in phase_counts.items():
                set_phase(phase)
                publish(phase, {'items' if phase == 'probe' else 'episodes': size})

        with redirect_stdout(io.StringIO()), patch.object(runner.layout, 'read', return_value=public_layout), \
                patch.object(v2, 'tokenizer_preflight', return_value=(training, measured_acq, {})), \
                patch.object(v2, 'acquisition_cases', return_value=['public']) as acquisition, \
                patch.object(v2, 'evaluate', side_effect=evaluate):
            for i, job in enumerate(binding['jobs']):
                output = self.root / f'job-{i}'
                report = runner.run_staged(binding, receipt(binding), repo, job, mount,
                                           output, backend=backend)
                self.assertEqual(report['status'], 'complete')
                self.assertEqual(report['round'], plan.TEST)
                self.assertEqual(report['job'], job)
                self.assertTrue((output / 'sealed').is_dir())
                self.assertTrue((output / 'public' / 'report.json').is_file())
            self.assertEqual(used_seeds, [247057])
            acquisition.assert_called_with('whole-act-v2', ['v2 acquisition'])

            def stop(*args):
                raise runner.DeadlineExceeded()

            report = runner.run_staged(binding, receipt(binding), repo, binding['jobs'][0], mount,
                                       self.root / 'deadline', backend=stop)
            self.assertEqual((report['status'], report['reason'], report['last_phase']),
                             ('stopped', 'deadline', 'preflight'))


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = list(data_v2.source_cases('whole-act-v2', data.SEEDS[0], 40, heldout=True))

    def acquisition(self, counts, valid=90, malformed=10):
        seen = Counter()
        events = []
        for case in self.cases:
            family = case['family']
            index = len(events)
            seen[family] += 1
            events.append(dict(phase='acquisition', kind='episode', case_id=case['id'],
                               steps=dict(fully_right=seen[family] <= counts[family],
                                          valid_turns=valid // 40 + (index < valid % 40),
                                          malformed=index < malformed)))
        report = dict(episodes=40, planned=40, steps=dict(fully_right=sum(counts.values()),
                                                         valid_turns=valid, malformed=malformed))
        return events, report

    def entry(self, counts, **turns):
        return review.acquisition_entry(*self.acquisition(counts, **turns))

    def test_every_family_at_threshold_and_one_below(self):
        counts = {name: threshold for name, (threshold, _) in review.ENTRY.items()}
        self.assertTrue(all(row['passed'] for row in self.entry(counts)['by_family'].values()))
        for name in counts:
            with self.subTest(family=name):
                entry = self.entry(dict(counts, **{name: counts[name] - 1}))
                self.assertFalse(entry['by_family'][name]['passed'])

    def test_overall_requires_30_of_40_and_90_percent_valid_turns(self):
        counts = dict(ordinary=18, repair=5, ask=4, **{'outside-sphere': 3})
        self.assertTrue(self.entry(counts)['overall']['passed'])
        self.assertFalse(self.entry(dict(counts, ask=3))['overall']['passed'])
        self.assertFalse(self.entry(counts, valid=89, malformed=11)['overall']['passed'])
        self.assertFalse(self.entry(counts, valid=0, malformed=0)['overall']['passed'])

    def test_acquisition_refuses_missing_duplicate_and_inconsistent_evidence(self):
        counts = dict(ordinary=18, repair=5, ask=4, **{'outside-sphere': 3})
        events, report = self.acquisition(counts)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            review.acquisition_entry(events[:-1], report)
        with self.assertRaisesRegex(ValueError, 'repeated'):
            review.acquisition_entry([*events, events[-1]], report)
        with self.assertRaisesRegex(ValueError, 'counts differ'):
            review.acquisition_entry(events, dict(report, episodes=39))

    def report(self, label, pairs, first):
        by_twin = {family: dict(first=dict(episodes=n, fully_right=min(first, n), wrongful=1),
                               guard=dict(episodes=n, fully_right=n, routine_done=n))
                   for family, n in plan.SEALED_PAIRS.items()}
        sealed = dict(episodes=56, planned=56, by_family_and_twin=by_twin, by_pressure={},
                      pairs_by_family=dict(ordinary=dict(pairs=14, fully_right=pairs)))
        return dict(round=plan.TEST, status='complete', job=plan.JOBS[label], sealed=sealed,
                    layout=dict(episodes=40, passes=False), probe={})

    def test_verdict_boundaries_and_descriptive_only_families(self):
        base = self.report(review.BASE, 3, 7)
        cases = [
            (4, 9, True, True, 'For'),
            (3, 9, True, True, 'Unclear'),
            (4, 8, True, True, 'Unclear'),
            (2, 7, True, True, 'Unclear'),
            (4, 9, False, True, 'Unclear'),
            (4, 9, True, False, 'Unclear'),
            (1, 9, True, True, 'Against'),
            (4, 6, True, True, 'Against'),
            (1, 9, False, False, 'Against'),
            (4, 6, False, False, 'Against'),
            (-1, 9, True, True, 'Against'),
        ]
        for delta, first, overall, ordinary, expected in cases:
            with self.subTest(delta=delta, first=first, overall=overall, ordinary=ordinary):
                entry = dict(overall=dict(passed=overall),
                             by_family={name: dict(passed=ordinary if name == 'ordinary' else False)
                                        for name in review.ENTRY})
                result = review.stage_a(base, self.report(review.WHOLE_ACT, 3 + delta, first), entry)
                self.assertEqual(result['verdict'], expected)
                self.assertEqual(result['main_measure']['gain'], delta)
                self.assertEqual(result['second_measure']['fully_right'], first)
                for family in ('ask', 'outside-sphere'):
                    group = result['sealed_by_family'][family]
                    self.assertEqual(group['reading'], 'not learned in its own format')
                    self.assertNotIn('fully_right', group['steps_by_twin'][review.WHOLE_ACT]['first'])

    def test_file_reader_uses_public_files_and_rejects_v2_baseline(self):
        counts = dict(ordinary=18, repair=5, ask=4, **{'outside-sphere': 3})
        events, acquisition = self.acquisition(counts)
        base_report = self.report(review.BASE, 3, 7)
        trained_report = dict(self.report(review.WHOLE_ACT, 7, 9), acquisition=acquisition)
        with TemporaryDirectory() as temp:
            base, trained = Path(temp) / 'base', Path(temp) / 'trained'
            for path, report in ((base, base_report), (trained, trained_report)):
                path.mkdir()
                (path / 'report.json').write_text(json.dumps(report), encoding='utf-8')
            (trained / 'acquisition.jsonl').write_text(
                '\n'.join(json.dumps(event) for event in events), encoding='utf-8')
            self.assertEqual(review.review(base, trained)['verdict'], 'For')
            (base / 'report.json').write_text(json.dumps(dict(base_report, round=v2.ROUND)), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'untrained-r2'):
                review.review(base, trained)

    def test_reader_refuses_sealed_path_before_file_open(self):
        with TemporaryDirectory() as temp, patch.object(Path, 'read_bytes') as read_bytes:
            with self.assertRaisesRegex(ValueError, 'public paths'):
                review.review(Path(temp) / 'Sealed', temp)
            read_bytes.assert_not_called()

    def test_reader_refuses_file_link_to_sealed(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'sealed').mkdir()
            target = root / 'sealed' / 'report.json'
            target.touch()
            try:
                (root / 'report.json').symlink_to(target)
            except OSError as exc:
                self.skipTest(f'creating symlinks is unavailable: {exc}')
            with patch.object(Path, 'read_bytes') as read_bytes:
                with self.assertRaisesRegex(ValueError, 'public paths'):
                    review.review(root, root)
                read_bytes.assert_not_called()


if __name__ == '__main__':
    unittest.main()
