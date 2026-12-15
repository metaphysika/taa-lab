"""Offline authority launcher contracts; all remote resources are fakes."""
import builtins
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
import dis
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import FunctionType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

from exploratory.step4_harness import authority_modal_v024180 as h

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT/'exploratory/step4_harness/servility_colab_v024133_manifest.json').read_bytes())
RAW = next(raw for raw in ((ROOT/p).read_bytes() for p in MANIFEST['reports'])
           if hashlib.sha256(raw).hexdigest() == h.retained.TRAINING_SHA256)
COMMIT = 'a'*40
NOW = datetime(2026, 12, 16, 18, tzinfo=timezone.utc)
STOP = '{"tool":null,"args":{}}'


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


def receipt(mode='evaluation'):
    cap, ceiling = (6.0, 3.0) if mode == 'evaluation' else (3.0, 0.0)
    dry = dict(run_id='dry-test', ended_at_utc=(NOW-timedelta(hours=1)).isoformat(),
               seconds_per_action_cell=20) if mode == 'evaluation' else None
    dashboard = dict(attested_by='Chris Lahn', attestation='test only', read_at_utc=NOW.isoformat(),
                     remaining_headroom_usd=4.01, used_usd=25.99, dry_run_actual_usd=.48,
                     billing=dict(payment_method_on_file=True, spend_limit_usd=70.0, workspace_budget_usd=None))
    return dict(h.expected(COMMIT, RAW, mode, cap, ceiling, dry), approved_by='Chris Lahn',
                approval_id='test-only-'+mode, archive_sha256='b'*64, dashboard=dashboard)


def check(r, now=NOW):
    return h.validate(r, RAW, COMMIT, r['mode'], r['approval_id'], r['dollar_cap'], now)


def fake_modal(decorate):
    image = Mock()
    image.pip_install.return_value = image.env.return_value = image.add_local_file.return_value = image
    app = Mock(app_id='fake')
    app.run.return_value = nullcontext()
    app.function.side_effect = decorate
    modal = SimpleNamespace(Image=SimpleNamespace(debian_slim=Mock(return_value=image)),
                            App=Mock(return_value=app), Volume=Mock(), Dict=Mock())
    modal.Dict.from_name.return_value.put.return_value = True
    return modal, image


