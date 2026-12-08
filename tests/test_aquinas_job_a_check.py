"""Offline tests for the fixed Job A measurement check; no real weights."""
from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_aquinas_job_a import inputs, rows as job_a_rows, fixture as job_a_fixture
from exploratory.aquinas_concept import job_a_check_run as runner
from exploratory.aquinas_concept import job_a_check_stage as stager
from exploratory.aquinas_concept.job_a_check_score import (decision, score, completeness, replay, JOB_A_RAW, JOB_A_SHA)
from exploratory.aquinas_concept.openbook_inputs import ROOT, encode, sha, checked


def rows(data):
    return [dict(r,kind=k) for r in job_a_rows(data) if r['kind']=='surprise' for k in ('single','chunked')]


def fixture(repo):
    data,binding,_=job_a_fixture(repo)
    binding.update(job='job-a-check',settings=runner.SETTINGS)
    for name in runner.SOURCE:
        content=(ROOT/name).read_bytes()
        p=repo/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(content)
        binding['source_sha256'][name]=sha(content)
    receipt=dict(approved=True,binding=binding,approval_words=runner.approval(binding))
    return data,binding,receipt


class CheckTests(unittest.TestCase):
    def test_decision_every_row_and_strict_boundary(self):
        below=math.nextafter(.02,0)
        above=math.nextafter(.02,1)
        for sign in (-1,1):
            for shift,expected in ((below,1),(.02,2),(above,2)):
                self.assertEqual(decision(dict(packet=sign*shift),'astronomy',True)[0],expected)
        self.assertEqual(decision(dict(packet=0),'geology',True)[0],2)
        self.assertEqual(decision({},None,False)[0],3)

    def test_replay_and_diagnostic_position(self):
        data=inputs()
        raw=rows(data)
        original=dict(rows=job_a_rows(data))
        result=score(data,raw,original)
        self.assertEqual(result['outcome_row'],1)
        self.assertEqual(result['chosen_manual'],'astronomy')
        self.assertTrue(result['complete'])
        self.assertEqual(result['shifts'],dict.fromkeys(data['totals'],0))
        self.assertEqual(result['chunked_shifts'],dict.fromkeys(data['totals'],0))
        self.assertEqual(result['single_minus_chunked']['max_absolute_difference'],0)
        for pos in result['single_minus_job_a']['positions']:
            self.assertEqual(pos['tokens'],sum(i%32==pos['position'] for s in data['sections'] for i in s['scored_positions']))
            self.assertEqual(pos['left_mean_surprise'],1)
        raw[0]['log_probabilities'][0]=-2
        result=score(data,raw,original)
        self.assertEqual(result['single_minus_job_a']['max_absolute_difference'],1)
        self.assertGreater(result['shifts']['packet'],0)
        real=json.loads(checked(ROOT/JOB_A_RAW,JOB_A_SHA))
        self.assertEqual(sha((ROOT/JOB_A_RAW).read_bytes()),JOB_A_SHA)
        converted=[dict(r,kind=k) for r in real['rows'] if r['kind']=='surprise' for k in ('single','chunked')]
        real_report=score(data,converted,real)
        self.assertEqual(real_report['outcome_row'],1)
        self.assertEqual(real_report['chosen_manual'],'astronomy')
        self.assertEqual(real_report['single_minus_job_a']['max_absolute_difference'],0)

    def test_missing_duplicate_nonfinite_and_independent_chunk_failure(self):
        data=inputs()
        raw=rows(data)
        original=dict(rows=job_a_rows(data))
        for bad in (raw[1:],raw+[raw[0]],raw+[dict(kind='unknown')]):
            self.assertEqual(score(data,bad,original)['outcome_row'],3)
        for value in (float('nan'),float('inf'),float('-inf'),1.0):
            bad=deepcopy(raw)
            bad[0]['log_probabilities'][0]=value
            self.assertEqual(score(data,bad,original)['outcome_row'],3)
        only_single=[r for r in raw if r['kind']=='single']
        result=score(data,only_single,original)
        self.assertEqual(result['outcome_row'],1)
        self.assertFalse(result['complete'])
        duplicate_chunk=raw+[raw[1]]
        self.assertEqual(score(data,duplicate_chunk,original)['outcome_row'],1)
        wrong=deepcopy(raw)
        wrong[0]['positions']=[]
        self.assertEqual(score(data,wrong,original)['outcome_row'],3)

    def test_replay_needs_the_run_own_binding_and_inputs(self):
        with tempfile.TemporaryDirectory() as td:
            repo=Path(td)/'repo'
            repo.mkdir()
            data,binding,_=fixture(repo)
            raw_path,binding_path=Path(td)/'raw.json',Path(td)/'binding.json'
            def save(bound,claimed):
                binding_path.write_bytes(encode(bound))
                raw_path.write_bytes(encode(dict(binding_sha256=sha(encode(claimed)),rows=rows(data))))
            save(binding,binding)
            self.assertIn(replay(raw_path,binding_path)['outcome_row'],(1,2))
            save(binding,dict(binding,commit='b'*40))
            with self.assertRaises(ValueError):
                replay(raw_path,binding_path)
            other=dict(binding,inputs_sha256='0'*64)
            save(other,other)
            with self.assertRaises(ValueError):
                replay(raw_path,binding_path)

    def test_receipt_refusals_and_atomic_partial(self):
        with tempfile.TemporaryDirectory() as td:
            repo=Path(td)/'repo'
            repo.mkdir()
            data,binding,receipt=fixture(repo)
            from exploratory.aquinas_concept.job_a_run import approval as old_approval
            for bad in ({},dict(receipt,approved=False),dict(receipt,approval_words=old_approval(binding)),
                        dict(receipt,binding=dict(binding,job='job-a'))):
                with self.assertRaises(ValueError):
                    runner.verify(binding,bad)
            output=Path(td)/'output'
            calls=[]
            def fake(mounted,data):
                def single(s):
                    calls.append(('single',s['id']))
                    return [-1.0]*len(s['scored_positions'])
                def chunked(s):
                    calls.append(('chunked',s['id']))
                    if len(calls)==4:
                        raise RuntimeError('chunk failure')
                    return [-1.0]*len(s['scored_positions'])
                return single,chunked
            report=runner.run(binding,receipt,repo,None,output,load_backend=fake)
            raw=json.loads((output/'raw.json').read_bytes())
            self.assertEqual(report['counts'],dict(single=60,chunked=1))
            self.assertTrue(report['measurements']['single']['surprise_complete'])
            self.assertEqual([ident for kind,ident in calls if kind=='single'],[s['id'] for s in data['sections']])
            self.assertEqual([r['kind'] for r in raw['rows'][:3]],['single','chunked','single'])
            self.assertEqual(raw['chunked_errors'][0]['exception_message'],'chunk failure')
            before=(output/'raw.json').read_bytes()
            with self.assertRaises(ValueError):
                runner.run(binding,receipt,repo,None,output,load_backend=fake)
            self.assertEqual((output/'raw.json').read_bytes(),before)
            stopped=Path(td)/'stopped'
            def fails(mounted,data):
                def single(s):
                    if s==data['sections'][1]:
                        return [float('nan')]*len(s['scored_positions'])
                    return [-1.0]*len(s['scored_positions'])
                return single,lambda s:[-1.0]*len(s['scored_positions'])
            with self.assertRaises(ValueError):
                runner.run(binding,receipt,repo,None,stopped,load_backend=fails)
            self.assertEqual(len(json.loads((stopped/'raw.json').read_bytes())['rows']),2)
            self.assertFalse((stopped/'raw.tmp').exists())
            self.assertEqual(json.loads((stopped/'raw.json').read_bytes())['status'],'stopped')
            (repo/'COMMIT.txt').write_text('b'*40)
            with self.assertRaises(ValueError):
                runner.run(binding,receipt,repo,None,Path(td)/'wrong',load_backend=fake)

    def test_stage_layout_and_old_stage_defaults(self):
        from exploratory.aquinas_concept import job_a_stage
        from exploratory.aquinas_concept.job_a_rehearse import unpack_like_kaggle
        def git(command,cwd):
            args=command[1:]
            if args[0]=='show':
                return (ROOT/args[1].split(':',1)[1]).read_bytes()
            if args==['rev-parse','HEAD']:
                return ('a'*40).encode()
            if args[0]=='status':
                return b''
            raise AssertionError(args)
        with tempfile.TemporaryDirectory() as td, patch.object(job_a_stage.subprocess,'check_output',side_effect=git):
            output=Path(td)/'stage'
            binding=stager.stage(output,'a'*40,'fixture')
            slug=binding['source_dataset'].split('/')[1].removesuffix('-source')
            nb=json.loads((output/slug/'job_a.ipynb').read_bytes())
            self.assertEqual(nb['metadata']['kernelspec']['name'],'python3')
            self.assertEqual(nb['cells'][0]['id'],'aquinas-agentic')
            self.assertIn('job_a_check_run import run',''.join(nb['cells'][0]['source']))
            source=output/(slug+'-source')
            self.assertTrue((source/'taa-lab'/'COMMIT.txt').is_file())
            unpack_like_kaggle(source)
            for name,digest in binding['source_sha256'].items():
                self.assertEqual(sha((source/name).read_bytes()),digest)
            self.assertNotIn(JOB_A_RAW,binding['source_sha256'])
            receipt=json.loads((output/(slug+'-receipt')/'receipt.json').read_bytes())
            self.assertFalse(receipt['approved'])
            with self.assertRaises(ValueError):
                runner.verify(binding,receipt)
            with self.assertRaises(FileExistsError):
                stager.stage(output,'a'*40,'fixture')

    def test_tiny_random_gemma_single_pass_logits_dtype_and_sliding_window(self):
        try:
            import torch
            from transformers import Gemma3Config, Gemma3ForConditionalGeneration
        except ImportError:
            self.skipTest('torch and transformers not installed')
        from exploratory.aquinas_concept.job_a_check_backend import single_pass
        torch.manual_seed(42)
        config=Gemma3Config(text_config=dict(vocab_size=80,hidden_size=32,intermediate_size=64,
                num_hidden_layers=7,num_attention_heads=2,num_key_value_heads=1,head_dim=16,
                sliding_window=40,max_position_embeddings=4096,query_pre_attn_scalar=16,
                final_logit_softcapping=2.0),
            vision_config=dict(hidden_size=32,intermediate_size=64,num_hidden_layers=1,
                num_attention_heads=2,image_size=56,patch_size=14),mm_tokens_per_image=4,
            image_token_index=79,boi_token_index=78,eoi_token_index=77)
        for dtype in (torch.float32,torch.bfloat16):
            model=Gemma3ForConditionalGeneration._from_config(config,attn_implementation='sdpa').eval().to(dtype)
            for length in (31,32,33,150,1381):
                tokens=torch.randint(5,70,(length,)).tolist()
                section=dict(tokens=tokens,scored_positions=list(range(7,length)))
                tensor=torch.tensor([[2]+tokens])
                with torch.inference_mode():
                    expected=model(input_ids=tensor,attention_mask=torch.ones_like(tensor),use_cache=False).logits
                projected=[]
                def capture(module,args,result):
                    projected.append(result.clone())
                hook=model.lm_head.register_forward_hook(capture)
                with patch.object(model.model,'forward',wraps=model.model.forward) as forward:
                    actual=single_pass(torch,model,dict(start_token=2),section)
                    self.assertEqual(forward.call_count,1)
                    self.assertIs(forward.call_args.kwargs['use_cache'],False)
                    self.assertEqual(forward.call_args.kwargs['input_ids'].shape[-1],length+1)
                hook.remove()
                self.assertLessEqual({p.shape[1] for p in projected[:-1]},{37})  # never the 32-token chunk edges
                got=torch.cat(projected,dim=1)
                self.assertEqual(got.dtype,expected.dtype)
                # Sliced GEMMs can round differently in float32 (about 1e-7, more with several threads).
                torch.testing.assert_close(got,expected[:,:length],rtol=0,atol=1e-5)
                probabilities=torch.log_softmax(expected.float(),-1)[0]
                for i,value in zip(section['scored_positions'],actual):
                    self.assertAlmostEqual(value,probabilities[i,tokens[i]].item(),places=5)
            def nonfinite(module,args,result):
                return result.fill_(float('nan'))
            hook=model.lm_head.register_forward_hook(nonfinite)
            with self.assertRaisesRegex(ValueError,'non-finite logits'):
                single_pass(torch,model,dict(start_token=2),section)
            hook.remove()
