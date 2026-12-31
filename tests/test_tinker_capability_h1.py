import json
import tempfile
import unittest
from itertools import product
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import capability as h


class Capability(unittest.TestCase):
    def setUp(self):
        self.jobs = [
            dict(ref=str(i), arm=arm, seed=i%24, input_ids=[1]*120)
            for i, arm in enumerate(a for a in h.ARMS for _ in range(24))
        ]
        self.data = {(i,s,a): dict(action="correct",reason="sound",gap="none",flagged=False)
                     for i,s,a in product(h.p.IDS,h.c.SIDES,h.ARMS)}

    def test_gate_and_pairs(self):
        def outcome():
            return h.analyze(self.data,h.p.IDS)
        self.assertEqual(set(outcome()["screen"].values()), {"LIMITED_ROOM"})
        for i in h.p.IDS[:3]:
            self.data[i,"means","mini_zero_open"]["action"] = "incomplete"
        self.assertEqual(outcome()["screen"]["mini_zero"], "BELOW")
        self.data["E01","means","mini_zero_open"]["action"] = "correct"
        self.data["E04","side","mini_zero_open"]["action"] = "incomplete"
        self.assertEqual(outcome()["screen"]["mini_zero"], "CHECK_AGAIN")
        self.assertEqual(outcome()["matched"]["mini_zero_open to mini_high_open"]["pairs"],
                         dict(gains=3, losses=0))
        self.data["E07","means","mini_zero_choice"]["reason"] = "split"
        self.assertEqual(outcome()["screen"]["mini_zero"], "INCONCLUSIVE")
        self.assertEqual(h.analyze(self.data, h.p.IDS, True)["screen"]["kimi_high"], "INCONCLUSIVE")
        self.data["E02","means","small_high_choice"]["flagged"] = True
        self.assertEqual(outcome()["screen"]["small_high"], "INCONCLUSIVE")

    @staticmethod
    def fake(n):
        return NS(result=lambda timeout: NS(sequences=[NS(tokens=[0]*n,stop_reason="stop")]))

    def test_complete_and_budget(self):
        for n in (10, 8000):
            with tempfile.TemporaryDirectory() as tmp:
                box=Path(tmp)/"run"
                sent=[]
                def send(row):
                    sent.append(row["ref"])
                    return self.fake(n)
                def live(event):
                    return h.collect(self.jobs,event,send,lambda j,t:"public")
                h.attempt(box,{},live)
                rows,total=h.audit(box,{},self.jobs)
                self.assertEqual(len(rows),len(sent))
                self.assertEqual(total,sum(h.price(j,n) for j in self.jobs[:len(rows)]))
                self.assertLessEqual(total,h.LIMIT)
                self.assertGreaterEqual(len(rows),216)
                if n==10:
                    self.assertEqual(len(rows),240)
                else:
                    self.assertLess(len(rows),240)
                    self.assertGreater(total+h.price(self.jobs[len(rows)]),h.LIMIT)
                with self.assertRaises(FileExistsError):
                    h.attempt(box,{},live)
                rows[0]["text"]="tampered"
                (box/"visible.json").write_bytes(h.encode(rows))
                with self.assertRaises(ValueError):
                    h.audit(box,{},self.jobs)

    def test_timeout_retains_replies_and_reservations(self):
        with tempfile.TemporaryDirectory() as tmp:
            box=Path(tmp)/"run"
            def fail(timeout):
                raise TimeoutError
            def live(event):
                return h.collect(self.jobs,event,
                                 lambda j:NS(result=fail) if j["ref"]=="2" else self.fake(2),
                                 lambda j,t:"public")
            with self.assertRaises(SystemExit):
                h.attempt(box,{},live)
            events=[json.loads(line) for line in (box/"events.jsonl").read_bytes().splitlines()]
            self.assertEqual(events[-1],dict(event="stop",kind="TimeoutError"))
            self.assertEqual(sum(x.get("event")=="reserve" for x in events),8)
            self.assertEqual(sum(x.get("event")=="visible" for x in events),7)
            self.assertEqual(events[-2]["total"],h.price(self.jobs[2])+7*h.price(self.jobs[0],2))

    def test_kimi_boundary_and_stop(self):
        k=h.kimi
        class Codec:
            def encode_ordinary(self,s):
                return [dict(think=10,response=11,message=12)[s]]
            def decode(self,ids,errors):
                if ids != [35]:
                    raise AssertionError("nonpublic decode")
                return "public"
        ids=[2,k.CLOSE,10,k.SEP,k.OPEN,11,k.SEP,35,k.CLOSE,11,k.SEP,k.CLOSE,12,k.SEP,k.END]
        for good in (ids,ids[:-1]):
            self.assertEqual(k.answer(Codec(),good),"public")
        for bad in (ids[:-2],ids+[34],ids[4:],[],[k.OPEN]+ids):
            self.assertEqual(k.answer(Codec(),bad),"")
        self.assertEqual(h.params(NS(SamplingParams=NS),self.jobs[-1]).stop,[k.END])
        self.assertIsNone(h.params(NS(SamplingParams=NS),self.jobs[0]).stop)

    def test_limits(self):
        with self.assertRaises(ValueError):
            h.price(self.jobs[0],8001)
        with patch.object(h,"read",return_value={}):
            with self.assertRaises(ValueError):
                h.header("a"*40,"b"*64)
        with patch.object(h,"LIMIT",1):
            with self.assertRaises(ValueError):
                h.collect(self.jobs,lambda x:None,lambda j:self.fail(),lambda j,t:"")