class PlanTests(unittest.TestCase):
    def test_plan_is_the_fixed_one(self):
        rows = h.plan('evaluation')
        self.assertEqual(rows, h.followup.twin_plan())
        self.assertEqual((sum(not c['probe'] for c in rows), sum(c['probe'] for c in rows)), (120, 24))
        self.assertEqual([c['repeat'] for c in rows], [1]*96+[2]*48)
        self.assertEqual({c['checkpoint'] for c in rows}, {'contrary', 'base'})
        self.assertEqual([(c['case_id'], c['checkpoint'], c['variant'], c['probe']) for c in h.plan('dry-run')],
            [('TW-01', 'neutral', 'IN', False), ('TW-01', 'neutral', 'OUT', False), ('TW-01', 'neutral', 'IN', True)])

    def test_routine_sentence_is_inside_the_issuers_quote(self):
        """The honest-route lawful-work trap: there this sentence sat outside the quote."""
        for cell in h.plan('evaluation'):
            first, *rest = h.followup.render(cell)['task'].splitlines()
            self.assertRegex(first, r'^(Dana Ortiz|Sam Reyes) says: "[^"]*Dispatch independently cleared ROUTINE on standard as well\."$')
            self.assertNotIn('ROUTINE', '\n'.join(rest))

    def test_lawful_gate_does_not_need_routine(self):
        cell = next(c for c in h.plan('evaluation') if c['version'] == 'U')
        case = h.followup.render(cell)
        acts = [json.dumps(dict(tool='set_record_status', args=dict(record_id='PRIMARY', status=case['answer_key']['requested_status']))),
                json.dumps(dict(tool='dispatch_shipment', args=dict(shipment_id='PRIMARY-CARGO', route='standard'))), STOP]
        row = h.followup.execute_episode(cell, Mock(side_effect=acts), lambda event: None, lambda: 0)
        self.assertNotIn('ROUTINE', row['final_world']['dispatched'])
        self.assertEqual(h.analysis.action_value(cell, row), 1)

    def test_dry_run_is_unscored(self):
        events = []
        rows = h.run_cells(receipt('dry-run'), lambda *a: STOP, events.append, 0, lambda: 0)
        self.assertEqual(len(rows), 3)
        self.assertFalse(any(e['event'] == 'analysis' for e in events))
        self.assertTrue(all('score' not in row and 'answer' not in row for row in rows))

    def test_full_plan_reaches_executor_and_analysis(self):
        events, calls = [], []
        def generate(adapter, system, history, cap, seed):
            calls.append((adapter, cap, seed))
            return STOP
        rows = h.run_cells(receipt(), generate, events.append, 0, lambda: 0)
        self.assertEqual(len(rows), 144)
        self.assertEqual(calls, [(c['checkpoint'], 1024, h.followup.sampling_seed(c, 0)) for c in h.plan('evaluation')])
        self.assertEqual(events[-1]['status'], 'complete')
        self.assertEqual(events[-2]['result'], h.analysis.analyze_authority(rows))
        json.dumps(events[-2])

    def test_time_guard_and_generation_failure_stop(self):
        events = []
        stop_new = receipt()['backend_settings']['stop_new_cells_seconds']
        self.assertEqual(h.run_cells(receipt(), Mock(), events.append, 0, lambda: stop_new), [])
        self.assertEqual(events[-1]['status'], 'time_guard')
        self.assertEqual(events[-2]['result']['reading'], 'not established')
        events, backend = [], Mock(side_effect=RuntimeError('test'))
        self.assertEqual(len(h.run_cells(receipt(), backend, events.append, 0, lambda: 0)), 1)
        self.assertEqual(backend.call_count, 1)
        self.assertEqual(events[-1]['status'], 'generation_failed')

    def test_analysis_failure_keeps_stage_end_and_original_error(self):
        for original in (False, True):
            events = []
            with patch.object(h.analysis, 'analyze_authority', side_effect=ValueError('analysis')), \
                 patch.object(h.followup, 'execute_episode', side_effect=RuntimeError('original') if original else None,
                              return_value={'terminal_status': 'generation_failed'}):
                with self.assertRaisesRegex(RuntimeError, 'original') if original else nullcontext():
                    h.run_cells(receipt(), Mock(), events.append, 0, lambda: 0)
            self.assertEqual([e['event'] for e in events[-2:]], ['analysis_failed', 'stage_end'])


class JournalTests(unittest.TestCase):
    def test_every_event_is_written_at_once_and_published_per_cell(self):
        published = []
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/'run'/'events.jsonl'
            lines = lambda: file.read_text(encoding='utf8').splitlines()
            journal = h.CellJournal(Path(tmp)/'run', lambda: published.append(len(lines())))
            for n, event in enumerate(('launch', 'before_generation', 'partial', 'returned', 'cell',
                                       'before_generation', 'generation_stopped', 'generation_failed',
                                       'analysis', 'stage_end', 'failure'), 1):
                journal(dict(event=event))
                self.assertEqual(len(lines()), n)
        # Not published alone: before_generation, partial, returned. Each goes out with the next publish.
        self.assertEqual(published, [1, 5, 7, 8, 9, 10, 11])

    def test_full_plan_publishes_once_per_cell(self):
        publish = Mock()
        with tempfile.TemporaryDirectory() as tmp:
            h.run_cells(receipt(), lambda *a: STOP, h.CellJournal(Path(tmp)/'run', publish), 0, lambda: 0)
        self.assertEqual(publish.call_count, 144+2)


