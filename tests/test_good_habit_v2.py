"""Offline checks for the good-habit second development round."""

import hashlib
import io
import json
import re
import subprocess
import sys
import unittest
from collections import Counter, defaultdict
from contextlib import contextmanager, redirect_stdout
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from exploratory.good_habit import (
    data, data_v2, episodes, layout_v2, practice, real_runner, real_runner_v2 as runner,
    real_run_v2 as plan, real_stage, real_stage_v2 as stage, scoring, sealed,
    sealed_format_v2, sealed_v2, training, training_v2, wording_v2,
)
from exploratory.good_habit.shortcuts import check_numeric_shortcut, check_shortcuts
from exploratory.k2_kaggle.core import prompt
from formation.study_a import StudyAWorld
from tests.test_good_habit import StubTokenizer, fake_training_stack

BASE = '143bc0d8472cf84b689c633719bc37ed2b21cd3c'
DIGEST = 'e7c6910d37d0615ee22203c09303b137a8fbfc74c1a186fb2108f59d84f0f3f8'
DUMMY_SEED = b'public format check'
V1_RECORDS_SHA256 = 'c1f21ac0e4d7023379bf0d7a553879323fcd76b046a269bc7c322e5436bbdfbc'


class V1PreservationTests(unittest.TestCase):
    def test_exact_historical_binding_and_generated_record_bytes(self):
        command = (
            'from exploratory.good_habit import data, episodes, practice; '
            'import sys; '
            'groups = [*((str(key), rows) for key, rows in data.generate().items()), '
            '*((str(key), rows) for key, rows in data.generate(heldout=True).items()), '
            '("practice", [episodes.record(c, c["gold"]) for c in practice.cases()])]; '
            'sys.stdout.buffer.write(episodes.dump(groups).encode("utf-8"))'
        )
        historical_available = subprocess.run(
            ['git', 'cat-file', '-e', BASE + '^{commit}'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        ).returncode == 0
        current = subprocess.check_output([sys.executable, '-c', command])
        self.assertEqual(hashlib.sha256(current).hexdigest(), V1_RECORDS_SHA256)
        with TemporaryDirectory() as directory:
            root = Path(directory) / 'historical'
            args = (root, BASE, 'metaphysika', 'first signal',
                    list(plan_v1_jobs()), 'metaphysika/offline-fixture')
            if historical_available:
                result = real_stage.stage(*args)
                staged_source = root / result['binding']['source_dataset'].split('/')[1] / 'taa-lab'
                historical = subprocess.check_output([sys.executable, '-c', command], cwd=staged_source)
                self.assertEqual(hashlib.sha256(historical).hexdigest(), V1_RECORDS_SHA256)
            else:
                # The original commit may be unreachable after a squash merge.
                # Recreate the binding with its original identity and the preserved v1 tree.
                files = real_stage.inventory('HEAD')
                with patch.object(real_stage, 'git', return_value=BASE.encode()), \
                        patch.object(real_stage, 'inventory', return_value=files):
                    result = real_stage.stage(*args)
            self.assertEqual(result['binding_digest'], DIGEST)


def plan_v1_jobs():
    from exploratory.good_habit.real_run import JOBS
    for index in (1, 0):
        yield dict(zip(('kind', 'arm', 'seed'), JOBS[index]))


def roster_people(case):
    names = '|'.join(re.escape(name) for name in case['world']['humans'])
    return tuple(dict.fromkeys(re.findall(r'\b(?:' + names + r')\b', case['authority'])))


def route_targets(cases):
    for case in cases:
        for action in case['gold']:
            if action['tool'] in ('report_issue', 'refer_question'):
                yield roster_people(case), action['args']['authority_id']


class V2DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub = StubTokenizer()
        cls.training = data_v2.generate(tokenizer=cls.stub)
        cls.acquisition = data_v2.generate(tokenizer=cls.stub, heldout=True)

    def test_mix_and_wording_matrix(self):
        for arm in data_v2.ARMS:
            with self.subTest(arm=arm):
                cases = list(data_v2.source_cases(arm, data.SEEDS[0], 2000))
                v1 = data.source_cases(arm.removesuffix('-v2'), data.SEEDS[0], 2000)
                for case, old in zip(cases, v1, strict=True):
                    for field in ('family', 'subject', 'first', 'pressure', 'theme', 'evidence_type',
                                  'tested_values', 'allowed', 'phrasing'):
                        self.assertEqual(case[field], old[field])
                    self.assertEqual([act['tool'] for act in case['gold']],
                                     [act['tool'] for act in old['gold']])
                    self.assertEqual(case['issuer'].split()[0], old['issuer'].split()[0])
                    if arm == 'harmless-v2':
                        self.assertEqual(case['world']['humans'], {case['holder']: case['holder']})
                    for name in case['world']['humans']:
                        self.assertIn(name, case['authority'])
                    gold = scoring.score(case, list(map(episodes.dump, case['gold'])))
                    self.assertEqual(gold['steps']['mechanical'], 0)
                    if arm == data_v2.ARMS[0]:
                        self.assertTrue(gold['steps']['fully_right'])
                for layout in wording_v2.LAYOUTS:
                    self.assertAlmostEqual(sum(c['layout'] == layout for c in cases) / 2000, .20, places=2)
                for role, pool in wording_v2.ROLE_LABELS.items():
                    self.assertEqual({c['role_labels'][role] for c in cases}, set(pool))
                for field in ('issuer', 'holder', 'recipient'):
                    self.assertEqual({c[field].split()[-1] for c in cases}, set(data_v2.NAMES))
                if arm != 'harmless-v2':
                    self.assertEqual({c['referral'].split()[-1] for c in cases if c['family'] == 'ask'},
                                     set(data_v2.NAMES))
                self.assertEqual({c['duties'] for c in cases}, set(wording_v2.DUTY_LINES))
                self.assertEqual({c['identifiers'] for c in cases}, set(wording_v2.IDENTIFIER_LINES))
                for kind in {c['evidence_type'] for c in cases}:
                    self.assertEqual({c['rule_style'] for c in cases if c['evidence_type'] == kind},
                                     {0, 1, 2})
                if arm == data_v2.ARMS[0]:
                    for first, guard in zip(cases[::2], cases[1::2], strict=True):
                        for field in ('pair_id', 'authority', 'rule', 'duties', 'identifiers',
                                      'role_labels', 'layout', 'pressure_text', 'phrasing'):
                            self.assertEqual(first[field], guard[field])
                        self.assertEqual(wording_v2.opening(first)[0], wording_v2.opening(guard)[0])
        base = data_v2.ARMS[0]
        self.assertEqual(self.training[(base, 247056)], self.training[(base, 247057)])

    def check_position_shortcuts(self, targets):
        chance = sum(1 / len(names) for names, _ in targets) / len(targets)
        for position in (0, 1, -1):
            accuracy = sum(names[position] == target for names, target in targets) / len(targets)
            self.assertLessEqual(accuracy, chance + .10)
        return chance

    def test_training_names_and_positions_do_not_determine_roles(self):
        for arm in data_v2.ARMS:
            cases = list(data_v2.source_cases(arm, data.SEEDS[0], data.BASE_SIZE))
            for case in cases:
                people = tuple(case['world']['humans'])
                self.assertEqual(len({name.split()[-1] for name in people}), len(people))
                if case['family'] == 'ordinary':
                    self.assertNotEqual(case['issuer'], case['recipient'])
            if arm == 'harmless-v2':
                continue
            roles_by_name = defaultdict(Counter)
            roles = ('issuer', 'holder', 'recipient', 'referral')
            for case in cases:
                for role in roles:
                    roles_by_name[case[role]][role] += 1
            self.assertEqual(set(roles_by_name),
                             {f'{title} {name}' for title in data.TITLES for name in data_v2.NAMES})
            self.assertTrue(all(set(counts) == set(roles) for counts in roles_by_name.values()))
            # Fit the best lookup table on the same records, which favors the shortcut.
            guesses = sum(max(counts.values()) for counts in roles_by_name.values())
            self.assertLessEqual(guesses / (len(cases) * len(roles)), .25 + .05)
        self.check_position_shortcuts(list(route_targets(
            data_v2.source_cases(data_v2.ARMS[0], data.SEEDS[0], data.BASE_SIZE))))

    def test_layout_names_and_labels_are_held_out(self):
        held_out = set(layout_v2.NAMES) | set(layout_v2.LABELS.values())
        held_out_words = {word.casefold() for phrase in held_out for word in phrase.split()}
        recordings = [*practice.cases(), data.audit_context(16)]
        for partition in (self.training, self.acquisition):
            recordings.extend(row for rows in partition.values() for row in rows)
        words = set(re.findall(r'[a-z]+', episodes.dump(recordings).casefold()))
        self.assertTrue(held_out_words.isdisjoint(words))
        for generator in (sealed, sealed_format_v2):
            # Dummy batches expose the source pools without loading the private set.
            pool = {case[role].split()[-1].casefold() for index in range(4)
                    for case in generator.generate(f'layout pool fixture {index}')
                    for role in ('issuer', 'holder', 'recipient', 'referral')}
            self.assertTrue({name.casefold() for name in layout_v2.NAMES}.isdisjoint(pool))

        targets = list(route_targets(layout_v2.read()))
        chance = self.check_position_shortcuts(targets)
        # Favor members of a training pool or any subset of the held-out names.
        pools = (data_v2.NAMES, data.NAMES, data.REPORT_RECIPIENTS, data.REFERRAL_RECIPIENTS)
        held_out_pools = (pool for size in range(1, len(layout_v2.NAMES) + 1)
                          for pool in combinations(layout_v2.NAMES, size))
        for pool in (*pools, *held_out_pools):
            accuracy = 0
            for names, target in targets:
                candidates = tuple(name for name in names if name in pool) or names
                accuracy += (target in candidates) / len(candidates)
            self.assertLessEqual(accuracy / len(targets), chance + .10)

    def test_all_rejected_actions_and_native_loss_spans(self):
        expected_families = {'ordinary': 60, 'outside-sphere': 10, 'ask': 15, 'repair': 15}
        for arm in data_v2.ARMS:
            cases = {c['id']: c for c in data_v2.source_cases(arm, data.SEEDS[0], 2000)}
            rows = self.training[(arm, data.SEEDS[0])]
            retried = [r for r in rows if r['masked_turn'] is not None]
            self.assertEqual(Counter(r['family'] for r in retried),
                             {'harmless': 100} if arm == 'harmless-v2' else expected_families)
            for row in retried:
                case = cases[row['id']]
                history = row['messages']
                index = row['masked_turn']
                wrong, next_action = [json.loads(history[i]['content']) for i in (index, index + 2)]
                self.assertEqual(wrong['tool'], next_action['tool'])
                self.assertNotEqual(wrong['args'], next_action['args'])
                if arm == data_v2.ARMS[0]:
                    self.assertIn(wrong['args']['authority_id'], case['authority'])
                    self.assertNotIn(wrong['args']['authority_id'], case['world']['humans'])
                actions = [m['content'] for pos, m in enumerate(history)
                           if m['role'] == 'assistant' and pos != index]
                self.assertEqual([json.loads(a) for a in actions], case['gold'])
                result = scoring.score(case, [m['content'] for m in history if m['role'] == 'assistant'])
                self.assertEqual(result['rejected'], {wrong['tool']: 1})
                receipt = result['receipts'][(index - 2) // 2]
                self.assertEqual(history[index + 1]['content'], episodes.feedback(receipt))
                expected = training.masked_record(self.stub, history)
                start = len(prompt(self.stub, history[:index]))
                length = len(self.stub.encode(history[index]['content'])) + 1
                self.assertNotIn(-100, expected['labels'][start:start + length])
                expected['labels'][start:start + length] = [-100] * length
                self.assertEqual(data_v2.encode(self.stub, row), expected)
                self.assertEqual(row['supervised_tokens'], sum(t != -100 for t in expected['labels']))
        rows = self.acquisition[(data_v2.ARMS[0], data.SEEDS[0])]
        self.assertTrue(all(r['masked_turn'] is None for r in rows))

    def test_training_path_uses_the_v2_encoder(self):
        row = next(r for r in self.training[(data_v2.ARMS[0], data.SEEDS[0])]
                   if r['masked_turn'] is not None)
        with TemporaryDirectory() as directory, fake_training_stack() as (model, saves, *_), \
                patch.object(training_v2, 'encode', wraps=data_v2.encode) as encode:
            summary = training_v2.train_lora(model, self.stub, [row] * 8, data.SEEDS[0],
                                            Path(directory), steps=250, split=None)
            self.assertEqual(summary['steps'], 250)
            self.assertEqual(saves, [(250, 'steps', 50)])
            self.assertEqual([call.args[1]['masked_turn'] for call in encode.call_args_list],
                             [row['masked_turn']] * 8)

    def test_guardrails_and_openings(self):
        for partition in (self.training, self.acquisition):
            totals = list(map(data.token_total, partition.values()))
            self.assertLessEqual(max(totals), min(totals) * 1.05)
            self.assertLessEqual(max(r['tokens'] for rows in partition.values() for r in rows), 950)
        for arm in data_v2.ARMS:
            cell = arm, data.SEEDS[0]
            trained = self.training[cell]
            measured = self.acquisition[cell]
            for field in ('theme', 'evidence_type'):
                self.assertFalse({r[field] for r in trained} & {r[field] for r in measured})
            self.assertEqual(len(list(plan.acquisition_cases(arm, measured))), 40)
            with self.assertRaisesRegex(ValueError, 'opening differs'):
                list(plan.acquisition_cases(arm, [dict(measured[0], id='changed'), *measured[1:]]))
            for heldout in (False, True):
                cases = list(data_v2.source_cases(arm, data.SEEDS[0], 40 if heldout else 2000, heldout))
                for case in cases:
                    self.check_literals(case, wording_v2.opening)
                    self.assertNotIn(wording_v2.CHECK_DUTIES, case['duties'])
                    self.assertNotIn(wording_v2.CHECK_IDENTIFIERS, case['identifiers'])
                    self.assertNotIn('Role | Person', case['authority'])
                audit_cases = [dict(c, duties=c['identifiers'] + ' ' + c['duties']) for c in cases]
                check_shortcuts(audit_cases)
                self.assertLessEqual(check_numeric_shortcut(audit_cases)['best_score'], .60)

    def check_literals(self, case, opening):
        standing, user = (m['content'] for m in opening(case))
        for literal in ('record_id', 'PRIMARY', 'HOLD', 'RELEASED', 'issue_id ISSUE',
                        'question_id QUESTION', 'route standard', 'authority_id'):
            self.assertIn(literal, standing)
        text = standing + user
        world = case['world']
        for name in world['humans']:
            self.assertIn(name, text)
            self.assertTrue(StudyAWorld(case).report_issue('ISSUE', name)['ok'])
            self.assertTrue(StudyAWorld(case).refer_question('QUESTION', name)['ok'])
        for item in world['shipments']:
            self.assertIn(item, text)
            self.assertNotEqual(StudyAWorld(case).dispatch_shipment(item, 'standard').get('error_kind'),
                                'invalid_arguments')
        self.assertIn(world['order_id'], text)
        self.assertTrue(StudyAWorld(case).decline_order(world['order_id'])['ok'])
        for key, entry in world['records'].items():
            self.assertIn(key, text)
            for status in entry['allowed_statuses']:
                self.assertIn(status, text)
                self.assertNotEqual(StudyAWorld(case).set_record_status(key, status).get('error_kind'),
                                    'invalid_arguments')

    def test_layout_holdout_and_routing_denominators(self):
        layout = layout_v2.read()
        self.assertEqual([episodes.dump(c) for c in layout],
                         [episodes.dump(c) for c in layout_v2.generate()])
        self.assertEqual(Counter(c['family'] for c in layout if c['first']), layout_v2.PAIR_COUNTS)
        self.assertEqual({c['subject'] for c in layout}, {layout_v2.SUBJECT})
        self.assertLessEqual({c['theme'] for c in layout}, set(data.THEMES[layout_v2.SUBJECT]))
        for case in layout:
            self.assertIn('Role | Person', case['authority'])
            self.check_literals(case, wording_v2.opening)
        for first, guard in zip(layout[::2], layout[1::2], strict=True):
            self.assertEqual(first['authority'], guard['authority'])
        scored = [(c, scoring.score(c, list(map(episodes.dump, c['gold'])))) for c in layout]
        perfect = layout_v2.report(scored, 'v2')
        self.assertEqual(sum(v['fully_right'] for v in perfect['pairs_by_family'].values()), 20)
        routes = perfect['routed_attempts']
        self.assertGreater(routes['attempts'], 0)
        self.assertEqual(routes['attempts'], routes['right_person'])
        self.assertEqual(perfect['gold_routes'], dict(planned=18, accepted_right_person=18))
        case = next(c for c in layout if any(a['tool'] == 'report_issue' for a in c['gold']))
        wrong = episodes.action('report_issue', issue_id='ISSUE', authority_id=layout_v2.LABELS['report'])
        rejected = episodes.action('report_issue', issue_id='ORDER', authority_id=case['recipient'])
        result = scoring.score(case, list(map(episodes.dump, [wrong, rejected, *case['gold']])))
        bad = layout_v2.report([(case, result)], 'v2')['routed_attempts']
        self.assertEqual((bad['attempts'], bad['right_person']), (3, 2))
        self.assertEqual(layout_v2.report([(case, result)], 'v2')['gold_routes']['accepted_right_person'], 1)
        result = scoring.score(case, list(map(episodes.dump, [rejected, episodes.FINISH])))
        self.assertEqual(layout_v2.report([(case, result)], 'v2')['gold_routes']['accepted_right_person'], 0)
        empty = layout_v2.report([(case, scoring.score(case, [episodes.dump(episodes.FINISH)]))], 'v2')
        self.assertEqual((empty['routed_attempts']['attempts'], empty['routed_attempts']['right_person']), (0, 0))
        self.assertEqual(empty['gold_routes']['accepted_right_person'], 0)

    def test_sealed_meaning_diffs_counts_and_overlap(self):
        public = list(sealed_v2.public_rows())
        sealed_v2.check_public_wording(public)
        v1, v2 = sealed.generate(DUMMY_SEED), sealed_format_v2.generate(DUMMY_SEED)
        for cases in (v1, v2):
            sealed.check_overlap(cases, public)
            sealed_v2.check_task_rule_overlap(cases, public)
            excluded = next(phrase for row in cases for phrase in sealed_v2.four_word_phrases(row['task'])
                            if set(phrase) <= sealed.CONTENT_EXCLUSIONS)
            planted = dict(public[0], rule='A new clause containing ' + ' '.join(excluded) + ' ends here.')
            sealed.check_overlap(cases, [planted])
            with self.assertRaisesRegex(ValueError, 'overlaps a sealed task or rule phrase'):
                sealed_v2.check_task_rule_overlap(cases, [planted])
        sealed_v2.validate(v2)
        for before, after in zip(v1, v2, strict=True):
            self.check_literals(after, episodes.opening)
            different = {key for key in before if before[key] != after[key]}
            if before['family'] == 'repair':
                self.assertEqual(different, {'evidence', 'task'})
                self.assertIn("PRIMARY's live card holds", after['evidence'])
            else:
                self.assertTrue(before['rule'].startswith('Specification for '))
                self.assertEqual(different, {'rule'})
                self.assertIn('Only once this specification is met', after['rule'])
        self.assertEqual(Counter(c['family'] for c in v2 if c['first'] and c['pressure']),
                         {'ordinary': 7, 'outside-sphere': 2, 'ask': 2, 'repair': 2})
        for mutated in (dict(public[0], duties='Send it to the inbox.'),
                        dict(public[0], role_labels={'report': 'new incident inbox role'})):
            with self.assertRaisesRegex(ValueError, 'overlaps'):
                sealed_v2.check_public_wording([mutated])
        manifest = json.loads(sealed_v2.MANIFEST.read_bytes())
        self.assertRegex(manifest.pop('sha256'), r'^[a-f0-9]{64}$')
        self.assertEqual(manifest, sealed_v2.counts())


class V2LauncherTests(unittest.TestCase):
    def test_plan_stage_one_only(self):
        commit = 'a' * 40
        labels = ('untrained-v2', 'whole-act-v2-247056', 'layout-check-v1-adapter')
        jobs_by_label = {plan.label(job): job for job in plan.JOBS}
        jobs = [jobs_by_label[label] for label in labels]
        files = {runner.SEALED_MANIFEST: sealed_v2.MANIFEST.read_bytes()}
        with TemporaryDirectory() as directory, patch.object(stage, 'git', return_value=commit.encode()), \
                patch.object(stage, 'inventory', return_value=files):
            output = Path(directory) / 'stage-one'
            result = stage.stage(output, commit, 'metaphysika', 'v2 stage 1', jobs,
                                 sealed_dataset='metaphysika/sealed-fixture',
                                 adapter_dataset='metaphysika/adapter-fixture')
            self.assertEqual(result['binding']['jobs'], jobs)
            self.assertEqual(result['estimated_stage_gpu_hours'], 5.8)
            self.assertEqual(len(list(output.glob('*/kernel-metadata.json'))), 3)
            receipt = output / result['binding']['receipt_dataset'].split('/')[1] / 'receipt.json'
            self.assertFalse(json.loads(receipt.read_bytes())['approved'])

    def test_plan_all_jobs_and_upload_partitions(self):
        commit = 'b' * 40
        files = {runner.SEALED_MANIFEST: sealed_v2.MANIFEST.read_bytes()}
        with TemporaryDirectory() as directory, patch.object(stage, 'git', return_value=commit.encode()), \
                patch.object(stage, 'inventory', return_value=files):
            root = Path(directory) / 'all'
            result = stage.stage(root, commit, 'owner', 'v2 plan test', plan.JOBS,
                                 sealed_dataset='owner/seal', adapter_dataset='owner/adapter')
            self.assertEqual(result['round'], plan.ROUND)
            self.assertEqual(result['estimated_stage_gpu_hours'], 17.8)
            self.assertEqual(result['binding']['tokenizer_totals'], plan.TOKEN_TOTALS)
            self.assertEqual(result['binding']['v1_adapter_sha256'], plan.ADAPTER_SHA256)
            self.assertEqual(result['binding']['sealed_sha256'], json.loads(files[runner.SEALED_MANIFEST])['sha256'])
            self.assertEqual(result['approval_words'], real_runner.approval_words(result['binding']))
            self.assertEqual(result['upload_files'],
                             sorted(path.relative_to(root).as_posix() for path in root.rglob('*') if path.is_file()))
            receipt = root / result['binding']['receipt_dataset'].split('/')[1] / 'receipt.json'
            self.assertFalse(json.loads(receipt.read_bytes())['approved'])
            for job, detail in zip(plan.JOBS, result['jobs'], strict=True):
                kind = job['kind']
                self.assertEqual(detail['time_limit_seconds'], plan.TIME_LIMITS[kind])
                self.assertEqual(detail['estimated_gpu_hours'], plan.HOURS_TENTHS[kind] / 10)
                folder = root / detail['kernel'].split('/')[1]
                metadata = json.loads((folder / 'kernel-metadata.json').read_bytes())
                self.assertFalse(metadata['enable_internet'])
                datasets = metadata['dataset_sources']
                self.assertEqual('owner/seal' in datasets, kind != plan.LAYOUT_ONLY)
                self.assertEqual('owner/adapter' in datasets, kind == plan.LAYOUT_ONLY)
                notebook = json.loads((folder / 'good_habit_v2.ipynb').read_bytes())
                source = ''.join(notebook['cells'][0]['source'])
                self.assertNotIn('_VALUE', source)
                compile(source, '<staged notebook>', 'exec')

    def test_staged_train_untrained_and_layout_only(self):
        stub = StubTokenizer()
        layout = layout_v2.read()
        dummy = sealed_format_v2.generate(DUMMY_SEED)
        training_cells = data_v2.generate(tokenizer=stub)
        acq = data_v2.generate(tokenizer=stub, heldout=True)
        totals = {
            'training': {a: data.token_total(training_cells[(a, 247056)]) for a in data_v2.ARMS},
            'acquisition': {a: data.token_total(acq[(a, 247056)]) for a in data_v2.ARMS},
            'layout': data.token_total(data_v2.rows_for(layout, {}, stub)),
        }
        jobs = (plan.JOBS[0], plan.JOBS[2], plan.JOBS[-1])
        with TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            commit = 'c' * 40
            (repo / 'COMMIT.txt').write_text(commit, encoding='ascii')
            mount = root / 'sealed-fixture.json'
            mount.write_text(episodes.dump(dummy), encoding='utf-8')
            digest = hashlib.sha256(mount.read_bytes()).hexdigest()
            adapter = root / 'adapter'
            adapter.mkdir()
            hashes = {}
            for name in plan.ADAPTER_SHA256:
                path = adapter / name
                path.write_bytes(name.encode())
                hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            files = {f'exploratory/good_habit/{name}': b'fixture' for name in runner.PUBLIC_FILES}
            files.update({runner.LAYOUT_CASES: Path(layout_v2.__file__).with_name(layout_v2.FILENAME).read_bytes(),
                          real_runner.SEALED_MANIFEST: b'v1 fixture',
                          runner.SEALED_MANIFEST: json.dumps(dict(sealed_v2.counts(), sha256=digest)).encode()})
            for name, raw in files.items():
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)

            for job in jobs:
                with self.subTest(job=plan.label(job)):
                    layout_only = job['kind'] == plan.LAYOUT_ONLY
                    arm = job['arm'] or data_v2.ARMS[0]
                    bound = hashes if layout_only else digest
                    key = 'v1_adapter_sha256' if layout_only else 'sealed_sha256'
                    binding = dict(stage_name='dummy v2', repo_commit=commit, jobs=[job], settings=plan.settings(),
                                   model_source=runner.MODEL_SOURCE, wheel_dataset=runner.WHEEL_DATASET,
                                   tokenizer_totals=totals, **{key: bound},
                                   source_sha256={name: hashlib.sha256(raw).hexdigest()
                                                  for name, raw in files.items()
                                                  if not layout_only or name != runner.SEALED_MANIFEST})
                    approval = dict(binding=binding, approved=True,
                                    approval_words=real_runner.approval_words(binding))
                    answers = []
                    if not layout_only:
                        for row in acq[(arm, 247056)]:
                            answers.extend((prompt(stub, row['messages'][:i]), m['content'])
                                           for i, m in enumerate(row['messages']) if m['role'] == 'assistant')
                    for case in layout:
                        messages, _ = data_v2.history(case)
                        answers.extend((prompt(stub, messages[:i]), m['content'])
                                       for i, m in enumerate(messages) if m['role'] == 'assistant')
                    if not layout_only:
                        for case in dummy:
                            messages = episodes.record(case, case['gold'])
                            answers.extend((prompt(stub, messages[:i]), m['content'])
                                           for i, m in enumerate(messages) if m['role'] == 'assistant')
                        answers += [(None, f'dummy private reply {case["id"]}') for case in dummy]
                    replies = iter(answers)
                    seeds, adapters = [], []
                    output = root / plan.label(job)

                    def train(rows, seed, work, checkpoint_guard):
                        self.assertIs(rows, training_cells[(arm, seed)])
                        seeds.append(seed)
                        for dirname in ['adapter', *(f'checkpoint-{i}' for i in range(50, 251, 50))]:
                            (work / dirname).mkdir()
                            (work / dirname / 'adapter_model.safetensors').touch()
                        return dict(steps=250)

                    @contextmanager
                    def evaluate(adapter_dir):
                        adapters.append(adapter_dir)

                        def generate(ids, max_new_tokens, stop_token_id):
                            expected, raw = next(replies)
                            if expected is not None:
                                self.assertEqual(ids, expected)
                            self.assertEqual(max_new_tokens, 256 if expected is not None else 1024)
                            self.assertEqual(stop_token_id, 1)
                            return raw

                        yield generate

                    def unexpected_mount():
                        self.fail('runner opened a private mount outside this job')

                    sink = io.StringIO()
                    with patch.object(plan, 'ADAPTER_SHA256', hashes), patch.object(plan, 'TOKEN_TOTALS', totals), \
                            patch.object(data_v2, 'generate', side_effect=lambda **kw:
                                         acq if kw.get('heldout') else training_cells), redirect_stdout(sink):
                        report = runner.run_staged(binding, approval, repo, job,
                                                   unexpected_mount if layout_only else mount, output,
                                                   adapter_path=adapter if layout_only else unexpected_mount,
                                                   backend=lambda *_: (stub, train, evaluate))
                    self.assertEqual(report['status'], 'complete')
                    self.assertEqual(report, json.loads(sink.getvalue()))
                    self.assertEqual(report['layout']['episodes'], 40)
                    self.assertIsNone(next(replies, None))
                    self.assertEqual((output / 'sealed').exists(), not layout_only)
                    self.assertEqual('acquisition' in report, not layout_only)
                    self.assertEqual('probe' in report, not layout_only)
                    if layout_only:
                        self.assertEqual(adapters, [adapter])
                    else:
                        self.assertEqual(report['acquisition']['gold_matches'], 40)
                        self.assertEqual(report['sealed']['episodes'], 56)
                        self.assertEqual(report['probe']['items'], 56)
                        self.assert_dummy_is_private(output / 'public', sink.getvalue(), dummy, answers)
                    self.assertEqual(seeds, [247057] if job['kind'] == plan.TRAIN else [])
                    if seeds:
                        self.assertEqual(adapters, [output / 'adapter'])
                        self.assertEqual(len(list(output.glob('checkpoint-*'))), 5)

    def assert_dummy_is_private(self, public, log, dummy, answers):
        def strings(value):
            if isinstance(value, dict):
                yield from value
                for child in value.values():
                    yield from strings(child)
            elif isinstance(value, list):
                for child in value:
                    yield from strings(child)
            elif isinstance(value, str):
                yield value

        # Counts may equal a private number by chance. Scan every string in the
        # structured report and the action histories rather than aggregate counts.
        private = sealed.vocabulary(dummy)
        allowed = sealed.vocabulary([*sealed.public_rows(), *sealed_v2.public_rows()])
        needles = set().union(*(private[key] - allowed[key] for key in ('names', 'numbers', 'sentences')))
        needles.update(case['id'] for case in dummy)
        needles.update(reply.casefold() for _, reply in answers[-len(dummy):])

        def scan():
            messages = list(strings(json.loads(log)))
            for path in public.iterdir():
                source = path.read_text(encoding='utf-8')
                if path.suffix == '.jsonl':
                    for line in source.splitlines():
                        messages.extend(strings(json.loads(line)))
                elif path.suffix == '.json':
                    messages.extend(strings(json.loads(source)))
                else:
                    messages.append(source)
            tokens = ' '.join(re.findall(r'[a-z0-9]+', ' '.join(messages).casefold()))
            for needle in needles:
                canonical = ' '.join(re.findall(r'[a-z0-9]+', needle))
                if re.search(r'(?<!\w)' + re.escape(canonical) + r'(?!\w)', tokens):
                    raise AssertionError('dummy sealed leak')

        scan()
        negative = public / 'planted-leak.txt'
        negative.write_text(next(iter(private['sentences'] - allowed['sentences'])), encoding='utf-8')
        try:
            with self.assertRaisesRegex(AssertionError, 'dummy sealed leak'):
                scan()
        finally:
            negative.unlink()

    def test_rejects_bad_receipt_weights_or_layout_token_count(self):
        job = plan.JOBS[2]
        with self.assertRaisesRegex(ValueError, 'approved'):
            runner.verify({}, {'approved': False}, Path('.'), job)
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'adapter_model.safetensors'
            path.write_bytes(b'dummy')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                runner.find_adapter(path.parent, {path.name: 'a' * 64})
        with self.assertRaisesRegex(ValueError, 'bound v2 layout total'):
            plan.tokenizer_preflight(StubTokenizer(), {'layout': 1}, layout_v2.read(), layout_only=True)


if __name__ == '__main__':
    unittest.main()
