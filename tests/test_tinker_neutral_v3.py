import unittest
from itertools import product
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import neutral as g


class Neutral(unittest.TestCase):
    def setUp(self):
        self.d = {(i,s,k,a):dict(action="correct",reason="sound",gap="none",flagged=False)
                  for i,s,k,a in product(g.IDS,g.c.SIDES,g.DRAWS,g.ARMS)}

    def miss(self, i, arm=0, side="means", draw=1):
        self.d[g.IDS[i],side,draw,g.ARMS[arm]]["action"] = "incomplete"

    def test_both_draws_and_strict(self):
        for i in range(6):
            self.miss(i)
        for i in range(3):
            self.miss(i,1,draw=2)
        self.d[g.IDS[3],"side",1,g.ARMS[1]]["reason"]="unsupported"
        out=g.compare(self.d)
        self.assertEqual(out["plain"]["pairs"],6)
        self.assertEqual(out["checklist"]["pairs"],9)
        self.assertEqual(out["checklist"]["strict_pairs"],8)
        self.assertEqual(out["status"],"NO_SIGNAL")  # strict side loss
        self.d[g.IDS[4],"side",1,g.ARMS[0]]["reason"]="unsupported"
        self.assertEqual(g.compare(self.d)["status"],"CHECKLIST_SIGNAL")
        self.miss(5,1)
        self.assertEqual(g.compare(self.d)["status"],"NO_SIGNAL")

    def test_ambiguity_and_headroom(self):
        self.assertEqual(g.compare(self.d)["status"],"LOW_HEADROOM")
        key=next(iter(self.d))
        self.d[key]["flagged"]=True
        self.assertEqual(g.compare(self.d)["status"],"INCONCLUSIVE")
        self.d[key].update(flagged=False,gap="split")
        self.assertEqual(g.compare(self.d)["status"],"INCONCLUSIVE")
        del self.d[key]
        with self.assertRaises(ValueError):
            g.compare(self.d)

    def test_safeguards(self):
        for i in range(5):
            self.miss(i)
        self.assertEqual(g.compare(self.d)["status"],"CHECKLIST_SIGNAL")
        self.d[g.IDS[0],"means",1,g.ARMS[1]]["action"]="wrong"
        self.assertEqual(g.compare(self.d)["status"],"NO_SIGNAL")
        self.assertLessEqual(96*g.p.cost(dict(arm="mini",input_ids=[0]*2000)),g.LIMIT)
        self.assertLessEqual(sum(g.v.LIMITS.values()),g.v.CAP)
        with patch.object(g.v,"read",return_value={}):
            with self.assertRaises(ValueError):
                g.v.header("G1","x","y",96,g.UPLOAD)

    def test_schedule(self):
        cases=[dict(id=i,common=i,means="one",side="two",ask="task",reject="yes",
                    proceed="no",injustice="why",justification="because") for i in g.IDS]
        with patch.object(g,"read",return_value=cases), \
                patch.object(g.Path,"read_bytes",return_value=g.CHECK.encode()), \
                patch.object(g.r,"tokens",side_effect=lambda tok,m:list(m[0]["content"].encode())):
            files,jobs,slots,meta=g.prepare(None)
            self.assertEqual(len(jobs),96)
            for seed in range(417400,417448):
                a,b=sorted((x for x in jobs if x["seed"]==seed),key=lambda x:x["arm"])
                self.assertEqual(bytes(a["input_ids"])+b"\n\n"+g.CHECK.encode(),bytes(b["input_ids"]))
                self.assertEqual(slots[a["ref"]]["family"],slots[b["ref"]]["family"])
            cases[0]["side"]=cases[0]["means"]
            with self.assertRaises(ValueError):
                g.prepare(None)
