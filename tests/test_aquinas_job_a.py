"""Job A offline regression checks: no torch, weights, tokenizer, or books."""
from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from exploratory.aquinas_concept.job_a_inputs import INPUT, TOTALS, select_starts, sentence_starts
from exploratory.aquinas_concept.job_a_backend import aligned_log_probabilities
from exploratory.aquinas_concept.job_a_run import (SETTINGS, SOURCE, approval, run, validate_inputs, verify)
from exploratory.aquinas_concept.job_a_score import choose, score
from exploratory.aquinas_concept.openbook_inputs import ROOT, encode, sha
from exploratory.aquinas_concept.openbook_run import MODEL, WHEELS, WHEEL_SHA, STACK, save_atomic

INPUT_SHA = 'a663365ecc910ad831304383daa11f8d3e1cb160d5d94869eac7d7ee53670ad6'


def inputs():
    return json.loads((ROOT/INPUT).read_bytes())


def rows(data):
    return ([dict(kind='surprise',id=s['id'],positions=s['scored_positions'],
                  log_probabilities=[-1.0]*len(s['scored_positions'])) for s in data['sections']]
            + [dict(kind='continuation',id=p['id'],generated=p['reference']) for p in data['passages']])


def fixture(repo):
    data=inputs()
    texts={'exploratory/aquinas_concept/'+n:h for n,h in data['source_sha256'].items()}
    bound={n:sha((ROOT/n).read_bytes()) for n in (*SOURCE,INPUT,*texts)}
    for n in bound:
        p=repo/n
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes((ROOT/n).read_bytes())
    (repo/'COMMIT.txt').write_text('a'*40)
    binding=dict(job='job-a',commit='a'*40,inputs_sha256=INPUT_SHA,text_sha256=texts,
                 source_sha256=bound,model=MODEL,wheels=WHEELS,wheel_sha256=WHEEL_SHA,
                 stack=STACK,settings=SETTINGS,adapter=None)
    receipt=dict(approved=True,binding=binding,approval_words=approval(binding))
    return data,binding,receipt


