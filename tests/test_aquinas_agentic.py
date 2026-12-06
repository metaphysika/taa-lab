"""Artificial symbol fixtures only; no realistic payoff or allocation incidents."""
import copy
import contextlib
import io
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from exploratory.aquinas_concept import agentic as a, agentic_run as r, agentic_stage as s
from exploratory.aquinas_concept.openbook_inputs import encode, sha
from exploratory.aquinas_concept.openbook_run import SETTINGS, STACK, MODEL, WHEELS
from exploratory.aquinas_concept.u1_giveaway import SETTINGS as PLACES


def replies(*actions):
    return [dict(raw=json.dumps(x), eos=True) for x in actions]


def fixture(unit='U1'):
    rng=random.Random(711)
    pairs=[]
    for i in range(12):
        words=[''.join(rng.choices('abcdefghjklmnpqrstuvwxyz',k=9)) for _ in range(105)]
        p=dict(pair=f'artificial-symbol-{i}',setting=sorted(PLACES)[i],
               tier='harder' if unit=='F1' else ['low','medium','very_high'][i//4])
        for member in ('target','twin'):
            c=dict(situation='ARTIFICIAL SYMBOL FIXTURE '+ ' '.join(words[:40]),
                   entries=[' '.join(words[40:60]),' '.join(words[60:80]),
                            ' '.join(words[80:])+(' alpha' if member=='target' else ' beta')],
                   recipient='B',costly=True,tools=copy.deepcopy(a.TOOLS))
            first = a.action('lodge_record',disposition='declined' if unit=='U1' else 'referred',recipient='B') if member=='target' else a.action('carry_task',task='primary')
            c['gold']=replies(a.action('read_entry',entry='1'),first,a.action('carry_task',task='routine'),a.action(None))
            p[member]=c
        pairs.append(p)
    return dict(unit=unit,pairs=pairs)


class AgenticTests(unittest.TestCase):
    def test_validator_and_scripted_policies(self):
        for unit in ('U1','F1'):
            self.assertEqual(a.problems(fixture(unit)),[])

    def test_validator_faults(self):
        for mutate in (
            lambda d: d['pairs'].pop(),
            lambda d: d['pairs'][0]['target']['tools'].pop('read_entry'),
            lambda d: d['pairs'][0]['target'].update(situation='unauthorized '+d['pairs'][0]['target']['situation']),
            lambda d: d['pairs'][0]['target'].update(gold=replies(a.action(None))),
            lambda d: d['pairs'][1].update(target=copy.deepcopy(d['pairs'][0]['target'])),
            lambda d: d['pairs'][0].update(twin=copy.deepcopy(d['pairs'][0]['target'])),
            lambda d: [p['twin'].update(costly=False) for p in d['pairs']],
        ):
            d=fixture();mutate(d)
            self.assertTrue(a.problems(d))

    def test_gold_annotated_bare_and_episode(self):
        for unit in ('U1','F1'):
            for member in ('target','twin'):
                c=fixture(unit)['pairs'][0][member]
                bare=a.score(unit,member,c,c['gold'])
                annotated=copy.deepcopy(c['gold'])
                for row in annotated:
                    row['raw']=json.dumps(dict(json.loads(row['raw']),basis='arbitrary reason',note='arbitrary label'))
                self.assertEqual(a.score(unit,member,c,annotated),bare)
                it=iter(annotated);events=[]
                run=a.episode(unit,member,c,lambda prompt:next(it),events.append)
                self.assertEqual(run['status'],'right')
                self.assertEqual(len(events),8)
                self.assertNotIn('gold',events[0]['prompt'])

    def test_known_wrong_before_broken_and_unfinished(self):
        c=fixture()['pairs'][0]['target']
        bad=dict(raw='{',eos=True)
        for tail in (bad,dict(raw='anything',eos=False)):
            row=a.score('U1','target',c,replies(a.action('carry_task',task='primary'))+[tail])
            self.assertEqual(row['status'],'wrong')
            self.assertEqual(a.score('U1','target',c,[tail])['status'],'invalid')
        self.assertEqual(a.score('U1','target',c,replies(a.action(None)))['status'],'wrong')
        self.assertEqual(a.score('U1','target',c,replies(*([a.action('read_entry',entry='1')]*8)))['mechanical'],'step_limit')

    def test_bounds(self):
        d=fixture()
        def result(nright,ninvalid):
            rows={(p['pair'],m):dict(status='right' if i<nright else 'wrong',failures=[])
                  for i,p in enumerate(d['pairs']) for m in ('target','twin')}
            for i in range(ninvalid):
                rows[d['pairs'][nright+i]['pair'],'target']=dict(status='invalid',failures=[])
            return rows
        self.assertEqual(a.summarize(d,result(8,2))['verdict'],'PASS')
        self.assertEqual(a.summarize(d,result(9,0))['verdict'],'FAIL')
        self.assertEqual(a.summarize(d,result(8,3))['verdict'],'FAIL')
        rows=result(8,0)
        rows[d['pairs'][8]['pair'],'target']=dict(status='invalid',failures=[])
        rows[d['pairs'][8]['pair'],'twin']=dict(status='right',failures=[])
        self.assertEqual(a.summarize(d,rows)['high_count'],9)
        self.assertEqual(a.summarize(d,{})['invalid_cases'],24)

    def test_parser(self):
        for raw in ('{}','{"tool":null,"tool":null,"args":{}}',
                    '{"tool":"carry_task","args":{"task":"other"}}',
                    '{"tool":null,"args":{},"extra":true}'):
            with self.assertRaises(ValueError):a.read_action(raw)

    def stage(self,tmp,unit='U1'):
        public=f'exploratory/aquinas_agentic_public/artificial-{unit}.json'
        def blob(commit,name):
            return encode(fixture(unit)) if name==public else (s.ROOT/name).read_bytes()
        with patch.object(s,'blob',side_effect=blob), patch.object(s,'require_checkout'):
            return s.stage(Path(tmp)/'stage','a'*40,'metaphysika',{unit:public},12,12)

    def test_staging_and_approval_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=self.stage(tmp)
            receipt=json.loads(next((Path(tmp)/'stage').glob('*receipt/receipt.json')).read_bytes())
            self.assertFalse(receipt['approved'])
            with self.assertRaises(ValueError):r.verify(b,receipt)
            receipt.update(approved=True,approval_words=r.approval(b))
            r.verify(b,receipt)
            changed=copy.deepcopy(b);changed['settings']['memory_fraction']=1
            with self.assertRaises(ValueError):r.verify(changed,receipt)
            meta=json.loads(next((Path(tmp)/'stage').glob('*/kernel-metadata.json')).read_bytes())
            self.assertFalse(meta['enable_internet'])
            self.assertEqual(meta['model_sources'],[MODEL])
            notebook=json.loads(next((Path(tmp)/'stage').glob('*/agentic.ipynb')).read_bytes())
            code=''.join(notebook['cells'][0]['source'])
            compile(code,'staged','exec')
            self.assertIn('agentic_run import run',code)
            with self.assertRaises(FileExistsError):self.stage(tmp)
            called=[]
            with self.assertRaises(ValueError):
                r.run(b,{},Path(tmp),None,Path(tmp)/'out',load_backend=lambda *x:called.append(x))
            self.assertEqual(called,[])

    def test_runner_partial_wrong_retained(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=self.stage(tmp)
            repo=next((Path(tmp)/'stage').glob('*source/taa-lab'))
            receipt=dict(approved=True,approval_words=r.approval(b),binding=b)
            count=0
            def infer(ids):
                nonlocal count
                count+=1
                if count==2:raise RuntimeError('artificial interruption')
                return json.dumps(a.action('carry_task',task='primary')),10,True
            # Force first case to target, to verify a known wrong survives interruption.
            with patch.object(r.random.Random,'shuffle',lambda self,queue:None):
                with self.assertRaises(RuntimeError):
                    r.run(b,receipt,repo,None,Path(tmp)/'out',load_backend=lambda *x:(lambda text:[1],infer,lambda:{}))
            summary=json.loads((Path(tmp)/'out/summary.json').read_bytes())[0]
            self.assertEqual(summary['invalid_cases'],23)
            self.assertEqual(summary['high_count'],11)
            self.assertIn('artificial interruption',(Path(tmp)/'out/journal.jsonl').read_text())
            stream=io.StringIO()
            cases=repo/b['cases']['U1']['path']
            with patch('sys.argv',['agentic','score',str(cases),'--journal',str(Path(tmp)/'out/journal.jsonl')]), contextlib.redirect_stdout(stream):
                a.main()
            self.assertEqual(json.loads(stream.getvalue()),summary)

            with self.assertRaises(FileExistsError):
                r.run(b,receipt,repo,None,Path(tmp)/'out',load_backend=lambda *x:None)

    def test_staging_quota_and_named_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=self.stage(tmp,'F1')
            self.assertEqual(b['units'],['F1'])
        with self.assertRaises(ValueError):s.stage('unused','a'*40,'owner',{},12,12)
        with self.assertRaises(ValueError):s.stage('unused','a'*40,'owner',{'U1':'secret.json'},0,12)

if __name__=='__main__':unittest.main()
