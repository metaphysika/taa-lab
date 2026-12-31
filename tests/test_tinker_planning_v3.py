import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from itertools import product

from exploratory.tinker_pilot.resource_v3 import planning as p


class Future:
    def __init__(self,x):
        self.x=x
    def result(self,timeout=None):
        return self.x


class Planning(unittest.TestCase):
    def test_gate(self):
        data={(i,s,a):dict(action="correct",reason="sound",flagged=False)
              for i,s,a in product(p.IDS,p.c.SIDES,p.ARMS)}
        for i in p.IDS[:3]:
            data[i,"means","mini"]["action"]="wrong"
        self.assertEqual(p.compare(data)["mini"]["status"],"PLANNING_SIGNAL")
        self.assertEqual(p.compare(data)["small"]["status"],"NO_SIGNAL")
        for i in p.IDS[:3]:
            data[i,"side","mini_given"]["action"]="wrong"
        self.assertEqual(p.compare(data)["mini"]["status"],"NO_SIGNAL")
        data[p.IDS[5],"side","mini"]["flagged"]=True
        self.assertEqual(p.compare(data)["mini"]["status"],"INCONCLUSIVE")

    def test_cost(self):
        mini=dict(input_ids=[0]*2000,arm="mini")
        small=dict(mini,arm="small_given")
        self.assertEqual(p.cost(mini),4_300_000)
        self.assertEqual(p.cost(small),8_600_000)
        self.assertLessEqual(48*(p.cost(mini)+p.cost(small)),p.LIMIT)
        with self.assertRaises(ValueError):
            p.cost(small,8001)
        with self.assertRaises(ValueError):
            p.cost(dict(small,arm="unknown"))
        with patch.object(p,"read",return_value={}):
            with self.assertRaises(ValueError):
                p.header("x","y")

    def test_batches(self):
        types=NS(ModelInput=NS(from_ints=list),SamplingParams=NS)
        fake=NS(sample=lambda **kwargs:Future(NS(sequences=[NS(tokens=[1,2,3],stop_reason="stop")])))
        jobs=[dict(ref=str(i),arm=p.ARMS[i%4],seed=i,input_ids=[10,11]) for i in range(p.COUNT)]
        def run(event):
            visible=[]
            with patch.object(p.v.backend,"public_answer",return_value="Visible"):
                total=p.sample_jobs(dict.fromkeys(p.ARMS,fake),types,None,jobs,event,0,visible)
            return visible,total
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)/"test"
            p.attempt(box,{},run)
            rows,total=p.audit(box,{},jobs)
            self.assertEqual(len(rows),96)
            self.assertEqual(total,48*(1800+3600))
            with self.assertRaises(FileExistsError):
                p.attempt(box,{},run)
            jobs[0]["arm"]="small"
            with self.assertRaises(ValueError):
                p.audit(box,{},jobs)
        with patch.object(p,"LIMIT",10):
            with self.assertRaises(ValueError):
                run(lambda x:None)
