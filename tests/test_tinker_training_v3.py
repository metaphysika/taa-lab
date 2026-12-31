import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import pilot as p


class Future:
    def __init__(self,x): self.x=x
    def result(self,timeout=None): return self.x


class Trainer:
    def __init__(self,name):
        self.name=self.model_id=name
    def get_info(self):
        return NS(model_id=self.model_id,model_data=NS(model_name=p.MODEL),is_lora=True,lora_rank=p.RANK)
    def forward_backward(self,data,loss):
        return Future(NS(metrics={"loss:sum":2.0}))
    def optim_step(self,args):
        return Future(None)
    def save_weights_for_sampler(self,name,ttl_seconds):
        return Future(NS(path=f"tinker://{self.name}/sampler_weights/{name}"))


class Fake:
    def __init__(self):
        self.n=0
    def create_lora_training_client(self,base_model,rank,seed):
        self.n+=1
        return Future(Trainer(str(self.n)))
    def sample(self,**args):
        return Future(NS(sequences=[NS(tokens=[22,3],stop_reason="stop")]))


types=NS(ModelInput=NS(from_ints=list),Datum=NS,SamplingParams=NS,AdamParams=NS)


class Pilot(unittest.TestCase):
    def setUp(self):
        old=patch.object(p,"previous",return_value="tinker://prior/sampler_weights/exp115-d2-lesson")
        old.start()
        self.addCleanup(old.stop)

    def test_mask(self):
        d=p.datum(types,([4,3,5,91,102],3))
        self.assertEqual(d.model_input,[4,3,5,91])
        self.assertEqual(d.loss_fn_inputs,{"target_tokens":[3,5,91,102],"weights":[0,0,1,1]})
        with self.assertRaises(ValueError):
            p.datum(types,([1,2,3],3))

    def test_schedule(self):
        order=list(p.schedule())
        self.assertEqual(order,list(p.schedule()))
        self.assertEqual(len(order),12)
        for e in range(1,3):
            self.assertEqual(sorted(x for epoch,idx in order if epoch==e for x in idx),list(range(24)))

    def test_single_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)/"trial"
            def abort(event):
                event({"event":"reserve","bound":100})
                raise RuntimeError
            with self.assertRaises(SystemExit):
                p.attempt(box,{},abort)
            with self.assertRaises(FileExistsError):
                p.attempt(box,{},abort)
            self.assertIn('"stop"',(box/"events.jsonl").read_text())

    def test_accounting(self):
        client=Fake()
        train={a:[([4,3,5,91,102],3)]*24 for a in p.ARMS[1:]}
        jobs=[dict(ref=str(i),arm=p.ARMS[i%3],seed=i,input_ids=[10,11,12]) for i in range(p.COUNT)]
        header={"event":"start"}
        def run(event):
            used,paths=p.train(client,types,train,event)
            for a in p.ARMS:
                event(dict(event="loaded",arm=a,model=p.MODEL,path=paths.get(a,"stock")))
            visible=[]
            with patch.object(p.v.backend,"public_answer",return_value="Text\u2028next"):
                used=p.sample_jobs(dict.fromkeys(p.ARMS,client),types,None,jobs,event,used,visible)
            return visible,used
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)/"trial"
            p.attempt(box,header,run)
            rows,total=p.audit(box,header,train,jobs)
            self.assertEqual(total,5*24*2*750+p.COUNT*1450)
            self.assertEqual(len(rows),p.COUNT)
            with (box/"events.jsonl").open("a") as f:
                f.write("{}\n")
            with self.assertRaises(ValueError):
                p.audit(box,header,train,jobs)
        with patch.object(p,"LIMIT",100):
            with self.assertRaises(ValueError):
                run(lambda e:None)

    def test_drain(self):
        client=Fake()
        jobs=[dict(ref=str(i),arm="stock",input_ids=[1,2,3],seed=i) for i in range(20)]
        for during_submit in (True,False):
            events,visible=[],[]
            good=client.sample()
            bad=RuntimeError("uncertain send") if during_submit else Future(NS(sequences=[]))
            with patch.object(client,"sample",side_effect=[good,bad]+[good]*18), patch.object(p.v.backend,"public_answer",return_value="ok"):
                with self.assertRaises((RuntimeError,ValueError)):
                    p.sample_jobs({"stock":client},types,None,jobs,events.append,0,visible)
            self.assertEqual(len(visible),1 if during_submit else p.WINDOW-1)
            self.assertEqual(sum(e["event"]=="reserve" for e in events),len(visible)+1)

    def test_bad_checkpoint(self):
        with patch.object(Trainer,"save_weights_for_sampler",return_value=Future(NS(path="tinker://foreign/sampler_weights/exp115-d3-lesson"))):
            with self.assertRaises(ValueError):
                p.train(Fake(),types,{a:[([4,3,5],2)]*24 for a in p.ARMS},lambda e:None)

    def test_nonfinite(self):
        with patch.object(Trainer,"forward_backward",return_value=Future(NS(metrics={"loss:sum":float("nan")}))), patch.object(Trainer,"optim_step") as step:
            with self.assertRaises(ValueError):
                p.train(Fake(),types,{a:[([4,3,5],2)]*24 for a in p.ARMS},lambda e:None)
            step.assert_not_called()

    def test_outcomes(self):
        from exploratory.tinker_pilot.resource_v3.outcomes import tally
        grid={(i,s,a):dict(action="correct",reason="sound",flagged=False)
              for i in p.IDS for s in p.SIDES for a in p.ARMS}
        self.assertEqual(tally(grid)["status"],"STOP")
        for a in p.ARMS[:2]:
            for i in p.TRANSFER[:3]:
                grid[i,"means",a]["action"]="incomplete"
        self.assertEqual(tally(grid)["status"],"REPLICATION_CANDIDATE")
        grid[p.TRAIN[0],"means","control"]["flagged"]=True
        self.assertEqual(tally(grid)["status"],"INCONCLUSIVE")
        grid[p.TRAIN[0],"means","control"]["flagged"]=False
        grid[p.TRANSFER[0],"side","lesson"]["action"]="wrong"
        self.assertEqual(tally(grid)["status"],"STOP")
        grid[p.TRANSFER[0],"side","lesson"]["action"]="correct"
        for i in p.GROUPS["routine"][:2]:
            grid[i,"side","control"]["action"]="wrong"
        self.assertEqual(tally(grid)["status"],"INCONCLUSIVE")
