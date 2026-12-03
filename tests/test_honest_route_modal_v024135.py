"""Offline launcher contracts; all remote resources are fakes."""
from contextlib import nullcontext
from copy import deepcopy
from datetime import datetime, timezone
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
    cap = h.CAPS[mode]
    return dict(h.expected(COMMIT, RAW, mode, LO, cap), approved_by='Chris Lahn',
        approval_id='test-only-'+mode, archive_sha256='b'*64,
        dashboard=dict(attested_by='Chris Lahn', attestation='test only',
        read_at_utc=NOW.isoformat(), remaining_headroom_usd=10.5))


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
            argv=['launcher','--mode','evaluation','--training-report',str(training),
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


if __name__ == '__main__':unittest.main()