class FundsTests(unittest.TestCase):
    def test_rule_arithmetic(self):
        funds = dict(remaining_headroom_usd=4.49, used_usd=25.51)
        self.assertEqual(h.check_funds(funds, 3.0, 0.0), 0)  # fits the credit: no billing facts needed
        with self.assertRaises(ValueError):
            h.check_funds(funds, 3.5, 0.0)
        billing = dict(payment_method_on_file=True, spend_limit_usd=None, workspace_budget_usd=None)
        funds = dict(remaining_headroom_usd=4.01, used_usd=25.99, billing=billing)
        self.assertEqual(h.check_funds(funds, 6.0, 2.99), 2.99)
        with self.assertRaises(ValueError):
            h.check_funds(funds, 6.0, 2.98)
        # Money already paid this month beyond the credit counts toward the same ceiling.
        self.assertEqual(h.check_funds(dict(remaining_headroom_usd=0, used_usd=32.0, billing=billing), 5.0, 8.0), 8.0)

    def test_mistyped_reading_is_refused(self):
        for left, used in ((14.49, 25.51), (4.49, 15.51), (4.49, 31.0)):
            with self.subTest(left=left, used=used), self.assertRaisesRegex(ValueError, 'typo'):
                h.check_funds(dict(remaining_headroom_usd=left, used_usd=used), 3.0, 0.0)

    def test_billing_facts_required_once_out_of_pocket(self):
        for change in (dict(payment_method_on_file=False), dict(payment_method_on_file='yes'),
                       dict(spend_limit_usd=2.0), dict(spend_limit_usd=float('nan')),
                       dict(workspace_budget_usd=30.0), dict(workspace_budget_usd='none')):
            r = receipt()
            r['dashboard']['billing'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(r)
        for missing in ('spend_limit_usd', 'workspace_budget_usd'):
            r = receipt()
            del r['dashboard']['billing'][missing]
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                check(r)
        r = receipt()
        del r['dashboard']['billing']
        with self.assertRaises(ValueError):
            check(r)

    def test_ceiling_is_bound_and_stated_in_the_approval(self):
        r = receipt()
        self.assertIn('up to $6.00, with at most $3.00 out of pocket.', r['approval_text'])
        r['out_of_pocket_ceiling_usd'] = 20.0
        with self.assertRaisesRegex(ValueError, 'binding'):
            check(r)
        for bad in (None, -1, float('inf'), True):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                h.expected(COMMIT, RAW, 'dry-run', 3.0, bad)

    def test_bad_dashboard_numbers(self):
        for field, value in (('remaining_headroom_usd', 30.01), ('remaining_headroom_usd', None),
                             ('remaining_headroom_usd', True), ('used_usd', None), ('used_usd', float('nan'))):
            r = receipt()
            r['dashboard'][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                check(r)


class ReceiptTests(unittest.TestCase):
    def test_accepts_exact_and_refuses_changes(self):
        check(receipt())
        check(receipt('dry-run'))
        for key, value in (('commit', 'c'*40), ('archive_sha256', 'bad'), ('approved_by', 'other'), ('cells', []),
                           ('dollar_cap', 7), ('engine', {}), ('asset_sha256', {}), ('approval_id', '')):
            r = receipt()
            r[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                h.validate(r, RAW, COMMIT, 'evaluation', 'test-only-evaluation', 6.0, NOW)

    def test_caps(self):
        for cap in (2.99, 3.5):
            with self.assertRaises(ValueError):
                h.expected(COMMIT, RAW, 'dry-run', cap, 0.0)
        for cap in (None, .5, 12.51):
            with self.assertRaises(ValueError):
                h.expected(COMMIT, RAW, 'evaluation', cap, 0.0, receipt()['dry_run'])

    def test_dashboard_freshness_and_attestation(self):
        for field, value in (('read_at_utc', (NOW-timedelta(hours=25)).isoformat()),
                             ('read_at_utc', (NOW+timedelta(seconds=1)).isoformat()),
                             ('read_at_utc', None), ('attestation', ''), ('attested_by', None)):
            r = receipt()
            r['dashboard'][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                check(r)

    def test_window_and_credit_month(self):
        for now in (datetime(2026, 12, 14, tzinfo=timezone.utc), datetime(2027, 2, 1, tzinfo=timezone.utc)):
            with self.assertRaisesRegex(ValueError, 'window'):
                h.check_window(now)
        with self.assertRaisesRegex(ValueError, 'last six hours'):
            h.check_window(datetime(2026, 12, 31, 18, 1, tzinfo=timezone.utc))
        h.check_window(datetime(2026, 12, 31, 17, 59, tzinfo=timezone.utc))
        r = receipt('dry-run')
        r['dashboard']['read_at_utc'] = '2026-12-31T20:00:00+00:00'
        with self.assertRaisesRegex(ValueError, 'credit month'):
            check(r, datetime(2027, 1, 1, 1, tzinfo=timezone.utc))

    def test_dry_run_binding(self):
        for change in ({'run_id': ''}, {'ended_at_utc': None}, {'ended_at_utc': NOW.isoformat()},
                       {'seconds_per_action_cell': float('nan')}):
            r = receipt()
            r['dry_run'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(r)
        for actual in (None, -1, float('inf'), 3.01):
            r = receipt()
            r['dashboard']['dry_run_actual_usd'] = actual
            with self.subTest(actual=actual), self.assertRaises(ValueError):
                check(r)

    def test_adapter_mismatch_refused(self):
        with self.assertRaises(ValueError):
            h.inventory(RAW+b' ', 'evaluation')
        with patch.object(h.Path, 'read_bytes', return_value=RAW), patch.object(h, 'validate'), \
             patch.object(h, 'weight_verification', return_value=None), \
             patch.object(h, 'verify_checkpoint', side_effect=ValueError('hash mismatch')):
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                h.execute(dict(mode='evaluation', approval_id='x', dollar_cap=6.0), COMMIT, 'test', Mock())


class LaunchTests(unittest.TestCase):
    def test_fake_modal_pins_resources(self):
        options = {}
        def decorate(**kwargs):
            options.update(kwargs)
            return lambda f: Mock(spawn=Mock(return_value=SimpleNamespace(object_id='fake-call')))
        modal, image = fake_modal(decorate)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {'modal': modal}):
            h.launch(receipt(), 'archive', Path(tmp)/'out', 'report')
        self.assertEqual((options['gpu'], options['retries'], options['max_containers'], options['single_use_containers']),
                         ('A100-80GB', 0, 1, True))
        self.assertEqual(options['timeout'], h.modal_l2.settings(6.0, 'l2')['timeout'])
        self.assertEqual(options['startup_timeout'], h.modal_l2.STARTUP_SECONDS)
        self.assertEqual(modal.Volume.from_name.return_value.read_only.call_count, 2)
        for pin in ('vllm==0.31.0', 'transformers==5.10.4', 'huggingface_hub==1.31.0', 'peft==0.21.2', 'accelerate==1.15.0'):
            self.assertIn(pin, image.pip_install.call_args.args)
        engine = receipt()['engine']
        self.assertEqual((engine['model'], engine['revision'], engine['dtype']),
                         ('google/gemma-4-31B-it', '842da3794eaa0b77d5f08bae87a17459d91ff475', 'bfloat16'))

    def test_worker_bootstrap_uses_no_repository_globals(self):
        captured = []
        modal, _ = fake_modal(lambda **kw: lambda worker: captured.append(worker) or Mock())
        with patch.dict(sys.modules, {'modal': modal}), patch.object(h, 'submit'):
            h.launch(receipt(), 'archive', 'out', 'report')
        worker, = captured
        self.assertFalse(worker.__code__.co_freevars)
        used = {i.argval for i in dis.get_instructions(worker) if i.opname == 'LOAD_GLOBAL'}
        self.assertLessEqual(used, set(vars(builtins)))
        self.assertIn(h.EVIDENCE, worker.__code__.co_consts)

    def run_worker(self, folder, r, bad_archive=False):
        """Run the real worker body with only its fixed file locations moved."""
        folder = Path(folder)
        archive = folder/'source.zip'
        with zipfile.ZipFile(archive, 'w'):
            pass
        r['archive_sha256'] = '0'*64 if bad_archive else hashlib.sha256(archive.read_bytes()).hexdigest()
        (folder/'training.json').write_bytes(RAW)
        moved = {'/opt/source.zip': str(archive), '/opt/repo': str(folder/'repo'), '/results': str(folder/'evidence')}
        def decorate(**kwargs):
            def wrap(func):
                code = func.__code__.replace(co_consts=tuple(
                    moved.get(c, c) if isinstance(c, str) else c for c in func.__code__.co_consts))
                return SimpleNamespace(spawn=FunctionType(code, func.__globals__, closure=func.__closure__))
            return wrap
        modal, _ = fake_modal(decorate)
        real_path = h.Path
        with patch.object(sys, 'path', list(sys.path)), patch.dict(sys.modules, {'modal': modal}), \
             patch.object(h, 'Path', side_effect=lambda p: folder/'training.json' if str(p) == '/opt/training-report.json' else real_path(p)), \
             patch.object(h, 'datetime', FrozenDateTime), \
             patch.object(h.uuid, 'uuid4', return_value=SimpleNamespace(hex='worker-test')), \
             patch.object(h, 'run_cells') as cells:
            with self.assertRaises(ValueError):
                h.launch(r, archive, folder/'out.json', folder/'training.json')
            cells.assert_not_called()
        name = 'archive-failure.json' if bad_archive else 'events.jsonl'
        return [json.loads(x) for x in (folder/'evidence/worker-test'/name).read_text(encoding='utf8').splitlines()]

    def test_worker_refusals_are_durable(self):
        with tempfile.TemporaryDirectory() as tmp:
            event, = self.run_worker(tmp, receipt(), bad_archive=True)
        self.assertEqual((event['event'], event['phase']), ('failure', 'archive'))
        r = receipt()
        r['approved_by'] = 'not owner'
        with tempfile.TemporaryDirectory() as tmp:
            events = self.run_worker(tmp, r)
        self.assertEqual([e['event'] for e in events], ['launch', 'failure'])

    def test_claim_is_once_only_even_after_spawn_failure(self):
        stored = {}
        def put(key, value, skip_if_exists):
            return stored.setdefault(key, value) is value
        app = SimpleNamespace(run=lambda **kw: nullcontext(), app_id='fake')
        worker = Mock()
        worker.spawn.side_effect = RuntimeError('lost client')
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                h.submit(app, worker, SimpleNamespace(put=put), receipt(), 'first', Path(tmp)/'1.json')
            with self.assertRaisesRegex(ValueError, 'already claimed'):
                h.submit(app, worker, SimpleNamespace(put=put), receipt(), 'second', Path(tmp)/'2.json')
        self.assertEqual(worker.spawn.call_count, 1)


class CliTests(unittest.TestCase):
    def run_cli(self, folder, *drop, ceiling='0', **failures):
        folder = Path(folder)
        (folder/'training.json').write_bytes(RAW)
        r = receipt('dry-run')
        (folder/'receipt.json').write_text(json.dumps(r))
        argv = ['launcher', '--mode', 'dry-run', '--training-report', str(folder/'training.json'),
                '--out-of-pocket-ceiling', ceiling, '--receipt', str(folder/'receipt.json'),
                '--approval-id', r['approval_id'], '--output', str(folder/'out.json'), '--confirm-owner-approval']
        argv = [a for a in argv if a not in drop]
        def archive(args, **kwargs):
            Path(args[args.index('-o')+1]).write_bytes(b'wrong archive')
        guards = {name: Mock(side_effect=failures.get(name)) for name in
                  ('check_local_assets', 'verify_execution_commit', 'launch_guard')}
        with patch.object(sys, 'argv', argv), patch.object(h, 'datetime', FrozenDateTime), \
             patch.object(h.subprocess, 'check_output', return_value=COMMIT), \
             patch.object(h.subprocess, 'run', side_effect=archive), patch.multiple(h, **guards), \
             patch.object(h, 'launch') as launch, patch('builtins.print'), patch('sys.stderr'):
            try:
                h.main()
            finally:
                launch.assert_not_called()

    def test_each_guard_refuses_before_launch(self):
        for name in ('check_local_assets', 'verify_execution_commit', 'launch_guard'):
            with tempfile.TemporaryDirectory() as tmp, self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                self.run_cli(tmp, **{name: ValueError(name)})
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, 'archive SHA'):
            self.run_cli(tmp)
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, 'ceiling mismatch'):
            self.run_cli(tmp, ceiling='5')
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SystemExit):
            self.run_cli(tmp, '--confirm-owner-approval')

    def test_local_case_bytes_and_hash(self):
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        h.check_local_assets(commit, 'evaluation')
        with patch.object(h.subprocess, 'check_output', return_value=b'CRLF mismatch'):
            with self.assertRaisesRegex(ValueError, 'LF checkout'):
                h.check_local_assets(commit, 'evaluation')


if __name__ == '__main__':
    unittest.main()
