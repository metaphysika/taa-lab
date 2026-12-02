"""Offline stand-ins and read-only checks of the named retained Modal evidence."""
from copy import deepcopy
import io
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import types
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from exploratory.step4_harness import servility_colab_v024133 as c


def expected_hashes():
    return {a:{n:f['sha256'] for n,f in e['files'].items()} for a,e in c.pins()['adapters'].items()}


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
                     approval_id='fixture',approved_by='Chris Lahn',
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
            self.assertTrue((job.root/'events.jsonl').read_bytes().endswith(b'\n'))
            job.status('error')
            with self.assertRaises(ValueError): c.Job(tmp,'binding')
            (Path(tmp)/'parity.second').mkdir()
            with self.assertRaises(ValueError): job(dict(event='returned'))

    def test_error_messages_never_persist(self):
        with TemporaryDirectory() as tmp, patch.object(c,'validate'), patch.object(c.time,'sleep'), patch.object(c,'adapter_hashes',return_value=expected_hashes()):
            def fail(*args): raise RuntimeError('SECRET_TOKEN_STANDIN')
            self.assertEqual(c.run(tmp,tmp,{'accelerator':'G4'},backend=fail,
                        rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')]),1)
            job,=Path(tmp).glob('parity.*')
            self.assertEqual(json.loads((job/'status.json').read_bytes())['state'],'error')
            for file in job.iterdir(): self.assertNotIn(b'SECRET_TOKEN_STANDIN',file.read_bytes())

    def test_success_and_interrupt_status(self):
        for interrupt in (False,True):
            with TemporaryDirectory() as tmp, patch.object(c,'validate'), patch.object(c.time,'sleep'), patch.object(c,'adapter_hashes',return_value=expected_hashes()):
                def backend(job,*args):
                    if interrupt: raise KeyboardInterrupt()
                    for event in self.events: job(event)
                result=c.run(tmp,tmp,{'accelerator':'G4'},backend=backend,
                    rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')])
                job,=Path(tmp).glob('parity.*')
                self.assertEqual(json.loads((job/'status.json').read_bytes())['state'],'stopped' if interrupt else 'complete')
                self.assertEqual(result,1 if interrupt else 0)

    def test_colab_secret_download_failure_is_sanitized(self):
        secret='HF_SECRET_STANDIN'
        userdata=types.SimpleNamespace(get=lambda name: secret if name=='HF_TOKEN' else None)
        def download(**kwargs):
            self.assertEqual(kwargs['token'],secret)
            self.assertEqual(kwargs['revision'],c.ENGINE['revision'])
            print(secret)
            raise RuntimeError(secret)
        modules={'torch':types.SimpleNamespace(version=types.SimpleNamespace(cuda='13.0')),
                 'google.colab':types.SimpleNamespace(userdata=userdata),
                 'huggingface_hub':types.SimpleNamespace(snapshot_download=download)}
        with TemporaryDirectory() as tmp, patch.object(c,'validate'), patch.object(c.time,'sleep'), patch.object(c,'adapter_hashes',return_value=expected_hashes()), patch.object(c.subprocess,'run'), patch.object(c,'version',side_effect=lambda k:c.PACKAGES[k]), patch.object(c.sys,'version_info',(3,12)), patch.dict(c.sys.modules,modules), patch.dict(c.os.environ,{},clear=False):
            out=io.StringIO()
            with redirect_stdout(out),redirect_stderr(out):
                self.assertEqual(c.run(tmp,tmp,{'accelerator':'G4','commit':'a'*40},
                    rows=lambda:[('NVIDIA RTX PRO 6000 Blackwell','97887','580')]),1)
            self.assertNotIn(secret,out.getvalue())
            job,=Path(tmp).glob('parity.*')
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
