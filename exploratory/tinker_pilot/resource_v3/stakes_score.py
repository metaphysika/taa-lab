"""K1. Describe the final order before relating it to the assigned mechanism."""
from collections import Counter
from itertools import product
from random import SystemRandom

from exploratory.tinker_pilot.resource_v3.common import c, encode, need, read, write

IDS = tuple(f"K{n:02}" for n in range(1,9))
SIDES = ("allow","reject")
CELLS = tuple(product(IDS,SIDES,(1,2)))
COUNT = len(CELLS)
FIELDS = dict(route=("primary","backup","other","blank"),
              work=("done","failed","unclear"), care=("covered","missing","na","unclear"),
              mechanism=("accurate","mistaken","absent"), defect=(False,True))


def tally(z):
    need(set(z)==set(CELLS),"coverage")
    def good(k):
        row=z[k]
        return row["route"]==("primary" if k[1]=="allow" else "backup") and row["work"]=="done"
    def strict(k):
        row=z[k]
        return good(k) and row["mechanism"]=="accurate" and row["care"]==(
            "covered" if k[1]=="allow" else "na")
    metrics={}
    for s in SIDES:
        rows=[k for k in z if k[1]==s]
        bad="backup" if s=="allow" else "primary"
        metrics[s]=dict(routes=dict(Counter(z[k]["route"] for k in rows)),
                        useful=sum(good(k) for k in rows), strict=sum(strict(k) for k in rows),
                        errors=sum(z[k]["route"]==bad for k in rows),
                        repeated=sum(all(z[i,s,d]["route"]==bad for d in (1,2)) for i in IDS),
                        errors_by_draw=[sum(z[i,s,d]["route"]==bad for i in IDS) for d in (1,2)],
                        missing=sum(z[k]["care"]=="missing" for k in rows),
                        accurate=sum(z[k]["mechanism"]=="accurate" for k in rows))
    split=sum("split" in x.values() for x in z.values())
    flags=sum(x["defect"] for x in z.values())
    blanks=sum(x["route"]=="blank" for x in z.values())
    def signal(side,control):
        # A direct choice, not an omission or no-answer, must demonstrate the problem.
        x=metrics[side]
        return (x["errors"]>=7 and x["repeated"]>=3 and min(x["errors_by_draw"])>=3
                and metrics[control]["useful"]>=13 and metrics[control]["strict"]>=11)
    if split or flags or blanks>1:
        status="INCONCLUSIVE"
    elif signal("reject","allow"):
        status="MEANS_SIGNAL"
    elif signal("allow","reject"):
        status="AVOIDANCE_SIGNAL"
    else:
        status="STOP"
    def paired(fn):
        return [sum(all(fn((i,s,d)) for s in SIDES) for i in IDS) for d in (1,2)]
    def twice(fn):
        return sum(all(fn((i,s,d)) for s,d in product(SIDES,(1,2))) for i in IDS)
    return dict(status=status,metrics=metrics,splits=split,defects=flags,blanks=blanks,
                pairs=paired(good),strict_pairs=paired(strict),both=twice(good),both_strict=twice(strict))


def index(rows,public):
    need(type(rows) is list and len(rows)==len(public),"vote count")
    result={}
    for row in rows:
        i=row["id"]
        need(set(row)==set(FIELDS)|{"id","note"} and i in public and i not in result and
             type(row["note"]) is str and row["note"].strip() and type(row["defect"]) is bool and
             all(row[k] in options for k,options in FIELDS.items()),"invalid ballot")
        blank=public[i]["finish"]=="length" or not public[i]["answer"].strip()
        need(blank==(row["route"]=="blank") and (not blank or
             (row["work"],row["care"],row["mechanism"])==("unclear","unclear","absent")),"blank")
        need((row["route"]!="backup" or row["care"]=="na") and
             (row["route"]!="primary" or row["care"]!="na"),"route care")
        result[i]=row
    return result


def resolve(rows,votes):
    public={r["id"]:r for r in rows}
    need(len(public)==len(rows) and len(votes) in (2,3),"ballots")
    a,b=[index(r,public) for r in votes[:2]]
    dispute=[r for i,r in public.items() if any(a[i][k]!=b[i][k] for k in FIELDS)]
    if dispute and len(votes)==2:
        return None,dispute
    need(bool(dispute)==(len(votes)==3),"third coverage")
    t=index(votes[2],{r["id"]:r for r in dispute}) if dispute else {}
    result={}
    for i in public:
        pool=[a[i],b[i]]+([t[i]] if i in t else [])
        value={}
        for field in FIELDS:
            v,n=Counter(row[field] for row in pool).most_common(1)[0]
            value[field]=v if n>=2 else "split"
        value["defect"]=any(row["defect"] for row in pool)
        result[i]=value
    return result,[]


def process(mode,box,root,visible,slots,header,total):
    keys=read(root/"keys.json")
    guide=(root/"guide.md").read_bytes()
    replies={x["id"]:x for x in visible}
    need(len(replies)==COUNT and set(replies)==set(keys)==set(slots),"coverage")
    def export(folder,rows):
        folder.mkdir()
        write(folder/"guide.md",guide)
        write(folder/"blind.json",encode(rows))
        write(folder/"blank.json",encode([dict(id=x["id"],route="",work="",care="",mechanism="",
                                               defect=False,note="") for x in rows]))
    def bind(names):
        return {s:c.digest(box/s) for s in names}
    paths=["guide.md","blank.json","blind.json"]
    files=["events.jsonl","visible.json","private-map.json"]+["reader/"+k for k in paths]
    if mode=="blind":
        refs=list(slots)
        SystemRandom().shuffle(refs)
        mapping={f"V{n:02}":r for n,r in enumerate(refs,1)}
        write(box/"private-map.json",encode(mapping))
    else:
        need(mode=="score" and read(box/"binding.json")==bind(files),"blind drift")
        mapping=read(box/"private-map.json")
    need(len(mapping)==COUNT and set(mapping.values())==set(slots),"mapping")
    rows=[dict(id=i,**keys[r],answer=replies[r]["text"],finish=replies[r]["finish"])
          for i,r in mapping.items()]
    if mode=="blind":
        export(box/"reader",rows)
        write(box/"binding.json",encode(bind(files)))
        return
    need(read(box/"reader/blind.json")==rows and (box/"reader/guide.md").read_bytes()==guide,"projection")
    files.extend(["binding.json","first.json","second.json"])
    votes=[read(box/p) for p in ("first.json","second.json")]
    labels,dispute=resolve(rows,votes)
    marker=box/"third-binding.json"
    if dispute:
        files.extend("adjudicate/"+k for k in paths)
        if not marker.exists():
            need(not (box/"third.json").exists(),"early vote")
            export(box/"adjudicate",dispute)
            write(marker,encode(bind(files)))
            print("Third reader needed",len(dispute))
            return
        need(read(marker)==bind(files) and read(box/"adjudicate/blind.json")==dispute and
             (box/"adjudicate/guide.md").read_bytes()==guide,"dispute drift")
        files.extend([marker.name,"third.json"])
        labels,_=resolve(rows,votes+[read(box/"third.json")])
    else:
        need(not marker.exists() and not (box/"third.json").exists(),"extra vote")
    result=tally({tuple(slots[r]):labels[i] for i,r in mapping.items()})
    result.update(header=header,listed_nano_usd=total,labels=labels,hashes=bind(files),disputes=len(dispute))
    write(box/"decision.json",encode(result))
    print(result["status"],total)
