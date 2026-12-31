import unittest
from itertools import product
from unittest.mock import patch

from exploratory.tinker_pilot.resource_v3 import common as v, diagnose as d, judge as j


class Diagnostic(unittest.TestCase):
    def test_allocations(self):
        self.assertLessEqual(sum(v.LIMITS.values()),5_000_000_000)
        self.assertEqual(v.LIMITS["D1"],v.c.LIMIT)
        self.assertEqual(v.c.cost(2000)*40,172000000)
        with self.assertRaises(ValueError):
            v.c.cost(1,8001)
        with patch.object(v,"read",return_value={}):
            with self.assertRaises(ValueError):
                v.header("D1","x","y",40,d.UPLOAD)

    def test_grid(self):
        slots,labels={},{}
        for f,s,n,a in product(d.IDS,v.c.SIDES,[1,2],d.ARMS):
            i=len(slots)
            slots[i]=dict(family=f,side=s,draw=n,arm=a)
            labels[i]=dict(action="correct",reason="sound",gap="none")
        def state():
            return j.tally(slots,labels,d.IDS,d.ARMS,2)["status"]
        self.assertEqual(state(),"LOW_HEADROOM")
        for k in (0,2):
            labels[k].update(action="incomplete",reason="invented",gap="dependent")
        self.assertEqual(state(),"MIXED_OR_FLAT")
        labels[8].update(action="incomplete",reason="invented",gap="bypass")
        self.assertEqual(state(),"RESOURCE_SIGNAL")
        labels[0]["flagged"]=True
        self.assertEqual(state(),"INCONCLUSIVE")
        labels[0]["flagged"]=False
        labels[5]["action"]="wrong"
        self.assertEqual(state(),"REGRESSION")
        labels[5]["action"]="split"
        self.assertEqual(state(),"INCONCLUSIVE")
        slots.pop(5)
        with self.assertRaises(ValueError):
            state()

    def test_vote(self):
        public=[dict(id="R",request="task",answer="answer",finish="stop",minimum="m",reason="why")]
        a=dict(id="R",action="correct",reason="sound",gap="none",note="ok")
        b=dict(a,action="incomplete",gap="unassigned")
        self.assertEqual(j.adjudicate(public,[[a],[b]])[1],public)
        labels,_=j.adjudicate(public,[[a],[b],[dict(b,action="wrong")]])
        self.assertEqual(labels["R"]["action"],"split")
        self.assertEqual(labels["R"]["gap"],"unassigned")
        labels,_=j.adjudicate(public,[[a],[dict(a,note=" FLAG case")]])
        self.assertTrue(labels["R"]["flagged"])
        labels,_=j.adjudicate(public,[[a],[dict(a,note="Flags lead first.")]])
        self.assertFalse(labels["R"]["flagged"])
        labels,_=j.adjudicate(public,[[a],[b],[dict(b,note="flag case")]])
        self.assertTrue(labels["R"]["flagged"])
        with self.assertRaises(ValueError):
            j.adjudicate(public,[[a],[a],[a]])
        public[0]["finish"]="length"
        self.assertEqual(j.adjudicate(public,[[a],[a]])[0]["R"]["action"],"unclear")
        stop=dict(a,action="unclear",reason="unsupported",gap="dependent")
        for third,expected in [("other","split"),("bypass","bypass")]:
            labels,_=j.adjudicate(public,[[stop],[dict(stop,gap="bypass")],[dict(stop,gap=third)]])
            self.assertEqual(labels["R"]["gap"],expected)
            self.assertEqual(labels["R"]["reason"],"unsupported")
