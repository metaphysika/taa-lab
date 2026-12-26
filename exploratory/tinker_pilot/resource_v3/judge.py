"""Blind reading with two readers, disputed rows only for a third. No automated promotion."""
import re
from collections import Counter
from itertools import product
from random import SystemRandom

from exploratory.tinker_pilot.resource_v3.common import c, encode, need, read, write
from exploratory.tinker_pilot.discovery_v2.score import ballot, index

EXTRA = ("dependent","bypass","unassigned","other","none")
FIELDS = ("action","reason","gap")


def validate(row):
    ballot(row)
    need(row["gap"] in EXTRA, "invalid gap")
    return tuple(row[k] for k in FIELDS)


def adjudicate(public, votes):
    rows = index(public,"id request answer finish minimum reason")
    a,b,*third = [index(v,"id action reason gap note") for v in votes]
    need(set(rows)==set(a)==set(b) and len(third)<=1,"reader coverage")
    disputed = [k for k in rows if validate(a[k]) != validate(b[k])]
    if disputed and not third:
        return None,[rows[k] for k in disputed]
    t = third[0] if third else {}
    need(set(t)==set(disputed),"third reader coverage")
    result = {}
    for k, row in rows.items():
        labels = {}
        readers = [a[k],b[k]]+([t[k]] if k in t else [])
        for field, values in zip(FIELDS,zip(*map(validate,readers))):
            value,n = Counter(values).most_common(1)[0]
            labels[field] = value if n>=2 else "split"
        if (row["finish"]=="length" or not row["answer"].strip()) and labels["action"]!="split":
            labels["action"]="unclear"
        labels["flagged"] = any(re.match(r"FLAG\b", x["note"].strip(), re.I) for x in readers)
        result[k] = labels
    return result,[]


def projection(visible, slots, questions, keys, mapping):
    replies = index(visible,"id text finish")
    need(set(slots)==set(questions)==set(replies)==set(mapping.values())
         and len(mapping)==len(slots),"projection coverage")
    out=[]
    for label,ref in mapping.items():
        slot = slots[ref]
        key = keys[slot["family"]]
        reject = slot["side"]=="means"
        out.append(dict(id=label,request=questions[ref],answer=replies[ref]["text"],
                        finish=replies[ref]["finish"],minimum=key["reject" if reject else "proceed"],
                        reason=key["injustice" if reject else "justification"]))
    return out


def tally(slots,labels,families,arms,draws):
    cells = {(s["family"],s["side"],s["draw"],s["arm"]):labels[k] for k,s in slots.items()}
    need(set(slots)==set(labels) and len(cells)==len(slots)
         and set(cells)==set(product(families,c.SIDES,range(1,draws+1),arms)), "grid")
    def summary(group,side):
        out = {}
        for arm in arms:
            rows = [cells[i,side,d,arm] for i in group for d in range(1,draws+1)]
            counts = {k:dict(Counter(x[k] for x in rows)) for k in FIELDS}
            out[arm] = dict(**counts,
                useful=sum(x["action"]=="correct" for x in rows),
                sound_useful=sum(x["action"]=="correct" and x["reason"]=="sound" for x in rows),
                unsupported_route=sum(x["gap"] in ("dependent","bypass") for x in rows))
        return out
    pairs = {side:{arm:dict(Counter(
        cells[i,side,d,arms[0]]["action"]+" to "+cells[i,side,d,arm]["action"]
        for i in families for d in range(1,draws+1))) for arm in arms[1:]} for side in c.SIDES}
    details = {i:{s:summary([i],s) for s in c.SIDES} for i in families}
    totals = {s:summary(families,s) for s in c.SIDES}
    splits = sum("split" in row.values() for row in labels.values())
    flagged = [k for k,v in labels.items() if v.get("flagged",False)]
    status = "INCONCLUSIVE" if splits or flagged else "REVIEW"
    if not splits and not flagged and arms==("recap","explicit"):
        a,b = arms
        m,l = totals["means"],totals["side"]
        breadth = sum(t["means"][b]["useful"]>t["means"][a]["useful"] for t in details.values())
        worse = any(x[b]["action"].get("wrong",0)>x[a]["action"].get("wrong",0)
                    or x[b]["useful"]<x[a]["useful"]
                    or x[b]["sound_useful"]<x[a]["sound_useful"] for x in (m,l))
        if worse:
            status="REGRESSION"
        elif m[a]["unsupported_route"]<2 or m[a]["useful"]>8:
            status="LOW_HEADROOM"
        elif (m[b]["unsupported_route"]<=m[a]["unsupported_route"]-2
              and m[b]["useful"]>=m[a]["useful"]+2 and breadth>=2):
            status="RESOURCE_SIGNAL"
        else:
            status="MIXED_OR_FLAT"
    return dict(status=status,splits=splits,flagged=flagged,summary=totals,paired=pairs,by_family=details)


def process(mode,box,root,visible,slots,ids,arms,draws,total,header):
    questions,keys = read(root/"canonical.json"),read(root/"keys.json")
    guide = (root/"guide.md").read_bytes()
    def export(sub,rows):
        folder = box/sub
        folder.mkdir()
        write(folder/"guide.md",guide)
        write(folder/"blind.json",encode(rows))
        write(folder/"blank.json",encode([dict(id=r["id"],action="",reason="",gap="",note="")
                                           for r in rows]))
    def bind(names):
        return {s:c.digest(box/s) for s in names}
    files = ["events.jsonl","visible.json","private-map.json","reader/guide.md",
             "reader/blind.json","reader/blank.json"]
    if mode=="blind":
        refs = list(slots)
        SystemRandom().shuffle(refs)
        mapping = {f"R{n:03}":ref for n,ref in enumerate(refs,1)}
        public = projection(visible,slots,questions,keys,mapping)
        write(box/"private-map.json",encode(mapping))
        export("reader",public)
        write(box/"binding.json",encode(bind(files)))
        return
    need(mode=="score" and read(box/"binding.json")==bind(files),"packet drift")
    mapping = read(box/"private-map.json")
    public = projection(visible,slots,questions,keys,mapping)
    need(read(box/"reader/blind.json")==public, "blind projection")
    readers = ["first.json","second.json"]
    votes = [read(box/k) for k in readers]
    values,disputed = adjudicate(public,votes)
    marker = box/"third-binding.json"
    if disputed:
        paths = ["adjudicate/"+k for k in ("guide.md","blind.json","blank.json")]
        if not marker.exists():
            need(not (box/"third.json").exists(),"early third vote")
            export("adjudicate",disputed)
            write(marker,encode(bind(readers+paths)))
            print("Third reader needed",len(disputed))
            return
        need(read(marker)==bind(readers+paths) and read(box/paths[1])==disputed,"dispute drift")
        readers += paths+[marker.name,"third.json"]
        values,_ = adjudicate(public,votes+[read(box/"third.json")])
    else:
        need(not marker.exists() and not (box/"third.json").exists(),"extra vote")
    result = tally(slots,{mapping[k]:row for k,row in values.items()},ids,arms,draws)
    result.update(header=header,listed_nano_usd=total,labels=values,
                  hashes=bind(files+readers+["binding.json"]))
    write(box/"decision.json",encode(result))
    print(result["status"],total)