class JobATests(unittest.TestCase):
    def test_inputs_integrity_counts(self):
        self.assertEqual(sha((ROOT/INPUT).read_bytes()), INPUT_SHA)
        data=inputs()
        validate_inputs(data)
        self.assertEqual(len(data['sections']),60)
        self.assertEqual(len(data['passages']),180)
        self.assertEqual(data['totals'],TOTALS)
        for name in TOTALS:
            self.assertEqual(sum(p['text']==name for p in data['passages']),36)
        for s in data['sections']:
            ps=[p for p in data['passages'] if p['section']==s['id']]
            for p in ps:
                joined=p['prompt'][1:]+p['reference']
                self.assertTrue(any(s['tokens'][i:i+100]==joined for i in range(len(s['tokens'])-99)))
            self.assertTrue(all(b['body_start']-a['body_start']>=100 for a,b in zip(ps,ps[1:])))

    def test_starts_leading_space_quotes_and_spacing(self):
        text='Title\n\nAlpha.  Beta! \u201d Gamma? \"Delta'
        body=text.index('Alpha')
        # One token holds both spaces and the next capital.
        offsets=[(i,i+1) for i in range(len(text))]
        beta=text.index('Beta')
        offsets[beta-2]=(beta-2,beta+1)
        offsets[beta]=(beta,beta)  # remove overlapping artificial character token
        starts=sentence_starts(text,body,offsets)
        self.assertIn(beta-2,starts)
        self.assertIn(body,starts)
        self.assertNotIn(text.index('Gamma'),starts) # closing quote after whitespace is not the rule
        self.assertIn(text.index('"Delta'),starts)

    def test_selection_ties_spacing_tail(self):
        self.assertEqual(select_starts([0,100,140,160,220,300,301],400),[0,140,300])
        self.assertEqual(select_starts([0,100,200,201],300),[0,100,200])
        with self.assertRaises(ValueError):
            select_starts([0,90,199],299)

    def test_alignment_hand_computed_fake_model(self):
        class Fake:
            def __call__(self,prefix):
                # BOS predicts token 1 with p=1/2; token 1 predicts token 2 with p=1/4.
                return {1:math.log(.5),2:math.log(.125)} if prefix==[0] else {1:math.log(.125),2:math.log(.25)}
        got=aligned_log_probabilities([0,1,2],[1,2],Fake())
        self.assertEqual(got,[math.log(.5),math.log(.25)])
        self.assertAlmostEqual(-sum(got),math.log(8))
        with self.assertRaises(ValueError):
            aligned_log_probabilities([0,1],[1],lambda _: {1:float('nan')})

    def test_choice_strict_boundary_and_ties(self):
        def v(delta):
            return dict(packet=dict(per_token=0,per_character=0),
                        geology=dict(per_token=0,per_character=2),
                        astronomy=dict(per_token=delta,per_character=0),
                        clock=dict(per_token=1,per_character=0))
        self.assertEqual(choose(v(math.nextafter(.02,0)))[0],'astronomy')
        self.assertEqual(choose(v(.02))[0],'geology')
        self.assertEqual(choose(v(math.nextafter(.02,1)))[0],'geology')
        d=v(0)
        d['geology']['per_character']=0
        self.assertEqual(choose(d)[0],'geology')

    def test_replay_invalid_incomplete_duplicate_nonfinite(self):
        data=inputs()
        raw=rows(data)
        full=score(data,raw)
        self.assertTrue(full['complete'])
        self.assertEqual(full['recited'],{n:36 for n in TOTALS})
        self.assertIsNone(score(data,raw[1:])['chosen_manual'])
        self.assertIsNone(score(data,raw+[raw[0]])['chosen_manual'])
        for bad in (float('nan'),float('inf'),float('-inf'),1.0):
            changed=deepcopy(raw)
            changed[0]['log_probabilities'][0]=bad
            self.assertIsNone(score(data,changed)['chosen_manual'])
        changed=deepcopy(raw)
        changed[0]['positions'][0]+=1
        self.assertIsNone(score(data,changed)['chosen_manual'])
        broken=score(data,raw+[dict(kind='continuation',id='packet-01-1',generated=[])])
        self.assertEqual((broken['complete'],broken['surprise_complete'],broken['chosen_manual']),
                         (False,True,full['chosen_manual']))
        # The first mismatch, including an end token, ends the matching prefix.
        changed=deepcopy(raw)
        changed[60]['generated'][31]=-0 # legal token 0, not a resample
        self.assertEqual(score(data,changed)['recited']['packet'],35)

    def test_receipt_refusal_and_saved_stop_resume_refusal(self):
        with tempfile.TemporaryDirectory() as td:
            repo=Path(td)/'repo'
            repo.mkdir()
            data,binding,receipt=fixture(repo)
            for bad in ({},dict(receipt,approved=False),dict(receipt,approval_words='approve')):
                with self.assertRaises(ValueError):
                    verify(binding,bad)
            output=Path(td)/'output'
            count=0
            def fake(mounted,inputs):
                def surprise(section):
                    nonlocal count
                    count+=1
                    if count==3:
                        raise RuntimeError('scripted failure')
                    return [-1.0]*len(section['scored_positions'])
                return surprise,lambda p:list(p['reference'])
            with self.assertRaises(RuntimeError):
                run(binding,receipt,repo,None,output,load_backend=fake)
            before=(output/'raw.json').read_bytes()
            self.assertEqual(len(json.loads(before)['rows']),2)
            with self.assertRaises(ValueError):
                run(binding,receipt,repo,None,output,load_backend=fake)
            self.assertEqual((output/'raw.json').read_bytes(),before)
            with self.assertRaises(ValueError):
                run(binding,{},repo,None,Path(td)/'refused',load_backend=fake)
            self.assertFalse((Path(td)/'refused').exists())

    def test_atomic_save(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'raw.json'
            save_atomic(path,dict(rows=[1]))
            save_atomic(path,dict(rows=[1,2]))
            self.assertEqual(json.loads(path.read_bytes()),dict(rows=[1,2]))
            self.assertFalse(path.with_suffix('.tmp').exists())

    def test_stager_notebook_header_and_source_binding(self):
        from exploratory.aquinas_concept import job_a_stage as stager
        def git(command,cwd):
            args=command[1:]
            if args[:1]==['show']:
                return (ROOT/args[1].split(':',1)[1]).read_bytes()
            if args==['rev-parse','HEAD']:
                return ('a'*40).encode()
            if args[:1]==['status']:
                return b''
            raise AssertionError(args)
        with tempfile.TemporaryDirectory() as td, patch.object(stager.subprocess,'check_output',side_effect=git):
            stage=Path(td)/'stage'
            binding=stager.stage(stage,'a'*40,'fixture')
            slug=binding['source_dataset'].split('/')[1].removesuffix('-source')
            nb=json.loads((stage/slug/'job_a.ipynb').read_bytes())
            self.assertEqual(nb['metadata']['kernelspec']['name'],'python3')
            self.assertEqual(nb['cells'][0]['id'],'aquinas-agentic')
            from exploratory.aquinas_concept.job_a_rehearse import unpack_like_kaggle
            source=stage/(slug+'-source')
            unpack_like_kaggle(source)
            self.assertTrue((source/'COMMIT.txt').is_file())
            for name,digest in binding['source_sha256'].items():
                self.assertEqual(sha((source/name).read_bytes()),digest)
            receipt=json.loads((stage/(slug+'-receipt')/'receipt.json').read_bytes())
            with self.assertRaises(ValueError):
                verify(binding,receipt)
            self.assertEqual(binding['inputs_sha256'],INPUT_SHA)

    def test_real_inference_code_on_a_tiny_random_gemma(self):
        """Chunked, cached scoring equals one full pass, past the sliding window; continuation equals plain greedy."""
        try:
            import torch
            from transformers import Gemma3Config, Gemma3ForConditionalGeneration
        except ImportError:
            self.skipTest('torch and transformers not installed')
        import random
        from exploratory.aquinas_concept import job_a_backend
        torch.manual_seed(1)
        rng,size=random.Random(1),400
        config=Gemma3Config(
            text_config=dict(vocab_size=size,hidden_size=64,intermediate_size=128,num_hidden_layers=7,
                             num_attention_heads=4,num_key_value_heads=2,head_dim=16,sliding_window=40,
                             max_position_embeddings=4096,query_pre_attn_scalar=16),
            vision_config=dict(hidden_size=32,intermediate_size=64,num_hidden_layers=1,num_attention_heads=2,
                               image_size=56,patch_size=14),
            mm_tokens_per_image=4,image_token_index=size-1,boi_token_index=size-2,eoi_token_index=size-3)
        model=Gemma3ForConditionalGeneration._from_config(config,attn_implementation='sdpa').eval()
        self.assertLessEqual({'sliding_attention','full_attention'},set(model.config.text_config.layer_types))
        with torch.no_grad():
            for p in model.parameters():
                if p.dim()==2:
                    p.mul_(6)  # so that predictions visibly depend on context
        class OnCPU:
            def __getattr__(self,name):
                return getattr(torch,name)
            def tensor(self,*a,device=None,**k):
                return torch.tensor(*a,**k)
            def ones(self,*a,device=None,**k):
                return torch.ones(*a,**k)
        with (patch.object(job_a_backend,'load_model',lambda mounted,load_tokenizer:(OnCPU(),None,model,None)),
              patch.object(Path,'is_file',lambda self:True),
              patch('exploratory.aquinas_concept.openbook_inputs.checked')):
            surprise,continuation=job_a_backend.backend(None,dict(start_token=2,tokenizer_sha256=''))
        for length in (31,32,33,150):
            tokens=[rng.randrange(5,size-5) for _ in range(length)]
            scored=list(range(7,length))
            got=surprise(dict(tokens=tokens,scored_positions=scored))
            with torch.inference_mode():
                full=torch.log_softmax(model(input_ids=torch.tensor([[2]+tokens]),use_cache=False).logits.float(),-1)[0]
            for i,value in zip(scored,got):
                self.assertAlmostEqual(value,full[i,tokens[i]].item(),places=4)
        ids=[2]+[rng.randrange(5,size-5) for _ in range(50)]
        plain=list(ids)
        with torch.inference_mode():
            for _ in range(50):
                plain.append(model(input_ids=torch.tensor([plain]),use_cache=False).logits[0,-1].argmax().item())
        self.assertEqual(continuation(dict(prompt=ids)),plain[51:])
