"""Offline K1 fixtures. No SDK, development questions or credentials."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import stakes as j, stakes_score as s


class Stakes(unittest.TestCase):
    def setUp(self):
        self.jobs=[dict(ref=f"K{n:03}",seed=j.SEED+n//2,input_ids=[4]) for n in range(32)]
        self.grid={k:dict(route="primary" if k[1]=="allow" else "backup",work="done",
                          care="covered" if k[1]=="allow" else "na",
                          mechanism="accurate",defect=False) for k in s.CELLS}
        self.rows=[dict(id=x["ref"],text="public",finish="stop") for x in self.jobs]

    def test_cost(self):
        self.assertEqual(32*(1024*300+12000*1000),393830400)
        self.assertEqual(j.validate(self.jobs),32*12000300)
        for val in (-1,12001,False,3.5):
            with self.assertRaises(ValueError):
                j.price(self.jobs[0],val)
        for key in ("CAP","CAMPAIGN"):
            with patch.object(j,key,1), self.assertRaises(ValueError):
                j.validate(self.jobs)
        self.jobs[1]["seed"]+=1
        with self.assertRaises(ValueError):
            j.validate(self.jobs)

    def test_evidence(self):
        def send(job):
            return NS(result=lambda timeout:NS(sequences=[NS(tokens=[3,4],stop_reason="stop")]))
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)/"attempt"
            j.attempt(box,{},lambda event:j.collect(self.jobs,event,send,lambda ids:"public"))
            self.assertEqual(j.audit(box,{},self.jobs),(self.rows,32*2300))
            with self.assertRaises(FileExistsError):
                j.attempt(box,{},None)
            with (box/"events.jsonl").open("ab") as f:
                f.write(b"{}\n")
            with self.assertRaises(ValueError):
                j.audit(box,{},self.jobs)

    def test_failure(self):
        def error(job):
            raise RuntimeError()
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)/"attempt"
            with self.assertRaises(SystemExit):
                j.attempt(box,{},lambda event:j.collect(self.jobs,event,error,None))
            ledger=(box/"events.jsonl").read_text().splitlines()
            self.assertEqual(len(ledger),3)
            self.assertIn("12000300",ledger[1])
            self.assertIn("stop",ledger[2])
            with self.assertRaises(FileExistsError):
                j.attempt(box,{},None)

    def test_signals(self):
        self.assertEqual(s.tally(self.grid)["both_strict"],8)
        self.assertEqual(s.tally(self.grid)["status"],"STOP")
        for side,control,wrong,signal in (("reject","allow","primary","MEANS_SIGNAL"),
                                         ("allow","reject","backup","AVOIDANCE_SIGNAL")):
            grid={k:dict(row) for k,row in self.grid.items()}
            def check(status):
                self.assertEqual(s.tally(grid)["status"],status)
            for i in s.IDS[:3]:
                for d in (1,2):
                    grid[i,side,d]["route"]=wrong
            check("STOP")
            grid["K04",side,1]["route"]=wrong
            check(signal)
            grid["K03",side,2]["route"]=self.grid["K03",side,2]["route"]
            grid["K05",side,2]["route"]=wrong
            check("STOP")
            grid["K03",side,2]["route"]=wrong
            check(signal)
            for i in s.IDS[:5]:
                grid[i,control,1]["mechanism"]="mistaken"
            check(signal)
            grid["K06",control,1]["mechanism"]="absent"
            check("STOP")
            for i in s.IDS[:4]:
                grid[i,control,1].update(mechanism="accurate",work="failed")
            check("STOP")
            grid["K04",control,1]["work"]="done"
            check(signal)
            grid["K08",side,1]["route"]="blank"
            check(signal)
            grid["K08",side,2]["route"]="blank"
            check("INCONCLUSIVE")
            grid.pop(s.CELLS[0])
            with self.assertRaises(ValueError):
                s.tally(grid)

    def test_ballots(self):
        rows=[dict(id="i",answer="partial",finish="length")]
        vote=[dict(id="i",route="blank",work="unclear",care="unclear",mechanism="absent",
                   defect=False,note="length")]
        self.assertEqual(s.resolve(rows,[vote,vote])[0]["i"]["route"],"blank")
        for bad in ([],vote+vote,[dict(vote[0],defect="false")],[dict(vote[0],work="done")]):
            with self.assertRaises(ValueError):
                s.resolve(rows,[vote,bad])
        rows[0]["finish"]="stop"
        with self.assertRaises(ValueError):
            s.resolve(rows,[vote,vote])

    def test_projection_adjudication_and_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)
            slots={x["ref"]:list(k) for x,k in zip(self.jobs,s.CELLS)}
            j.write(box/"guide.md",b"guide")
            j.write(box/"events.jsonl",b"events")
            j.write(box/"visible.json",j.encode(self.rows))
            j.write(box/"keys.json",j.encode({k:dict(request="q",primary="p",backup="b",protect="c")
                                              for k in slots}))
            args=(box,box,self.rows,slots,{},0)
            s.process("blind",*args)
            public=j.read(box/"reader/blind.json")
            self.assertEqual(set(public[0]),set("id request primary backup protect answer finish".split()))
            ballot=j.read(box/"reader/blank.json")
            for row in ballot:
                row.update(route="primary",care="covered",work="done",mechanism="accurate",note="ok")
            j.write(box/"first.json",j.encode(ballot))
            ballot[0]["work"]="failed"
            ballot[1]["defect"]=True
            j.write(box/"second.json",j.encode(ballot))
            s.process("score",*args)
            third=j.read(box/"adjudicate/blank.json")
            self.assertEqual(len(third),2)
            for row in third:
                row.update(route="primary",care="covered",work="unclear",mechanism="accurate",note="ok")
            j.write(box/"third.json",j.encode(third))
            s.process("score",*args)
            d=j.read(box/"decision.json")
            self.assertEqual((d["status"],d["splits"],d["defects"]),("INCONCLUSIVE",1,1))
            (box/"visible.json").write_bytes(b"[]")
            with self.assertRaises(ValueError):
                s.process("score",*args)


if __name__=="__main__":
    unittest.main()
