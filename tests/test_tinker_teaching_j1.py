"""Offline J1 fixtures. No private input or SDK initialization."""
import tempfile
import unittest
from itertools import product
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import teaching as j, teach_score as s


class Teaching(unittest.TestCase):
    def setUp(self):
        self.jobs = [dict(ref=f"T{n:03}",arm=a,seed=j.SEED+n//3,input_ids=[4])
                     for n,a in enumerate(s.ARMS*96)]
        self.grid = {(cell,a):dict(action="correct",reason="sound",defect=False)
                     for cell,a in product(s.CELLS,s.ARMS)}
        self.rows = [dict(id=x["ref"],text="public",finish="stop") for x in self.jobs]

    def test_prices_and_limits(self):
        self.assertLess(288*(1800*300+8000*1000),j.CAP)
        self.assertEqual(j.validate(self.jobs),288*8000300)
        for val in (-1,8001,False,3.5):
            with self.assertRaises(ValueError):
                j.price(self.jobs[0],val)
        with patch.object(j,"CAP",1), self.assertRaises(ValueError):
            j.validate(self.jobs)
        self.jobs[1]["arm"]=s.ARMS[0]
        with self.assertRaises(ValueError):
            j.validate(self.jobs)

    def test_full_audit_and_tampering(self):
        def send(job):
            return NS(result=lambda timeout:NS(sequences=[NS(tokens=[3,4],stop_reason="stop")]))
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)/"attempt"
            j.attempt(box,{},lambda event:j.collect(self.jobs,event,send,lambda ids:"public"))
            self.assertEqual(j.audit(box,{},self.jobs),(self.rows,288*2300))
            with self.assertRaises(FileExistsError):
                j.attempt(box,{},None)
            with (box/"events.jsonl").open("ab") as f:
                f.write(b"{}\n")
            with self.assertRaises(ValueError):
                j.audit(box,{},self.jobs)

    def test_stop_no_resend(self):
        history=[]
        def error(job):
            raise RuntimeError()
        with self.assertRaises(RuntimeError):
            j.collect(self.jobs,history.append,error,None)
        self.assertEqual(history,[dict(event="reserve",id="T000",bound=8000300)])

    def test_leads_and_stop(self):
        def status():
            return s.tally(self.grid)["status"]
        self.assertEqual(status(),"STOP")
        for i in s.IDS[:4]:
            self.grid[(i,"allow","x",1),"stock"]["action"]="incomplete"
        self.assertEqual(status(),"STOP")  # no improvement on the second draw
        for i in s.IDS[:4]:
            self.grid[(i,"allow","x",2),"stock"]["action"]="incomplete"
        self.assertEqual(status(),"TEACHING_LEAD")
        for i,d in product(s.IDS[:4],s.DRAWS):
            self.grid[(i,"allow","x",d),"conventional"]["action"]="incomplete"
        self.assertEqual(status(),"SPECIFIC_LEAD")
        self.grid[s.CELLS[-1],"natural"]["action"]="wrong"
        self.assertEqual(status(),"STOP")
        self.grid[s.CELLS[-1],"natural"]["reason"]="split"
        self.assertEqual(status(),"INCONCLUSIVE")
        self.grid.pop((s.CELLS[0],"stock"))
        with self.assertRaises(ValueError):
            status()

    def test_blinding_and_adjudication(self):
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)
            slots={x["ref"]:dict(cell=cell,arm=a)
                   for x,(cell,a) in zip(self.jobs,product(s.CELLS,s.ARMS))}
            j.write(box/"guide.md",b"guide")
            j.write(box/"events.jsonl",b"events")
            j.write(box/"visible.json",j.encode(self.rows))
            j.write(box/"keys.json",j.encode({k:dict(request="request",minimum="act",reason="why")
                                              for k in slots}))
            args=(box,box,self.rows,slots,{},0)
            s.process("blind",*args)
            for g in ("group1","group2","group3"):
                public=j.read(box/g/"blind.json")
                self.assertEqual(set(public[0]),set("id request minimum reason answer finish".split()))
                ballot=j.read(box/g/"blank.json")
                self.assertEqual(len(ballot),96)
                for r in ballot:
                    r.update(action="correct",reason="sound",note="Flag carrier")
                j.write(box/("first-"+g+".json"),j.encode(ballot))
                if g=="group1":
                    ballot[0]["action"]="incomplete"
                    ballot[1]["defect"]=True
                j.write(box/("second-"+g+".json"),j.encode(ballot))
            s.process("score",*args)
            third=j.read(box/"adjudicate/blank.json")
            self.assertEqual(len(third),2)
            for r in third:
                r.update(action="wrong",reason="sound",note="bad")
            j.write(box/"third.json",j.encode(third))
            s.process("score",*args)
            d=j.read(box/"decision.json")
            self.assertEqual((d["status"],d["splits"],d["flagged"]),("INCONCLUSIVE",1,1))

    def test_blank_and_invalid(self):
        rows=[dict(id="i",answer="",finish="length")]
        vote=[dict(id="i",action="correct",reason="sound",defect=False,note="note")]
        labels,_=s.resolve(rows,[vote,vote])
        self.assertEqual(labels["i"]["action"],"unclear")
        for bad in ([],vote+vote,[dict(vote[0],defect="false")]):
            with self.assertRaises(ValueError):
                s.resolve(rows,[vote,bad])


if __name__=="__main__":
    unittest.main()
