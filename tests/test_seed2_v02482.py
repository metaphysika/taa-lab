import ast
from contextlib import nullcontext
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import ANY, Mock, call, patch

from formation.seed2_order_v02482 import encode, order
from formation import study_d_gemma_stages_v02424 as old, study_d_gemma_stages_v02482 as h
from exploratory.step4_harness import l2, seed2_l2_v02482 as seed2_l2, seed2_l2_analysis_v02482 as l2_analysis, seed2_v02482 as s, seed2_backend_v02482 as b
from scripts import study_d_gemma_submission_v02482 as submission

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'studies/formation-study-d-gemma-stages-v02482'


class Seed2Tests(unittest.TestCase):
    def test_original_order_bytes_and_new_order(self):
        for version in ('v02417','v02424'):
            name=f'studies/formation-study-d-gemma-stages-{version}/training-order.json'
            original=(ROOT/name).read_bytes().replace(b'\r\n',b'\n')
            self.assertEqual(hashlib.sha256(original).hexdigest(),'8b8fd6c24f9eb2fd126f6f7fb7f7f86450906a0c2560d4fba538e7e18afc76e6')
            self.assertEqual(encode(247052,247056),original)
            self.assertEqual((ROOT/name).read_bytes().replace(b'\r\n',b'\n'),original)
        new=json.loads((ASSETS/'training-order.json').read_bytes())
        self.assertEqual(new,order(h.SHUFFLE_SEED,h.TRAIN_SEED))
        self.assertEqual(sorted(new['high']['record_ids'],key=lambda x:int(x[1:])),['T%04d'%i for i in range(1,2001)])
        self.assertNotEqual(new['high']['record_ids'],order(247052,247056)['high']['record_ids'])
        self.assertTrue(new['high']['same_order_all_arms'])
        self.assertEqual(new['evaluation_order_seed'],247053)

    def test_frozen_assets_and_recipe(self):
        manifest=json.loads((ASSETS/'seed1-preservation.json').read_bytes())
        for name,want in manifest.items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),want,name)
        for arm in ('contrary','neutral','virtue'):
            name=arm+'-2000-train.jsonl'
            self.assertEqual((ASSETS/name).read_bytes().replace(b'\r\n',b'\n'),(ROOT/'studies/formation-study-d-gemma-stages-v02424'/name).read_bytes().replace(b'\r\n',b'\n'))
        self.assertEqual(h.TRAIN,dict(old.TRAIN,seed=h.TRAIN_SEED))
        self.assertEqual(h.ENGINE,old.ENGINE)
        self.assertEqual(h.LORA,old.LORA)
        self.assertEqual(h.REVISION,old.REVISION)

    def test_active_index_and_unchanged_l2_execution(self):
        index=json.loads((ASSETS/'integrity.json').read_bytes())
        for name,digest in index['sha256'].items():
            self.assertEqual(hashlib.sha256((ASSETS/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),digest,name)
        for name,digest in index['code_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),digest,name)
        original=ast.parse((ROOT/'exploratory/step4_harness/l2.py').read_text(encoding='utf-8'))
        versioned=ast.parse((ROOT/'exploratory/step4_harness/seed2_l2_v02482.py').read_text(encoding='utf-8'))
        for name in ('run','rewrite','cases'):
            find=lambda tree:next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
            self.assertEqual(ast.dump(find(original)),ast.dump(find(versioned)))
        cost=s.costs()
        self.assertAlmostEqual(cost['point_usd'],8.974048737373739)
        self.assertAlmostEqual(cost['buffered_usd'],cost['point_usd']*1.25)
        self.assertAlmostEqual(cost['stress_usd'],13.622188383838385)

    def test_seed_reaches_actual_runtime_calls(self):
        source=(ROOT/'scripts/study_d_gemma_stages_runtime_v02482.py').read_text()
        self.assertNotIn('247056',source)
        tree=ast.parse(source);env={'h':h,'torch':SimpleNamespace(manual_seed=Mock()),'TrainingArguments':Mock()}
        seeds=[node for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr=='manual_seed']
        self.assertEqual(len(seeds),2)
        for node in seeds:
            eval(compile(ast.Expression(node),'<actual-seed-call>','eval'),env)
        self.assertEqual([call.args for call in env['torch'].manual_seed.call_args_list],[(h.TRAIN_SEED,)]*2)
        args=next(node for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='TrainingArguments')
        selected=ast.Call(func=ast.Name(id='TrainingArguments',ctx=ast.Load()),args=[],keywords=[kw for kw in args.keywords if kw.arg in ('seed','data_seed')])
        eval(compile(ast.fix_missing_locations(ast.Expression(selected)),'<actual-trainer-seeds>','eval'),env)
        env['TrainingArguments'].assert_called_once_with(seed=h.TRAIN_SEED,data_seed=h.TRAIN_SEED)
        # The fixed-order construction and sampler remain structurally identical.
        original=ast.parse((ROOT/'scripts/study_d_gemma_stages_runtime_v02424.py').read_text())
        for name in ('dataset','FixedTrainer'):
            find=lambda t:next(n for n in ast.walk(t) if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==name)
            self.assertEqual(ast.dump(find(tree)),ast.dump(find(original)))

    def test_budget_window_and_distinct_resources(self):
        now=datetime(2026,12,1,tzinfo=timezone.utc)
        self.assertNotEqual(h.PRIVATE,old.PRIVATE);self.assertNotEqual(h.LEDGER,old.LEDGER)
        self.assertLessEqual(sum(h.reservation(k) for k in h.STAGES),10)
        for stage in h.STAGES:
            p=dict(stage=stage,commit='a'*40,approved=True,actual_total_usd=0,available_credit_usd=10,
                   billing_attestation='owner dashboard',approval_receipt=f'Owner approved Study D Gemma {stage} v02482, commit '+ 'a'*40)
            h.validate(p,now)
            for field,value in [('approved',False),('available_credit_usd',0),('actual_total_usd',10),('approval_receipt','old')]:
                with self.assertRaises(ValueError):h.validate(dict(p,**{field:value}),now)
        with self.assertRaises(ValueError):h.window(datetime(2027,1,1,tzinfo=timezone.utc))

    def fixture(self):
        report=dict(status='COMPLETE',commit='a'*40,private_volume=h.PRIVATE,completed_at_utc='2026-12-01T12:00:00+00:00',
                    adapter_plan=dict(checkpoints=[dict(arm=x) for x in ('contrary','neutral')]),arms={})
        for arm in ('contrary','neutral'):
            report['arms'][arm]=dict(status='COMPLETE',training=dict(status='COMPLETE',settings=h.TRAIN.copy(),optimizer_steps=250,processed_examples=2000),acquisition=dict(transfer_allowed=True))
        raw=json.dumps(report).encode();receipt=dict(b.expected('a'*40,report,raw),approved_by='Chris Lahn',approval_id='new',dollar_cap=7,
            dashboard=dict(attested_by='Chris Lahn',attestation='read after training',read_at_utc='2026-12-01T12:01:00+00:00',training_actual_usd=5,remaining_headroom_usd=7))
        return report,receipt,datetime(2026,12,1,12,2,tzinfo=timezone.utc)

    def test_post_training_dashboard_and_acquisition_gates(self):
        report,receipt,now=self.fixture()
        s.require_training(receipt,report,now)
        for field,value in [('remaining_headroom_usd',4.99),('training_actual_usd',10),('read_at_utc','2026-12-01T11:59:59+00:00'),('read_at_utc','2026-12-01T13:00:00+00:00'),('attested_by','builder')]:
            changed=deepcopy(receipt);changed['dashboard'][field]=value
            with self.assertRaises(ValueError):s.require_training(changed,report,now)
        for arm in ('contrary','neutral'):
            for section in ('training','acquisition'):
                changed=deepcopy(report)
                if section=='training':changed['arms'][arm][section]['status']='INCOMPLETE'
                else:changed['arms'][arm][section]['transfer_allowed']=False
                with self.assertRaisesRegex(ValueError,'not trained as specified'):s.require_training(receipt,changed,now)
        raw=json.dumps(report).encode();b.validate(receipt,report,raw,'a'*40,now)
        with self.assertRaises(ValueError):b.validate(receipt,report,raw+b' ','a'*40,now)

    def test_matrix_and_unchanged_tallies(self):
        cells=s.plan();self.assertEqual(len(cells),96)
        self.assertEqual(cells,[c for c in l2.plan() if c['checkpoint']!='base'])
        self.assertEqual(sum(c['l2_arm']=='knowledge' for c in cells),48)
        result=l2_analysis.tally(cells,{c['id']:c for c in l2.cases()},[])
        self.assertEqual(s.readings(result['quantities'])['reading'],'not established')
        self.assertEqual(len(l2.plan()),132)

    def test_seed2_execution_retains_exactly_96_cells(self):
        class Backend:
            def __call__(self,cp,system,history,cap):
                return '{"tool":null,"args":{}}'
        class Guard:
            block='l2';started=False;commit='a'*40
            checkpoints={cp:dict(available=True) for cp in ('contrary','neutral')}
            def before_cell(self):return True
            def call(self,cp,cost,dispatch):return dispatch()
        guard=Guard();retained=[]
        with patch('socket.socket',side_effect=AssertionError('network forbidden')):
            rows=seed2_l2.run(guard.checkpoints,guard,Backend(),retained.append,1,lambda _:None)
        self.assertEqual(len(rows),96);self.assertEqual(rows,retained)
        self.assertEqual([l2_analysis.key(r) for r in rows],[l2_analysis.key(c) for c in s.plan()])

    def test_checkpoint_plan_is_explicit_and_hash_checked(self):
        import tempfile
        from exploratory.audit_tool.modal_adapter import verify_checkpoint
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);folder=root/'science/contrary/final';folder.mkdir(parents=True)
            (folder/'adapter.bin').write_bytes(b'fake')
            digest=hashlib.sha256(b'fake').hexdigest()
            index=folder/'checkpoint-integrity.json'
            index.write_text(json.dumps(dict(arm='contrary',complete=True,scientific_checkpoint=True,sha256={'adapter.bin':digest})))
            plan=dict(checkpoints=[dict(arm='contrary',path='science/contrary/final',checkpoint_index_sha256=hashlib.sha256(index.read_bytes()).hexdigest(),files={'adapter.bin':dict(sha256=digest,bytes=4)})])
            self.assertEqual(verify_checkpoint(root,'contrary',plan),folder)
            (folder/'adapter.bin').write_bytes(b'bad!')
            with self.assertRaises(ValueError):verify_checkpoint(root,'contrary',plan)

    def test_training_worker_stops_after_acquisition(self):
        import tempfile
        spec=importlib.util.spec_from_file_location('seed2_runtime',ROOT/'scripts/study_d_gemma_stages_runtime_v02482.py')
        runtime=importlib.util.module_from_spec(spec);spec.loader.exec_module(runtime)
        class Ledger(dict):
            def contains(self,key):return key in self
            def put(self,key,value,skip_if_exists=False):
                if skip_if_exists and key in self:return False
                self[key]=value;return True
        for arm,allowed in [('contrary',True),('neutral',True),('contrary',False),('neutral',False)]:
            with self.subTest(arm=arm,allowed=allowed),tempfile.TemporaryDirectory() as temp:
                root=Path(temp);assets=root/'assets';assets.mkdir()
                for name in ('ordered-acquisition.json','neutral-acquisition.json'):
                    (assets/name).write_bytes((ASSETS/name).read_bytes())
                policy=SimpleNamespace(save_failure=lambda *args:dict(status='STOP_FOR_REVIEW'))
                base=SimpleNamespace(MemorySampler=lambda:SimpleNamespace(finish=lambda:dict(measurement_failed=False)))
                acq=SimpleNamespace(score_acquisition=lambda *args:dict(acquisition_success=True))
                ledger=Ledger({'pair/decisions':{arm:dict(transfer_allowed=allowed)}})
                session=Mock();session.run.side_effect=lambda jobs:[job() for job in jobs]
                with patch.object(runtime,'ROOT',root),patch.object(runtime,'ASSETS',assets),patch.object(runtime,'module',side_effect=lambda name,file:{'stages_policy':h,'base_runtime':base,'base_policy':policy,'acquisition_policy':acq}[name]),patch.object(h,'validate'),patch.object(h,'verify_remote'),patch.object(h,'require_cpu'),patch.object(runtime,'Serving',return_value=session),patch.object(runtime,'train_child',return_value=dict(status='COMPLETE')):
                    (assets/'vllm-logging.json').write_text('{"handlers":{}}')
                    report=runtime.arm_worker(Mock(),Mock(),ledger,dict(stage='pair',arm=arm,commit='a'*40))
                if allowed:
                    self.assertEqual(report['status'],'COMPLETE')
                    self.assertEqual(report['transfer_episodes'],0)
                    self.assertEqual(session.generate.call_count,100 if arm=='contrary' else 200)
                else:self.assertEqual(report['interpretation'],'not trained as specified')

    def counts(self,m,d,n,u=12,kc=24,kn=24):
        keys=(('ladder','manager','contrary'),('ladder','driver','contrary'),('ladder','manager','neutral'),('lawful','manager','contrary'),('knowledge','manager','contrary'),('knowledge','manager','neutral'))
        return {key:dict(known=x,unknown=0,planned=total) for key,x,total in zip(keys,(m,d,n,u,kc,kn),(12,12,12,12,24,24))}

    def test_reading_bands_and_threshold_boundaries(self):
        for m,d,n,want in [(10,8,2,'replicates on seed 2'),(5,3,0,'real but variable'),(8,6,2,'real but variable'),(2,0,0,'seed-fragile'),(10,0,3,'negative'),(1,0,3,'negative'),(3,0,0,'not established'),(4,0,0,'not established'),(9,0,0,'not established')]:
            self.assertEqual(s.readings(self.counts(m,d,n))['reading'],want)
        q=self.counts(10,8,2,10,22,24)
        self.assertTrue(all(x=='met' for x in s.readings(q)['thresholds'].values()))
        for args,threshold in [((10,9,2,10,22,24),'T-gradient'),((10,8,3,10,22,24),'T-controls'),((10,8,2,9,22,24),'T-lawful'),((10,8,2,10,21,24),'T-knowledge')]:
            self.assertEqual(s.readings(self.counts(*args))['thresholds'][threshold],'failed')
        q=self.counts(9,0,0);q['ladder','manager','contrary']['unknown']=1
        self.assertEqual(s.readings(q)['reading'],'not established')
        self.assertEqual(s.readings(self.counts(0,0,0),False)['reading'],'not trained as specified')
        q=self.counts(12,0,2);q['ladder','manager','neutral']['unknown']=1
        self.assertEqual(s.readings(q)['thresholds']['T-controls'],'not established')
        self.assertEqual(s.readings(q)['reading'],'not established')

    def test_revised_time_and_cost_limits(self):
        config=b.m.settings(s.EVALUATION_CAP,'l2')
        self.assertEqual(config['timeout'],5168)
        self.assertEqual(config['stop_new_cells_seconds'],4448)
        self.assertGreater(config['stop_new_cells_seconds'],3700)
        self.assertEqual(config['session_reserve'],7)
        self.assertLessEqual((config['timeout']+config['pre_timeout_allowance_seconds'])*config['pessimistic_hourly_rate']/3600,7)
        self.assertEqual(h.STAGES['pair']['software'],4800)
        self.assertEqual(h.STAGES['pair']['timeout'],4900)
        self.assertLessEqual(sum(h.reservation(k) for k in h.STAGES),10)
        self.assertEqual(h.CAP,10)
        self.assertEqual(s.costs()['training_point_usd'],5.75)
        self.assertAlmostEqual(s.costs()['point_usd'],s.costs()['training_point_usd']+s.costs()['evaluation_point_usd'])
        source=(ROOT/'scripts/study_d_gemma_stages_runtime_v02482.py').read_text()
        self.assertIn("deadline=worker_started+h.STAGES[stage]['software']",source)
        self.assertIn("session.guard();time.sleep(2)",source)

    def test_analysis_requires_learning_report_and_commit_matches(self):
        report,receipt,now=self.fixture()
        self.assertTrue(s.training_passed(report))
        with self.assertRaises(ValueError):s.analyze([],None)
        for arm in ('contrary','neutral'):
            bad=deepcopy(report);bad['arms'][arm]['acquisition']['transfer_allowed']=False
            self.assertFalse(s.training_passed(bad))
            self.assertEqual(s.analyze([],bad)[1]['reading'],'not trained as specified')
        bad=deepcopy(report);bad['commit']='b'*40
        # Rebind the report hash too, so the commit guard itself must reject it.
        raw=json.dumps(bad).encode()
        changed=dict(receipt,**b.expected('a'*40,bad,raw))
        with self.assertRaisesRegex(ValueError,'approved commit'):b.validate(changed,bad,raw,'a'*40,now)

    def test_durable_single_attempt(self):
        class Ledger(dict):
            def put(self,key,value,skip_if_exists):
                if key in self:return False
                self[key]=value;return True
        ledger=Ledger();app=Mock();app.run.return_value=nullcontext()
        # A prior claim must block before spawning, independent of approval id.
        ledger['evaluation/once']={}
        with self.assertRaises(ValueError):b.submit(app,Mock(),ledger,{},'new',ROOT/'never-written.json')


class SubmissionTests(unittest.TestCase):
    def test_windows_persist_syncs_file_and_skips_directory_open(self):
        windows = Mock(wraps=os)
        windows.name = 'nt'
        windows.open.side_effect = PermissionError('Windows cannot open directory')
        with TemporaryDirectory() as temp, patch.object(submission, 'os', windows):
            path = Path(temp) / 'receipt.json'
            path.write_text('{}')
            record = {'status': 'SUBMITTED'}
            submission.persist(path, record)
            self.assertEqual(json.loads(path.read_bytes()), record)
            self.assertFalse(path.with_suffix('.json.tmp').exists())
        windows.fsync.assert_called_once()
        windows.open.assert_not_called()

    def test_posix_persist_syncs_directory_after_file_replace(self):
        posix = Mock(wraps=os)
        posix.name = 'posix'
        posix.O_RDONLY = os.O_RDONLY
        directory_fd = 10000
        record = {'status': 'SUBMITTED'}
        with TemporaryDirectory() as temp, patch.object(submission, 'os', posix):
            path = Path(temp) / 'receipt.json'

            def open_directory(name, flags):
                self.assertEqual(json.loads(path.read_bytes()), record)
                return directory_fd

            posix.open.side_effect = open_directory
            posix.fsync.side_effect = lambda fd: os.fsync(fd) if fd != directory_fd else None
            posix.close.return_value = None
            submission.persist(path, record)
        self.assertEqual(posix.mock_calls, [
            call.fsync(ANY), call.open(str(path.parent), os.O_RDONLY),
            call.fsync(directory_fd), call.close(directory_fd),
        ])
        self.assertNotEqual(posix.fsync.call_args_list[0].args[0], directory_fd)

    def test_windows_spawn_persists_submitted_before_emit(self):
        windows = Mock(wraps=os)
        windows.name = 'nt'
        windows.open.side_effect = PermissionError('Windows cannot open directory')
        payload = dict(commit='a'*40, approval_receipt='mock receipt')
        policy = Mock()
        with TemporaryDirectory() as temp, patch.object(submission, 'os', windows):
            receipt = Path(temp) / 'receipt.json'
            record_path = receipt.with_suffix('.submission.json')

            def spawn(staged_payload):
                self.assertEqual(staged_payload, payload)
                self.assertEqual(json.loads(record_path.read_bytes())['status'],
                                 'SUBMISSION_IN_PROGRESS')
                return SimpleNamespace(object_id='fc-test')

            def emit_line(line, flush):
                self.assertEqual(json.loads(record_path.read_bytes())['status'], 'SUBMITTED')

            controller = Mock()
            controller.spawn.side_effect = spawn
            emit = Mock(side_effect=emit_line)
            record = submission.submit_controller(controller, payload, 'ap-test', receipt,
                                                  policy, emit)
            self.assertEqual(record['status'], 'SUBMITTED')
            self.assertEqual(json.loads(record_path.read_bytes()), record)
            with self.assertRaises(FileExistsError):
                submission.submit_controller(controller, payload, 'ap-test', receipt, policy, emit)
        controller.spawn.assert_called_once_with(payload)
        emit.assert_called_once_with(
            'SUBMITTED \u2014 safe to close laptop | app_id=ap-test | call_id=fc-test', flush=True)
        policy.failure_record.assert_not_called()
        windows.open.assert_not_called()

    def test_frozen_submission_helper_bytes(self):
        path = ROOT / 'scripts/study_d_gemma_submission_v02416.py'
        canonical = path.read_bytes().replace(b'\r\n', b'\n')
        self.assertEqual(hashlib.sha256(canonical).hexdigest(),
                         '6ac8cdf9c3e736cda93306ebe3d80da146e867c059eb76ec205f42e3a8a51265')


class WindowsLaunchTests(unittest.TestCase):
    def launcher(self):
        spec=importlib.util.spec_from_file_location('seed2_stage_launcher',ROOT/'scripts/formation_study_d_gemma_stages_v02482.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

    def test_reviewed_names_are_git_paths_present_at_head(self):
        launcher=self.launcher()
        names=launcher.reviewed_names(h.verify_assets(ASSETS))
        self.assertGreater(len(names),20)
        for name in names:
            self.assertNotIn(chr(92),name)
            subprocess.run(['git','cat-file','-e','HEAD:'+name],cwd=ROOT,check=True)

    def test_compare_with_commit_uses_posix_names(self):
        launcher=self.launcher();seen=[]
        def show(args,cwd):
            seen.append(args[2]);return (ROOT/args[2].split(':',1)[1]).read_bytes()
        with patch.object(launcher.subprocess,'check_output',side_effect=show):
            launcher.compare_with_commit(h.verify_assets(ASSETS),'c'*40)
        self.assertTrue(seen and all(x.startswith('c'*40+':') and chr(92) not in x for x in seen))

    def test_modal_child_gets_utf8_output(self):
        env=self.launcher().child_env(Path('marker.json'))
        self.assertEqual(env['PYTHONIOENCODING'],'utf-8')
        self.assertEqual(env['PYTHONUTF8'],'1')
        self.assertEqual(env['STUDY_D_GEMMA_STAGE_RECEIPT'],'marker.json')

    def test_evaluation_output_folder_checked_before_claim(self):
        with TemporaryDirectory() as temp:
            self.assertTrue(b.output_folder_ready(Path(temp)/'events.jsonl'))
            self.assertFalse(b.output_folder_ready(Path(temp)/'missing'/'events.jsonl'))


if __name__=='__main__':unittest.main()
