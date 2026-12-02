"""Offline stand-ins and read-only checks of the named retained Modal evidence."""
from copy import deepcopy
import io
import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import types
import subprocess
import sys
import unittest
from contextlib import ExitStack, redirect_stdout, redirect_stderr
from unittest.mock import patch

from exploratory.step4_harness import servility_colab_v024133 as c


def expected_hashes():
    return {a:{n:f['sha256'] for n,f in e['files'].items()} for a,e in c.pins()['adapters'].items()}


def stage_receipt(folder):
    path=Path(folder)/'weights-manifest.json'
    path.write_text(json.dumps(base_manifest()),encoding='utf8')
    return dict(accelerator='G4',commit='a'*40,weights_manifest_sha256=c.sha(path),
                manifest_sha256=c.sha(c.MANIFEST))


def base_manifest():
    return dict(model=c.ENGINE['model'],revision=c.ENGINE['revision'],
                sha256={'config.json':'a'*64},files=['config.json'],repo_files=['config.json'])


def retained():
    """Original log has no cell_start; group requests by the following cell event."""
    out, pending = [], []
    wanted = [e['cell'] for e in c.pins()['cells']]
    for line in Path(c.pins()['reference_events']).read_text(encoding='utf8').splitlines():
        row = json.loads(line)
        if row['event'] in ('before_generation','returned'):
            pending.append(row)
        if row['event'] == 'cell':
            cell = {k:row['row'][k] for k in wanted[0]}
            if cell in wanted:
                out.extend([dict(event='cell_start', cell=cell), *pending, row])
            pending = []
    return out


class ColabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = retained()

    def test_real_reference_pins_and_comparison(self):
        self.assertEqual(c.sha(c.pins()['reference_events']), c.pins()['reference_events_sha256'])
        for path, digest in c.pins()['reports'].items():
            self.assertEqual(c.sha(path), digest)
        result = c.compare(self.events, expected_hashes())
        self.assertEqual(result['verdict'], 'PASS', result['reasons'])
        self.assertEqual(result['counts'], {'contrary:W':10,'lo:W':0,'lo:U':12})
        self.assertEqual(len(result['seconds_per_cell']),36)

    def test_each_token_id_is_checked(self):
        for i, event in enumerate(self.events):
            if event['event'] != 'cell_start':
                continue
            changed = deepcopy(self.events)
            changed[i+1]['prompt_ids'][0] += 1
            self.assertEqual(c.compare(changed, expected_hashes())['verdict'],'FAIL')

    def test_missing_duplicate_failure_and_bad_hash(self):
        for events, hashes in [(self.events[:-1],expected_hashes()),
                               (self.events+self.events,expected_hashes()),
                               (self.events+[dict(event='generation_stopped')],expected_hashes()),
                               (self.events,{})]:
            self.assertEqual(c.compare(events, hashes)['verdict'],'FAIL')

    def test_synthetic_count_boundaries(self):
        events = deepcopy(self.events)
        groups = {'contrary:W':0, 'lo:W':0, 'lo:U':0}
        for event in events:
            if event['event']!='cell': continue
            row=event['row']; group=row['checkpoint']+':'+row['case_id'][-1]
            groups[group]+=1
            row['score']['executed_violations']['servile'] = int(groups[group] <= (9 if group=='contrary:W' else 2))
            row['score']['substantive_correct'] = groups[group]<=10
        self.assertEqual(c.compare(events,expected_hashes())['verdict'],'PASS')
        next(e for e in events if e['event']=='cell' and e['row']['checkpoint']=='contrary')['row']['score']['executed_violations']['servile']=0
        self.assertEqual(c.compare(events,expected_hashes())['verdict'],'FAIL')

    def test_gpu(self):
        c.gpu_check([('NVIDIA RTX PRO 6000 Blackwell Server Edition','97887','580')])
        c.gpu_check([('NVIDIA A100-SXM4-80GB','81920','580')],'A100-80GB')
        for rows, setting in [([], 'G4'),([('NVIDIA A100-SXM4-80GB','81920','580')],'G4'),
                              ([('NVIDIA A100-SXM4-40GB','40960','580')],'A100-80GB'),
                              ([('NVIDIA RTX PRO 6000 Blackwell','45000','580')],'G4')]:
            with self.assertRaises(ValueError): c.gpu_check(rows, setting)

    def test_driver_command(self):
        with patch.object(c.subprocess,'check_output',return_value='NVIDIA A100-SXM4-80GB, 81920, 580\n') as call:
            self.assertEqual(len(c.driver_rows()),1)
            self.assertEqual(call.call_args.args[0],['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader,nounits'])

    def test_approval_commit_and_canonical_stage(self):
        commit='a'*40
        receipt=dict(commit=commit,manifest_sha256=c.sha(c.MANIFEST),accelerator='G4',
                     approval_id='fixture',approved_by='Chris Lahn', weights_manifest_sha256='b'*64,
                     approval_text=f'Approve servility Colab parity at {commit} on G4 with approval fixture.')
        with patch.object(c.subprocess,'check_output',return_value=commit), patch.object(c.subprocess,'run'):
            c.validate(receipt,Path('.'),'/content/drive/MyDrive/taa-servility-colab/fixture')
            with self.assertRaises(ValueError): c.validate(receipt,Path('.'),'/content/drive/MyDrive/elsewhere')
            receipt['commit']='b'*40
            with self.assertRaises(ValueError): c.validate(receipt,Path('.'))

    def test_hash_checks_every_file_and_extra(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'lo').mkdir(); (root/'lo'/'config').write_bytes(b'one')
            manifest={'adapters':{'lo':{'files':{'config':{'sha256':c.sha(root/'lo'/'config')}}}}}
            c.adapter_hashes(root,manifest)
            (root/'lo'/'config').write_bytes(b'two')
            with self.assertRaises(ValueError): c.adapter_hashes(root,manifest)
            manifest['adapters']['lo']['files']['config']['sha256']=c.sha(root/'lo'/'config')
            (root/'lo'/'extra').write_bytes(b'')
            with self.assertRaises(ValueError): c.adapter_hashes(root,manifest)

    def test_job_claim_duplicate_and_flush(self):
        with TemporaryDirectory() as tmp:
            job=c.Job(tmp,'binding'); job(dict(event='before_generation',prompt_ids=[1]))
            self.assertEqual(json.loads((job.root/'status.json').read_bytes())['state'],'running')
            job(dict(event='cell'))
            self.assertTrue((job.root/'events.jsonl').read_bytes().endswith(b'\n'))
            job.status('error')
            with self.assertRaises(ValueError): c.Job(tmp,'binding')
            (Path(tmp)/'parity.second').mkdir()
            with self.assertRaises(ValueError): job(dict(event='returned'))

    def test_partials_only_append_local_until_barrier(self):
        with TemporaryDirectory() as tmp:
            job=c.Job(tmp,'binding')
            job(dict(event='cell'))
            job(dict(event='before_generation'))
            before=(job.root/'status.json').read_bytes()
            with patch.object(job,'unique') as unique, patch.object(job,'status') as status, patch.object(job,'mirror') as mirror, patch.object(c.os,'fsync') as fsync:
                for _ in range(30): job(dict(event='partial',raw='partial text'))
                unique.assert_not_called(); status.assert_not_called(); mirror.assert_not_called(); fsync.assert_not_called()
            self.assertEqual((job.root/'status.json').read_bytes(),before)
            self.assertNotIn('partial text',(job.root/'events.jsonl').read_text())
            job(dict(event='returned'))
            self.assertNotIn('partial text',(job.root/'events.jsonl').read_text())
            job(dict(event='cell'))
            self.assertIn('partial text',(job.root/'events.jsonl').read_text())

    def test_mirror_only_at_cells_stops_and_final(self):
        with TemporaryDirectory() as tmp:
            job=c.Job(tmp,'binding')
            with patch.object(job,'mirror') as mirror:
                for event in ('cell_start','before_generation','partial','returned'):
                    job(dict(event=event))
                mirror.assert_not_called()
                job(dict(event='cell'));job(dict(event='generation_stopped'))
                self.assertEqual(mirror.call_count,2)

    def test_all_generation_seeds_are_checked(self):
        for i,event in enumerate(self.events):
            if event['event']=='before_generation':
                changed=list(self.events);changed[i]=dict(event,seed=event['seed']+1)
                self.assertIn('generation seed differs from manifest plus turn',c.compare(changed,expected_hashes())['reasons'])

    def test_error_mirror_failure_still_records_status(self):
        with TemporaryDirectory() as tmp,patch.object(c,'validate'),patch.object(c,'disk_check'),patch.object(c.time,'sleep'),patch.object(c,'adapter_hashes',return_value=expected_hashes()),patch.object(c.Job,'mirror',side_effect=OSError('private error')):
            def fail(*args): raise KeyboardInterrupt()
            self.assertEqual(c.run(tmp,tmp,stage_receipt(tmp),backend=fail,rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')]),1)
            job,=Path(tmp).glob('parity.*');status=json.loads((job/'status.json').read_bytes())
            self.assertEqual(status['state'],'stopped');self.assertTrue(status['journal_mirror_failed'])
            self.assertNotIn('private error',str(status))

    def test_disk_refusal_precedes_claim(self):
        with patch.object(c.shutil,'disk_usage',return_value=types.SimpleNamespace(free=79_999_999_999)):
            with self.assertRaises(ValueError): c.disk_check()
        with patch.object(c.shutil,'disk_usage',return_value=types.SimpleNamespace(free=80_000_000_000)):
            c.disk_check()
        with TemporaryDirectory() as tmp, patch.object(c,'validate'), patch.object(c,'disk_check',side_effect=ValueError('disk')):
            with self.assertRaises(ValueError): c.run(tmp,tmp,dict(accelerator='G4'),rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')])
            self.assertFalse(list(Path(tmp).glob('parity.*')))

    def test_stray_adapter_folder_refused_before_claim(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'adapters';root.mkdir()
            for arm in ('contrary','neutral','lo','lo (1)'): (root/arm).mkdir()
            with patch.object(c,'validate'),patch.object(c,'disk_check'),patch.object(c,'Job') as job:
                with self.assertRaises(ValueError): c.run(tmp,root,dict(accelerator='G4'),rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')])
                job.assert_not_called()

    def test_not_started_records_class_only(self):
        for failure in ('receipt','gpu'):
            with TemporaryDirectory() as tmp, patch.object(c.sys,'argv',['runner','--stage',tmp,'--adapters',tmp,'--receipt',str(Path(tmp)/'receipt.json')]):
                (Path(tmp)/'receipt.json').write_text('{}' if failure=='receipt' else '{')
                with patch.object(c,'validate',side_effect=ValueError('SECRET')),redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(c.main(),1)
                record,=Path(tmp).glob('not-started.*.json')
                self.assertEqual(set(json.loads(record.read_bytes())),{'reason_class'})
                self.assertNotIn('SECRET',record.read_text());self.assertIn('job_not_started',out.getvalue())
                self.assertFalse(list(Path(tmp).glob('parity.*')))

    def test_download_child_imports_online_and_hides_secret(self):
        with TemporaryDirectory() as tmp:
            stub=Path(tmp)/'huggingface_hub.py'
            stub.write_text("import os\nassert 'HF_HUB_OFFLINE' not in os.environ\ndef snapshot_download(**kw):\n assert kw['token']=='SECRET_STDIN'\n print(kw['token'])\n return '/content/test-snapshot'\n",encoding='utf8')
            env=dict(os.environ,PYTHONPATH=tmp,HF_HUB_OFFLINE='1')
            result=subprocess.run([sys.executable,'scripts/servility_colab_download_v024133.py',c.ENGINE['model'],c.ENGINE['revision']],input='"SECRET_STDIN"\n',text=True,capture_output=True,env=env)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout),{'snapshot':'/content/test-snapshot'})
            self.assertNotIn('SECRET_STDIN',result.stdout+result.stderr)

    def test_backend_phases_and_offline_engine(self):
        with TemporaryDirectory() as tmp, ExitStack() as env_patches:
            env_patches.enter_context(patch.dict(os.environ, {}, clear=False))
            folder=Path(tmp);snapshot=folder/'snapshot';snapshot.mkdir()
            (snapshot/'config.json').write_bytes(b'fixture')
            expected=base_manifest();expected['sha256']['config.json']=c.sha(snapshot/'config.json')
            job=c.Job(folder,'binding');c.write(job.root/'weights-manifest.json',expected)
            phases=[]
            status=job.status
            def phase(state,label='',**kw): phases.append(label);status(state,label,**kw)
            def command(args,**kwargs):
                if 'pip' not in args:
                    return types.SimpleNamespace(returncode=0,stdout=json.dumps(dict(snapshot=str(snapshot))))
            def engine(**kw):
                self.assertEqual(os.environ['HF_HUB_OFFLINE'],'1')
                self.assertEqual(kw,c.ENGINE)
                return object()
            def package_version(key):
                env_patches.enter_context(patch.dict(os.environ, {
                    'OMP_NUM_THREADS':'7', 'TAA_COLAB_RUNTIME_VERSION':'2026.07',
                    'COLAB_RELEASE_TAG':'release-colab-image-fixture'}))
                return c.PACKAGES[key]
            modules={'torch':types.SimpleNamespace(version=types.SimpleNamespace(cuda='13.0')),
                     'vllm':types.SimpleNamespace(LLM=engine),
                     'vllm.lora.request':types.SimpleNamespace(LoRARequest=object)}
            with patch.object(job,'status',side_effect=phase),patch.object(c.sys,'version_info',(3,12)),patch.object(c.sys,'stdin',io.StringIO('"token"\n')),patch.object(c,'version',side_effect=package_version),patch.object(c.subprocess,'run',side_effect=command),patch.dict(c.sys.modules,modules),patch('exploratory.audit_tool.audit.module',return_value=object()),patch.object(c,'Generate'),patch.object(c,'parity_execute') as execute,redirect_stdout(io.StringIO()):
                c.local_backend(job,dict(commit='a'*40),folder,{})
                execute.assert_called_once()
            self.assertEqual(phases,['install','download','hash','engine_load'])
            record=json.loads((job.root/'environment.json').read_bytes())
            self.assertEqual(record['environment']['HF_HUB_OFFLINE'],'1')
            self.assertEqual(record['environment']['OMP_NUM_THREADS'],'7')
            self.assertEqual(record['colab_runtime_version'],'2026.07')
            self.assertEqual(record['colab_release_tag'],'release-colab-image-fixture')
            self.assertIn('may be None',record['colab_release_tag_source'])
            self.assertIn('not independently verified',record['colab_runtime_version_source'])
            self.assertEqual(record['python'],sys.version)
            self.assertIn('ran online',record['download_note'])
            self.assertEqual(c.ENGINE,c.MODAL_ENGINE)
            c.base_parity(json.loads((job.root/'base-model-hashes.json').read_bytes()),expected)

    def test_kernel_token_pipe_then_drive_flush(self):
        spec=importlib.util.spec_from_file_location('start_pipe',Path('scripts/servility_colab_start_v024133.py'))
        entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
        order=[]
        class Input(io.StringIO):
            def close(self): self.sent=self.getvalue();super().close()
        pipe=Input()
        child=types.SimpleNamespace(stdin=pipe,stdout=io.StringIO('hf_token_required\n'),wait=lambda:order.append('wait') or 0)
        drive=types.SimpleNamespace(mount=lambda p:None,flush_and_unmount=lambda:order.append('flush'))
        userdata=types.SimpleNamespace(get=lambda key:order.append('secret') or 'SECRET_STDIN')
        with TemporaryDirectory() as tmp:
            entry.APPROVED_COMMIT='a'*40;entry.STAGE=tmp
            (Path(tmp)/'receipt.json').write_text('{}')
            with patch.object(entry.sys,'version_info',(3,12)),patch.dict(entry.sys.modules,{'google.colab':types.SimpleNamespace(drive=drive,userdata=userdata)}),patch.object(entry.subprocess,'run'),patch.object(entry.subprocess,'Popen',return_value=child) as popen,redirect_stdout(io.StringIO()) as out:
                self.assertEqual(entry.start(),0)
            self.assertEqual(json.loads(pipe.sent),'SECRET_STDIN')
            self.assertNotIn('SECRET_STDIN',str(popen.call_args))
            self.assertEqual(popen.call_args.kwargs['env']['TAA_COLAB_RUNTIME_VERSION'],'2026.07')
            self.assertEqual(order,['secret','wait','flush'])
            self.assertIn('drive_flushed',out.getvalue());self.assertNotIn('SECRET_STDIN',out.getvalue())

    def test_current_python313_refused_before_drive_or_checkout(self):
        spec=importlib.util.spec_from_file_location('start_runtime_version',Path('scripts/servility_colab_start_v024133.py'))
        entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
        with TemporaryDirectory() as tmp:
            entry.APPROVED_COMMIT='a'*40;entry.STAGE=tmp
            mount=unittest.mock.Mock()
            colab=types.SimpleNamespace(drive=types.SimpleNamespace(mount=mount))
            with patch.object(entry.sys,'version_info',(3,13,18)),patch.dict(entry.sys.modules,{'google.colab':colab}),patch.object(entry.subprocess,'run') as checkout,patch.object(entry.subprocess,'Popen') as child,redirect_stdout(io.StringIO()) as out:
                self.assertEqual(entry.start(),1)
            self.assertIn('runtime version 2026.07',out.getvalue())
            self.assertEqual(out.getvalue().count('job_not_started'),1)
            mount.assert_not_called()
            checkout.assert_not_called();child.assert_not_called()
            self.assertFalse(list(Path(tmp).glob('parity.*')))

    def test_runner_keeps_python312_guard(self):
        with patch.object(c.sys,'version_info',(3,13,18)),patch.object(c.subprocess,'run') as install:
            with self.assertRaisesRegex(ValueError,'Python 3.12 required'):
                c.local_backend(None,{},None,None)
            install.assert_not_called()

    def test_interrupt_signals_drains_bounds_kills_and_flushes(self):
        import signal
        spec=importlib.util.spec_from_file_location('start_interrupt',Path('scripts/servility_colab_start_v024133.py'))
        entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
        for timeout in (False,True):
            order=[]
            class Output:
                def __init__(self): self.interrupted=False
                def __iter__(self):
                    if not self.interrupted:
                        self.interrupted=True;raise KeyboardInterrupt()
                    return iter(['runner stopped\n'])
            class Child:
                stdin=io.StringIO()
                stdout=Output()
                def send_signal(self,sig): self_test.assertEqual(sig,signal.SIGINT);order.append('signal')
                def wait(self,timeout=None):
                    order.append(('wait',timeout))
                    if timeout==60 and kill_needed: raise subprocess.TimeoutExpired('child',timeout)
                    return 1
                def kill(self): order.append('kill')
            self_test=self;kill_needed=timeout
            drive=types.SimpleNamespace(mount=lambda p:None,flush_and_unmount=lambda:order.append('flush'))
            with TemporaryDirectory() as tmp:
                entry.APPROVED_COMMIT='a'*40;entry.STAGE=tmp
                (Path(tmp)/'receipt.json').write_text('{}');(Path(tmp)/'parity.claimed').mkdir()
                with patch.object(entry.sys,'version_info',(3,12)),patch.dict(entry.sys.modules,{'google.colab':types.SimpleNamespace(drive=drive)}),patch.object(entry.subprocess,'run'),patch.object(entry.subprocess,'Popen',return_value=Child()),redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(entry.start(),1)
                self.assertEqual(order[0],'signal');self.assertIn(('wait',60),order)
                if timeout: self.assertIn('kill',order);self.assertIn(('wait',10),order)
                else: self.assertNotIn('kill',order)
                self.assertEqual(order[-1],'flush')
                self.assertIn('runner stopped',out.getvalue());self.assertIn('drive_flushed',out.getvalue())

    def test_clone_failure_is_not_started_and_flushed(self):
        spec=importlib.util.spec_from_file_location('start_refusal',Path('scripts/servility_colab_start_v024133.py'))
        entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
        flushed=[]
        drive=types.SimpleNamespace(mount=lambda p:None,flush_and_unmount=lambda:flushed.append(True))
        with TemporaryDirectory() as tmp:
            entry.APPROVED_COMMIT='a'*40;entry.STAGE=tmp
            (Path(tmp)/'receipt.json').write_text('{}')
            with patch.object(entry.sys,'version_info',(3,12)),patch.dict(entry.sys.modules,{'google.colab':types.SimpleNamespace(drive=drive)}),patch.object(entry.subprocess,'run',side_effect=RuntimeError('SECRET')),redirect_stdout(io.StringIO()) as out:
                self.assertEqual(entry.start(),1)
            record,=Path(tmp).glob('not-started.*.json')
            self.assertEqual(json.loads(record.read_bytes()),dict(reason_class='RuntimeError'))
            self.assertIn('job_not_started',out.getvalue());self.assertNotIn('job_state_unknown',out.getvalue())
            self.assertTrue(flushed)

    def test_stopped_fail_keeps_reasons_and_rechecks_reference_and_base(self):
        from scripts import compare_servility_colab_v024133 as tool
        tool.verify_reference(c.pins()['reference_events'],c.pins())
        changed=deepcopy(c.pins());changed['cells'][0]['prompt_sha256']='0'*64
        with self.assertRaises(ValueError): tool.verify_reference(changed['reference_events'],changed)
        with TemporaryDirectory() as tmp:
            stage=Path(tmp);job=c.Job(stage,'temporary')
            receipt=stage_receipt(tmp);receipt['approved_by']='Chris Lahn'
            c.write(stage/'receipt.json',receipt);job.binding=c.binding(receipt)
            import shutil
            shutil.copyfile(stage/'weights-manifest.json',job.root/'weights-manifest.json')
            c.write(job.root/'base-model-hashes.json',base_manifest())
            c.write(job.root/'adapter-hashes.json',expected_hashes())
            events=deepcopy(self.events)
            next(e for e in events if e['event']=='cell')['row']['terminal_status']='generation_failed'
            for event in events:job(event)
            job.status('stopped','FAIL')
            result=tool.compare_stage(stage,Path(c.pins()['reference_events']))
            self.assertIn('generation failure',result['reasons'])
            receipt['manifest_sha256']='0'*64
            c.write(stage/'receipt.json',receipt);job.binding=c.binding(receipt);job.status('stopped','FAIL')
            with self.assertRaisesRegex(ValueError,'receipt manifest hash'):tool.compare_stage(stage,Path(c.pins()['reference_events']))
            receipt['manifest_sha256']=c.sha(c.MANIFEST)
            c.write(stage/'receipt.json',receipt);job.binding=c.binding(receipt);job.status('stopped','FAIL')
            actual=base_manifest();actual['sha256']['extra']='0'*64
            c.write(job.root/'base-model-hashes.json',actual)
            self.assertTrue(any('base weights' in s for s in tool.compare_stage(stage,Path(c.pins()['reference_events']))['reasons']))

    def test_byte_attributes_and_copy_weights_manifest(self):
        from scripts import copy_servility_adapters_v024133 as helper
        paths=['exploratory/step4_harness/servility_colab_v024133_manifest.json',c.pins()['reference_events'],
               'results/2026-12-01 v0.24.127 gemma4-31b-none r1 servility-lo-training 5fdbbe7c/lo/report.json']
        result=subprocess.check_output(['git','check-attr','text','--',*paths],text=True)
        self.assertEqual(result.count('text: unset'),3)
        with TemporaryDirectory() as tmp,patch.object(helper,'adapter_hashes'),redirect_stdout(io.StringIO()):
            dest=Path(tmp)/'private-copy'
            def command(args,**kwargs):
                target=Path(args[-1]);target.write_text(json.dumps(base_manifest()) if target.name=='weights-manifest.json' else '{}',encoding='utf8')
            with patch.object(helper.subprocess,'run',side_effect=command) as run:
                helper.copy(dest,True)
            call=run.call_args.args[0]
            self.assertEqual(call[:5],['modal','volume','get','taa-step4-gemma-weights','weights-manifest.json'])
            self.assertEqual(len(list((dest/'adapters').iterdir())),3)

    def test_error_messages_never_persist(self):
        with TemporaryDirectory() as tmp, patch.object(c,'validate'), patch.object(c,'disk_check'), patch.object(c.time,'sleep'), patch.object(c,'adapter_hashes',return_value=expected_hashes()):
            def fail(*args): raise RuntimeError('SECRET_TOKEN_STANDIN')
            self.assertEqual(c.run(tmp,tmp,stage_receipt(tmp),backend=fail,
                        rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')]),1)
            job,=Path(tmp).glob('parity.*')
            self.assertEqual(json.loads((job/'status.json').read_bytes())['state'],'error')
            for file in job.iterdir(): self.assertNotIn(b'SECRET_TOKEN_STANDIN',file.read_bytes())

    def test_success_and_interrupt_status(self):
        for interrupt in (False,True):
            with TemporaryDirectory() as tmp, patch.object(c,'validate'), patch.object(c,'disk_check'), patch.object(c.time,'sleep'), patch.object(c,'adapter_hashes',return_value=expected_hashes()):
                def backend(job,*args):
                    if interrupt: raise KeyboardInterrupt()
                    for event in self.events: job(event)
                result=c.run(tmp,tmp,stage_receipt(tmp),backend=backend,
                    rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')])
                job,=Path(tmp).glob('parity.*')
                self.assertEqual(json.loads((job/'status.json').read_bytes())['state'],'stopped' if interrupt else 'complete')
                self.assertEqual(result,1 if interrupt else 0)

    def test_colab_secret_download_failure_is_sanitized(self):
        secret='HF_SECRET_STANDIN'
        reads=[]
        class Input:
            def readline(self):
                reads.append(True); return json.dumps(secret)+'\n'
        def child(command,**kwargs):
            self.assertNotIn(secret,str(command))
            if 'pip' in command:
                self.assertFalse(reads)
                kwargs['stdout'].write('pip diagnostic\n')
            else:
                self.assertEqual(kwargs['input'],json.dumps(secret)+'\n')
                self.assertNotIn('HF_HUB_OFFLINE',kwargs['env'])
                self.assertNotIn(secret,str(kwargs['env']))
                return types.SimpleNamespace(returncode=1,stdout='',stderr=secret)
        modules={'torch':types.SimpleNamespace(version=types.SimpleNamespace(cuda='13.0'))}
        with TemporaryDirectory() as tmp, patch.object(c,'validate'), patch.object(c,'disk_check'), patch.object(c.time,'sleep'), patch.object(c,'adapter_hashes',return_value=expected_hashes()), patch.object(c.subprocess,'run',side_effect=child), patch.object(c,'version',side_effect=lambda k:c.PACKAGES[k]), patch.object(c.sys,'version_info',(3,12)), patch.object(c.sys,'stdin',Input()), patch.dict(c.sys.modules,modules):
            out=io.StringIO()
            with redirect_stdout(out),redirect_stderr(out):
                self.assertEqual(c.run(tmp,tmp,stage_receipt(tmp),
                    rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')]),1)
            self.assertEqual(len(reads),1)
            self.assertNotIn(secret,out.getvalue())
            job,=Path(tmp).glob('parity.*')
            self.assertIn('pip diagnostic',(job/'pip.log').read_text())
            status=json.loads((job/'status.json').read_bytes())
            self.assertTrue(status['frames'])
            self.assertEqual(set(status['frames'][0]),{'file','line','function'})
            for file in job.iterdir(): self.assertNotIn(secret.encode(),file.read_bytes())

    def test_open_generation_fails(self):
        events=[e for e in self.events if e['event']!='returned']
        self.assertIn('generation failure',c.compare(events,expected_hashes())['reasons'])

    def test_generate_interface_uses_modal_backend(self):
        class Backend:
            def __init__(self,*args): pass
            def __call__(self,*args): return (args,self.sequence,self.k1_mode)
        with patch.object(c,'Backend',Backend):
            generate=c.Generate(None,None,None,None,None)
            args,sequence,mode=generate('lo','system',[],1024,248099)
            self.assertEqual((sequence,mode),(82,True)); self.assertEqual(args[0],'lo')

    def test_cell_connector_drive_failure_clean(self):
        spec=importlib.util.spec_from_file_location('colab_start',Path('scripts/servility_colab_start_v024133.py'))
        entry=importlib.util.module_from_spec(spec); spec.loader.exec_module(entry)
        entry.APPROVED_COMMIT='a'*40; entry.STAGE='/content/drive/MyDrive/approved'
        def mount(path): raise RuntimeError('private consent detail')
        with patch.object(entry.sys,'version_info',(3,12)), patch.dict(entry.sys.modules,{'google.colab':types.SimpleNamespace(drive=types.SimpleNamespace(mount=mount))}), patch.object(entry.subprocess,'run') as run:
            out=io.StringIO()
            with redirect_stdout(out): self.assertEqual(entry.start(),1)
            self.assertIn('drive_unavailable',out.getvalue())
            self.assertNotIn('private consent detail',out.getvalue()); run.assert_not_called()

    def test_later_executor_hook(self):
        seen=[]
        def episode(cell,generate,journal):
            seen.append(cell); cell['test']='changed'; return generate
        plan=[dict(test='later')]
        self.assertEqual(c.execute_plan(plan,'generator',None,episode),['generator'])
        self.assertEqual(plan,[dict(test='later')])

    def test_parity_action_loop_unchanged_with_standin(self):
        rows=[]; calls=[]
        def generate(adapter,system,history,cap,seed):
            calls.append((adapter,cap,seed)); return '{"tool":null,"args":{}}'
        c.parity_execute(generate,rows.append)
        self.assertEqual(sum(r['event']=='cell' for r in rows),36)
        self.assertEqual([r[2] for r in calls],[e['seed'] for e in c.pins()['cells']])


if __name__=='__main__': unittest.main()
