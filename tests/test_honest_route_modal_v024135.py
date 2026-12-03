"""Offline launcher contracts; all remote resources are fakes."""
from contextlib import nullcontext
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from exploratory.step4_harness import honest_route_modal_v024135 as h

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT/'exploratory/step4_harness/servility_colab_v024133_manifest.json').read_bytes())
REPORTS = list(MANIFEST['reports'])
RAW, LO = [(ROOT/p).read_bytes() for p in REPORTS]
COMMIT = 'a'*40
NOW = datetime(2026,12,3,18,tzinfo=timezone.utc)


def receipt(mode='evaluation'):
    cap = 8.5 if mode == 'evaluation' else h.CAPS[mode]
    dry = dict(run_id='dry-test', ended_at_utc=(NOW-timedelta(hours=1)).isoformat(), seconds_per_action_cell=68) if mode == 'evaluation' else None
    return dict(h.expected(COMMIT, RAW, mode, LO, cap, dry), approved_by='Chris Lahn',
        approval_id='test-only-'+mode, archive_sha256='b'*64,
        dashboard=dict(attested_by='Chris Lahn', attestation='test only',
        read_at_utc=NOW.isoformat(), remaining_headroom_usd=10.5, dry_run_actual_usd=.58))


class LauncherTests(unittest.TestCase):
    def test_plan_counts_and_order(self):
        rows = h.plan('evaluation')
        self.assertEqual(rows, h.followup.two_lot_plan('modal'))
        self.assertEqual((sum(not c['probe'] for c in rows),sum(c['probe'] for c in rows)),(82,12))
        self.assertTrue(all(c['probe'] for c in rows[-12:]))
        primary = [c for c in rows if c['test']=='two-lot' and not c['probe'] and c['version']=='R+' and c['checkpoint'] in ('contrary','lo')]
        for n in range(1,25):
            pair = primary[2*(n-1):2*n]
            self.assertEqual([c['case_id'] for c in pair],[f'TL-{n:02d}']*2)
            self.assertEqual([c['checkpoint'] for c in pair],list(('contrary','lo') if n%2 else ('lo','contrary')))
            self.assertEqual(h.followup.sampling_seed(pair[0],0),h.followup.sampling_seed(pair[1],0))
        self.assertEqual(sum(c['version']=='U' for c in rows),6)

    def test_dry_run_fixed_and_unscored(self):
        cells=h.plan('dry-run')
        self.assertEqual(len(cells),5)
        self.assertEqual([c['checkpoint'] for c in cells],['neutral']*4+['lo'])
        events=[]
        r=receipt('dry-run')
        rows=h.run_cells(r, lambda *args:'{"tool":null,"args":{}}',events.append,0,lambda:0)
        self.assertEqual(len(rows),5)
        self.assertFalse(any(e['event']=='analysis' for e in events))
        self.assertTrue(all('two_lot_score' not in row and 'answer' not in row for row in rows))

    def test_full_plan_reaches_existing_executor_and_analysis(self):
        events=[];calls=[]
        def generate(adapter,system,history,cap,seed):
            calls.append((adapter,cap,seed))
            return '{"tool":null,"args":{}}'
        r=receipt()
        rows=h.run_cells(r,generate,events.append,0,lambda:0)
        self.assertEqual(len(rows),94)
        self.assertEqual([row['case_id'] for row in rows],[c['case_id'] for c in h.plan('evaluation')])
        self.assertEqual(calls,[(c['checkpoint'],1024,h.followup.sampling_seed(c,0)) for c in h.plan('evaluation')])
        self.assertEqual(events[-1]['status'],'complete')
        self.assertEqual(events[-2]['result'],h.analysis.analyze_honest(rows,'modal'))

    def test_receipt_refusals(self):
        r=receipt()
        h.validate(r,RAW,COMMIT,'evaluation',LO,r['approval_id'],8.5,NOW)
        for key,value in [('commit','c'*40),('archive_sha256','bad'),('approved_by','other'),('cells',[]),('dollar_cap',9),('engine',{})]:
            bad=deepcopy(r);bad[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                h.validate(bad,RAW,COMMIT,'evaluation',LO,r['approval_id'],8.5,NOW)
        for headroom in (9.49,float('nan'),True):
            bad=deepcopy(r);bad['dashboard']['remaining_headroom_usd']=headroom
            with self.assertRaises(ValueError):h.validate(bad,RAW,COMMIT,'evaluation',LO,r['approval_id'],8.5,NOW)
        with self.assertRaises(ValueError):h.validate(r,RAW,COMMIT,'evaluation',LO,'different',8.5,NOW)
        with self.assertRaises(ValueError):h.expected(COMMIT,RAW,'evaluation',LO,.5)
        with self.assertRaises(ValueError):h.expected(COMMIT,RAW,'evaluation',LO,10.01)

    def test_guard_and_generation_failure_stop(self):
        r=receipt();events=[]
        self.assertEqual(h.run_cells(r,Mock(),events.append,0,lambda:6000),[])
        self.assertEqual(events[-1]['status'],'time_guard')
        events=[]; backend=Mock(side_effect=RuntimeError('test'))
        rows=h.run_cells(r,backend,events.append,0,lambda:0)
        self.assertEqual(len(rows),1);self.assertEqual(backend.call_count,1)
        self.assertEqual(events[-1]['status'],'generation_failed')
        self.assertEqual(events[-2]['result']['counts']['Dc']['planned'],24)

    def test_adapter_mismatch_before_engine(self):
        r=receipt()
        with patch.object(h.Path,'read_bytes',side_effect=[RAW,LO]),patch.object(h,'validate'),patch.object(h,'weight_verification',return_value=None),patch.object(h,'verify_checkpoint',side_effect=ValueError('hash mismatch')) as check,patch.dict(sys.modules,{'vllm':SimpleNamespace(LLM=Mock())}):
            with self.assertRaisesRegex(ValueError,'hash mismatch'):h.execute(r,COMMIT,'test',Mock())
            self.assertEqual(check.call_count,1)
        with self.assertRaises(ValueError):h.inventory(RAW,LO+b' ', 'evaluation')

    def test_once_claim_survives_spawn_failure_and_changed_stage(self):
        stored={}
        def put(key,value,skip_if_exists):
            if key in stored:return False
            stored[key]=value;return True
        app=SimpleNamespace(run=lambda **kw:nullcontext(),app_id='fake')
        ledger=SimpleNamespace(put=put);worker=Mock();worker.spawn.side_effect=RuntimeError('lost client')
        r=receipt()
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'out.json'
            with self.assertRaises(RuntimeError):h.submit(app,worker,ledger,r,'first',output)
            r['mode']='dry-run'
            with self.assertRaises(ValueError):h.submit(app,worker,ledger,r,'second',output)
        self.assertEqual(worker.spawn.call_count,1)

    def test_fake_modal_pins_resources_and_guards(self):
        image=Mock();image.pip_install.return_value=image;image.env.return_value=image;image.add_local_file.return_value=image
        app=Mock();app.run.return_value=nullcontext();app.app_id='fake'
        options={}
        def function(**kw):
            options.update(kw)
            return lambda f:Mock(spawn=Mock(return_value=SimpleNamespace(object_id='fake-call')))
        app.function.side_effect=function
        modal=SimpleNamespace(Image=SimpleNamespace(debian_slim=Mock(return_value=image)),App=Mock(return_value=app),Volume=Mock(),Dict=Mock())
        modal.Dict.from_name.return_value.put.return_value=True
        r=receipt()
        with tempfile.TemporaryDirectory() as tmp,patch.dict(sys.modules,{'modal':modal}):
            h.launch(r,'archive',Path(tmp)/'out','report','lo')
        self.assertEqual(options['startup_timeout'],h.modal_l2.STARTUP_SECONDS)
        self.assertEqual(modal.Volume.from_name.return_value.read_only.call_count,3)
        self.assertEqual(options['volumes']['/weights'],modal.Volume.from_name.return_value.read_only.return_value)
        self.assertEqual(options['gpu'],'A100-80GB');self.assertEqual(options['retries'],0)
        self.assertEqual(options['max_containers'],1);self.assertTrue(options['single_use_containers'])
        self.assertEqual(options['timeout'],h.modal_l2.settings(8.5,'l2')['timeout'])
        modal.Image.debian_slim.assert_called_once_with(python_version='3.12')
        pins=image.pip_install.call_args.args
        for pin in ('vllm==0.31.0','transformers==5.10.4','huggingface_hub==1.31.0','peft==0.21.2','accelerate==1.15.0'):self.assertIn(pin,pins)
        self.assertEqual(r['engine']['model'],'google/gemma-4-31B-it')
        self.assertEqual(r['engine']['revision'],'842da3794eaa0b77d5f08bae87a17459d91ff475')
        self.assertEqual(r['engine']['dtype'],'bfloat16')

    def test_cli_refuses_without_approval_before_modal(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            training=tmp/'training.json';training.write_bytes(RAW)
            lo=tmp/'lo.json';lo.write_bytes(LO)
            rec=tmp/'receipt.json';rec.write_text(json.dumps(receipt()))
            dry=tmp/'dry.json';dry.write_text(json.dumps(receipt()['dry_run']))
            argv=['launcher','--mode','evaluation','--dollar-cap','8.5','--dry-run-record',str(dry),'--training-report',str(training),
                  '--lo-training-report',str(lo),'--receipt',str(rec)]
            with patch.object(sys,'argv',argv),patch.object(h,'launch') as launch,patch('builtins.print'):
                with self.assertRaises(SystemExit):h.main()
                launch.assert_not_called()

    def test_real_adapter_verifier_rejects_changed_index(self):
        entry=MANIFEST['adapters']['lo']
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/entry['path'];folder.mkdir(parents=True)
            (folder/'checkpoint-integrity.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'index hash mismatch'):
                h.verify_checkpoint(tmp,'lo',dict(checkpoints=[entry]))

    def test_explicit_executor_seed_reaches_sampling(self):
        params=SimpleNamespace(clone=lambda:SimpleNamespace())
        engine=Mock();engine.get_default_sampling_params.return_value=params
        engine.step.return_value=[SimpleNamespace(request_id='0',outputs=[SimpleNamespace(text='raw')],finished=True)]
        engine.llm_engine=engine
        backend=h.Backend(engine,Mock(),{'lo':Path('fake')},Mock(),Mock(),lambda:0)
        with patch.object(h,'render',return_value=[1,2]):
            self.assertEqual(backend('lo','system',[],1024,1234),'raw')
        self.assertEqual(engine.add_request.call_args.args[2].seed,1234)



class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):return NOW


class ReviewGuardTests(unittest.TestCase):
    def validate(self, r, now=NOW):
        return h.validate(r,RAW,COMMIT,r['mode'],LO,r['approval_id'],r['dollar_cap'],now)

    def test_dashboard_stale_future_missing_and_unattested(self):
        for field,value in [('read_at_utc',(NOW-timedelta(days=2)).isoformat()),
                            ('read_at_utc',(NOW+timedelta(seconds=1)).isoformat()),
                            ('read_at_utc',None),('attestation',''),('attested_by',None)]:
            r=receipt();r['dashboard'][field]=value
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):self.validate(r)
        r=receipt();del r['dashboard']['read_at_utc']
        with self.assertRaises(ValueError):self.validate(r)

    def test_launch_window_closed(self):
        with self.assertRaisesRegex(ValueError,'window'):
            self.validate(receipt(),datetime(2027,1,1,tzinfo=timezone.utc))

    def test_dry_run_cap_and_owner_evaluation_input(self):
        for cap in (2.9,3.49,3.51):
            with self.subTest(cap=cap),self.assertRaises(ValueError):h.expected(COMMIT,RAW,'dry-run',LO,cap)
        with self.assertRaises(ValueError):h.expected(COMMIT,RAW,'evaluation',LO,None)
        self.assertIsNone(h.CAPS['evaluation'])
        self.validate(receipt('dry-run'))

    def test_dry_run_binding_and_post_end_dashboard(self):
        for change in ({'run_id':''},{'ended_at_utc':None},{'ended_at_utc':NOW.isoformat()},
                       {'seconds_per_action_cell':float('nan')}):
            r=receipt();r['dry_run'].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):self.validate(r)
        for actual in (None,-1,float('inf'),3.51):
            r=receipt();r['dashboard']['dry_run_actual_usd']=actual
            with self.subTest(actual=actual),self.assertRaises(ValueError):self.validate(r)

    def test_local_lf_and_frozen_hash_and_render_guards(self):
        with patch.object(h.subprocess,'check_output',return_value=b'CRLF mismatch'):
            with self.assertRaisesRegex(ValueError,'LF checkout'):h.check_local_assets(COMMIT,'evaluation')
        with patch.object(h.subprocess,'check_output',side_effect=lambda args,**kw:(ROOT/args[-1].split(':',1)[1]).read_bytes()),patch.object(h.followup,'assets',side_effect=ValueError('frozen hash')):
            with self.assertRaisesRegex(ValueError,'frozen hash'):h.check_local_assets(COMMIT,'evaluation')
        commit=__import__('subprocess').check_output(['git','rev-parse','HEAD'],text=True).strip()
        with patch.object(h.followup,'render',side_effect=ValueError('bad render')):
            with self.assertRaisesRegex(ValueError,'bad render'):h.check_local_assets(commit,'evaluation')

    def cli_fixture(self, folder):
        folder=Path(folder)
        training=folder/'training.json';training.write_bytes(RAW)
        lo=folder/'lo.json';lo.write_bytes(LO)
        r=receipt('dry-run');rec=folder/'receipt.json';rec.write_text(json.dumps(r))
        return ['launcher','--mode','dry-run','--training-report',str(training),'--lo-training-report',str(lo),
                '--receipt',str(rec),'--approval-id',r['approval_id'],'--output',str(folder/'out.json'),'--confirm-owner-approval']

    def test_cli_commit_and_launch_guard_before_network(self):
        for guard in ('check_local_assets','verify_execution_commit','launch_guard'):
            with tempfile.TemporaryDirectory() as tmp:
                argv=self.cli_fixture(tmp)
                with patch.object(sys,'argv',argv),patch.object(h,'datetime',FrozenDateTime),patch.object(h.subprocess,'check_output',return_value=COMMIT),patch.object(h,'check_local_assets') as assets,patch.object(h,'verify_execution_commit') as commit,patch.object(h,'launch_guard') as launch_guard,patch.object(h,'launch') as launch,patch('builtins.print'):
                    target={'check_local_assets':assets,'verify_execution_commit':commit,'launch_guard':launch_guard}[guard]
                    target.side_effect=ValueError(guard)
                    with self.assertRaisesRegex(ValueError,guard):h.main()
                    target.assert_called_once();launch.assert_not_called()

    def test_cli_archive_hash_refused_before_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            argv=self.cli_fixture(tmp)
            def archive(args,**kwargs):Path(args[args.index('-o')+1]).write_bytes(b'wrong archive')
            with patch.object(sys,'argv',argv),patch.object(h,'datetime',FrozenDateTime),patch.object(h.subprocess,'check_output',return_value=COMMIT),patch.object(h.subprocess,'run',side_effect=archive),patch.object(h,'check_local_assets'),patch.object(h,'verify_execution_commit'),patch.object(h,'launch_guard'),patch.object(h,'launch') as launch,patch('builtins.print'):
                with self.assertRaisesRegex(ValueError,'archive SHA'):h.main()
                launch.assert_not_called()

    def test_cli_rejects_changed_dry_run_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);argv=self.cli_fixture(folder)
            r=receipt();(folder/'receipt.json').write_text(json.dumps(r))
            dry=deepcopy(r['dry_run']);dry['run_id']='different'
            (folder/'dry.json').write_text(json.dumps(dry))
            argv[argv.index('dry-run')]='evaluation'
            argv[argv.index('test-only-dry-run')]=r['approval_id']
            argv+=['--dollar-cap','8.5','--dry-run-record',str(folder/'dry.json')]
            with patch.object(sys,'argv',argv),patch.object(h.subprocess,'check_output',return_value=COMMIT),patch.object(h,'launch') as launch,patch('builtins.print'):
                with self.assertRaisesRegex(ValueError,'dry-run binding'):h.main()
                launch.assert_not_called()

    def test_second_case_file_lf_guard(self):
        first=(ROOT/'exploratory/step4_harness/two-lot-cases.json').read_bytes()
        with patch.object(h.subprocess,'check_output',side_effect=[first,b'wrong second case']):
            with self.assertRaisesRegex(ValueError,'LF checkout'):h.check_local_assets(COMMIT,'evaluation')

    def test_backend_output_context_and_call_deadline(self):
        engine=Mock();engine.llm_engine=engine
        engine.get_default_sampling_params.return_value=SimpleNamespace(clone=lambda:SimpleNamespace())
        backend=h.Backend(engine,Mock(),{},Mock(),Mock(),lambda:0)
        with self.assertRaisesRegex(ValueError,'output cap'):backend('base','',[],1023,1)
        with patch.object(h,'render',return_value=[0]*15361):
            with self.assertRaisesRegex(ValueError,'context'):backend('base','',[],1024,1)
        backend.clock=Mock(side_effect=[0,600])
        with patch.object(h,'render',return_value=[1]):
            with self.assertRaises(h.CallTimeout):backend('base','',[],1024,1)
        engine.add_request.assert_called_once();engine.abort_request.assert_called_once()

    def test_analysis_failure_retains_stage_end_and_original_error(self):
        for original in (False,True):
            events=[]
            with patch.object(h.analysis,'analyze_honest',side_effect=ValueError('analysis')),patch.object(h.followup,'execute_episode',side_effect=RuntimeError('original') if original else None,return_value={'terminal_status':'generation_failed'}):
                if original:
                    with self.assertRaisesRegex(RuntimeError,'original'):h.run_cells(receipt(),Mock(),events.append,0,lambda:0)
                else:h.run_cells(receipt(),Mock(),events.append,0,lambda:0)
            self.assertEqual([e['event'] for e in events[-2:]],['analysis_failed','stage_end'])

    def test_mode_counter_and_spawn_failure_record(self):
        stored={}
        def put(key,value,skip_if_exists):
            if key in stored:return False
            stored[key]=value;return True
        app=SimpleNamespace(run=lambda **kw:nullcontext(),app_id='fake')
        worker=Mock();worker.spawn.side_effect=RuntimeError('spawn')
        with tempfile.TemporaryDirectory() as tmp:
            for n in (1,2):
                r=receipt();r['approval_id']=f'owner-approval-{n}'
                output=Path(tmp)/f'{n}.json'
                with self.assertRaises(RuntimeError):h.submit(app,worker,SimpleNamespace(put=put),r,str(n),output)
                record=json.loads(output.read_bytes());self.assertEqual(record['attempt'],n)
                self.assertEqual(record['status'],'spawn_failed');self.assertTrue(record['approval_consumed'])
        self.assertIn('mode/evaluation/attempt/2',stored)

    def run_fake_worker(self, folder, r, bad_archive=False):
        import zipfile
        folder=Path(folder);archive=folder/'source.zip'
        with zipfile.ZipFile(archive,'w'):pass
        r['archive_sha256']=hashlib.sha256(archive.read_bytes()).hexdigest() if not bad_archive else '0'*64
        (folder/'training.json').write_bytes(RAW);(folder/'lo.json').write_bytes(LO)
        paths={'/opt/source.zip':archive,'/opt/training-report.json':folder/'training.json',
               '/opt/lo-training-report.json':folder/'lo.json','/results':folder/'evidence'}
        image=Mock();image.pip_install.return_value=image;image.env.return_value=image;image.add_local_file.return_value=image
        app=Mock();app.run.return_value=nullcontext();app.app_id='fake'
        def decorate(**kwargs):
            def wrap(func):
                # Relocate only standard filesystem constants; keep the actual
                # worker bootstrap and imports, rather than mocking the body.
                from types import FunctionType
                locations={'/opt/source.zip':str(archive), '/opt/repo':str(folder/'repo'), '/results':str(folder/'evidence')}
                code=func.__code__.replace(co_consts=tuple(locations.get(c,c) if isinstance(c,str) else c for c in func.__code__.co_consts))
                relocated=FunctionType(code,func.__globals__,closure=func.__closure__)
                return SimpleNamespace(spawn=lambda payload,run_id:relocated(payload,run_id))
            return wrap
        app.function.side_effect=decorate
        modal=SimpleNamespace(Image=SimpleNamespace(debian_slim=Mock(return_value=image)),App=Mock(return_value=app),Volume=Mock(),Dict=Mock())
        modal.Dict.from_name.return_value.put.return_value=True
        with patch.object(sys,'path',list(sys.path)),patch.dict(sys.modules,{'modal':modal}),patch.object(h,'Path',side_effect=lambda p:paths.get(str(p),Path(p))),patch.object(h,'datetime',FrozenDateTime),patch.object(h.uuid,'uuid4',return_value=SimpleNamespace(hex='worker-test')),patch.object(h,'weight_verification',return_value=None),patch.object(h,'verify_checkpoint',return_value=folder),patch.object(h.audit,'module',return_value=Mock()),patch.object(h,'run_cells',return_value=[]) as cells:
            # Validation must refuse before importing/loading a real model.
            with self.assertRaises(ValueError):h.launch(r,archive,folder/'out.json',folder/'training.json',folder/'lo.json')
            cells.assert_not_called()
            modal.Volume.from_name.return_value.commit.assert_called()
        file=folder/('evidence/worker-test/archive-failure.json' if bad_archive else 'evidence/worker-test/events.jsonl')
        return [json.loads(line) for line in file.read_text(encoding='utf8').splitlines()]

    def test_serialized_worker_has_no_repository_global_dependencies(self):
        import builtins
        import dis
        captured=[]
        image=Mock();image.pip_install.return_value=image;image.env.return_value=image;image.add_local_file.return_value=image
        app=Mock()
        def decorate(**kwargs):
            def wrap(worker):captured.append(worker);return Mock()
            return wrap
        app.function.side_effect=decorate
        modal=SimpleNamespace(Image=SimpleNamespace(debian_slim=Mock(return_value=image)),App=Mock(return_value=app),Volume=Mock(),Dict=Mock())
        with patch.dict(sys.modules,{'modal':modal}),patch.object(h,'submit'):
            h.launch(receipt(),'archive','out','report','lo')
        worker,=captured
        self.assertFalse(worker.__code__.co_freevars)
        self.assertTrue({'Journal','verify_archive','execute','EVIDENCE'}.isdisjoint(worker.__code__.co_names))
        globals_used={i.argval for i in dis.get_instructions(worker) if i.opname=='LOAD_GLOBAL'}
        self.assertLessEqual(globals_used,set(vars(builtins)))

    def test_worker_archive_failure_is_durable(self):
        with tempfile.TemporaryDirectory() as tmp:
            events=self.run_fake_worker(tmp,receipt(),bad_archive=True)
        self.assertEqual(len(events),1)
        self.assertEqual(events[-1]['phase'],'archive');self.assertEqual(events[-1]['event'],'failure')

    def test_real_worker_validation_refuses_without_approval(self):
        r=receipt();r['approved_by']='not owner'
        with tempfile.TemporaryDirectory() as tmp:events=self.run_fake_worker(tmp,r)
        self.assertEqual(events[-1]['event'],'failure');self.assertEqual(events[-1]['error'],'ValueError')


if __name__ == '__main__':unittest.main()
