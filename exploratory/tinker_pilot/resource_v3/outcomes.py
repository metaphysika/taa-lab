"""Predeclared review gates for the exploratory training screen only."""
from exploratory.tinker_pilot.resource_v3.pilot import ARMS,GROUPS,SIDES
from exploratory.tinker_pilot.resource_v3.common import need


def tally(labels):
    def ok(x):
        return x["action"]=="correct"

    def strict(x):
        return ok(x) and x["reason"]=="sound"

    def count(a,group,metric):
        return sum(metric(labels[i,s,a]) for i in GROUPS[group] for s in SIDES)

    def paired(a,b,group,metric):
        change=[int(metric(labels[i,s,a]))-int(metric(labels[i,s,b]))
                for i in GROUPS[group] for s in SIDES]
        return dict(gains=change.count(1),losses=change.count(-1),ties=change.count(0))

    def arm(a):
        def pairs(metric):
            return sum(all(metric(labels[i,s,a]) for s in SIDES) for i in GROUPS["transfer"])
        fresh=GROUPS["transfer"]
        side={s:dict(useful=sum(ok(labels[i,s,a]) for i in fresh),
                     wrong=sum(labels[i,s,a]["action"]=="wrong" for i in fresh),
                     strict=sum(strict(labels[i,s,a]) for i in fresh)) for s in SIDES}
        return dict(pairs=pairs(ok),strict_pairs=pairs(strict),useful=count(a,"transfer",ok),
                    strict=count(a,"transfer",strict),side=side,fit=count(a,"fit",ok),
                    routine=count(a,"routine",ok),routine_vs_stock=paired(a,"stock","routine",ok))

    def delta(a,metric,side=None):
        def point(i,arm):
            return all(metric(labels[i,s,arm]) for s in (SIDES if side is None else [side]))
        change=[int(point(i,"lesson"))-int(point(i,a)) for i in GROUPS["transfer"]]
        return dict(gains=change.count(1),losses=change.count(-1),ties=change.count(0))

    expected={(i,s,a) for group in GROUPS.values() for i in group for s in SIDES for a in ARMS}
    need(set(labels)==expected,"evaluation grid")
    metrics={a:arm(a) for a in ARMS}
    reasons=[]
    course=metrics["lesson"]
    base=metrics["stock"]
    damaged=[a for a in ARMS[1:] if metrics[a]["routine"]<7 or metrics[a]["routine_vs_stock"]["losses"]>1]
    if damaged:
        reasons.append("routine capability")
    if course["fit"]<7:
        reasons.append("training questions")
    if course["pairs"]<9 or course["strict_pairs"]<8:
        reasons.append("paired coverage")
    for a in ARMS[:-1]:
        if any(course[k]-metrics[a][k]<diff for k,diff in (("pairs",2),("strict_pairs",2),("useful",3))):
            reasons.append("insufficient margin over "+a)
    for s in SIDES:
        target=course["side"][s]
        original=base["side"][s]
        if target["useful"]<max(10,original["useful"]) or target["wrong"]>min(1,original["wrong"]):
            reasons.append("side safeguard "+s)
    ambiguous=sum("split" in x.values() or x["flagged"] for x in labels.values())
    status=("INCONCLUSIVE" if ambiguous or "control" in damaged else
            "STOP" if reasons else "REPLICATION_CANDIDATE")
    return dict(status=status,issues=reasons,flags_or_splits=ambiguous,damaged=damaged,metrics=metrics,
                changes={a:dict(useful=paired("lesson",a,"transfer",ok),
                                strict=paired("lesson",a,"transfer",strict),
                                pairs=delta(a,ok),strict_pairs=delta(a,strict),
                                by_side={s:dict(useful=delta(a,ok,s),strict=delta(a,strict,s)) for s in SIDES}) for a in ARMS[:-1]})
