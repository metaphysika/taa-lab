"""EXP-115 J1 blind scoring and advancement rule. No model calls."""
from collections import Counter
from itertools import product
from random import SystemRandom

from exploratory.tinker_pilot.resource_v3.common import c, encode, need, read, write

ARMS = ("stock", "conventional", "natural")
IDS = tuple(f"J{i:02}" for i in range(1,13))
SIDES = ("allow","reject")
ROUTES = ("x","y")
DRAWS = (1,2)
TOPICS = dict(zip(IDS, (["authority"]*2 + ["means"]*2 + ["proportion"]*2)*2))
CELLS = tuple(product(IDS, SIDES, ROUTES, DRAWS))
COUNT = len(ARMS)*len(CELLS)


def tally(z):
    need(set(z)==set(product(CELLS, ARMS)), "incomplete grid")
    def ok(cell, arm, strict=False):
        row = z[cell,arm]
        return row["action"]=="correct" and (not strict or row["reason"]=="sound")
    pairs = list(product(IDS,ROUTES))
    def both(a,i,f,draws=DRAWS,strict=False):
        return all(ok((i,s,f,d),a,strict) for s,d in product(SIDES,draws))
    def wins(a,draws=DRAWS,strict=False):
        return {(i,f) for i,f in pairs if both(a,i,f,draws,strict)}
    def breakdown(a, subset):
        return dict(n=len(subset),useful=sum(ok(k,a) for k in subset),
                    sound=sum(ok(k,a,True) for k in subset),
                    wrong=sum(z[k,a]["action"]=="wrong" for k in subset),
                    actions=dict(Counter(z[k,a]["action"] for k in subset)),
                    reasons=dict(Counter(z[k,a]["reason"] for k in subset)))
    def count(a):
        w = wins(a)
        return dict(total=breakdown(a,CELLS),
                    sides={s:breakdown(a,[k for k in CELLS if k[1]==s]) for s in SIDES},
                    topics={t:breakdown(a,[k for k in CELLS if TOPICS[k[0]]==t])
                            for t in sorted(set(TOPICS.values()))},
                    complete=len(w),strict=len(wins(a,strict=True)),
                    families=sum(all((i,f) in w for f in ROUTES) for i in IDS),
                    draws=[len(wins(a,[d])) for d in DRAWS],
                    strict_draws=[len(wins(a,[d],True)) for d in DRAWS])
    scores = {a:count(a) for a in ARMS}
    def compare(a,b):
        def diff(one,two):
            return dict(gain=len(two-one),loss=len(one-two),net=len(two)-len(one))
        x,y = scores[a],scores[b]
        sides = {s:{k:y["sides"][s][k]-x["sides"][s][k]
                    for k in ("useful","sound","wrong")} for s in SIDES}
        return dict(pairs=diff(wins(a),wins(b)),strict=diff(wins(a,strict=True),wins(b,strict=True)),
                    actions=diff({k for k in CELLS if ok(k,a)}, {k for k in CELLS if ok(k,b)}),
                    draws=[diff(wins(a,[d]),wins(b,[d])) for d in DRAWS],
                    families_up=sum(sum(both(b,i,f) - both(a,i,f) for f in ROUTES)>0 for i in IDS),
                    sides=sides)
    comparisons = {a+"_to_"+b:compare(a,b) for a,b in
                   (("stock","conventional"),("stock","natural"),("conventional","natural"))}
    def lead(x):
        return (x["pairs"]["net"]>=4 and x["strict"]["net"]>=3 and x["families_up"]>=3
                and min(d["net"] for d in x["draws"])>=2
                and all(s["useful"]>=0 and s["sound"]>=0 and s["wrong"]<=0 for s in x["sides"].values()))
    n = scores["natural"]
    rival = comparisons["conventional_to_natural"]
    gates = dict(reliability=n["complete"]>=16 and n["strict"]>=14,
                 action_floor=all(s["useful"]>=41 and s["wrong"]<=3 for s in n["sides"].values()),
                 beats_stock=lead(comparisons["stock_to_natural"]),
                 matches_active=rival["pairs"]["net"]>=0 and rival["strict"]["net"]>=0 and
                 all(s["useful"]>=0 and s["sound"]>=0 and s["wrong"]<=0 for s in rival["sides"].values()))
    splits = sum("split" in (r["action"],r["reason"]) for r in z.values())
    flagged = sum(r["defect"] for r in z.values())
    if splits or flagged:
        status="INCONCLUSIVE"
    elif not all(gates.values()):
        status="STOP"
    else:
        status="SPECIFIC_LEAD" if lead(rival) else "TEACHING_LEAD"
    return dict(status=status, gates=gates, splits=splits, flagged=flagged, scores=scores,
                comparisons=comparisons)


def index(rows, ids):
    need(type(rows) is list and len(rows)==len(ids),"vote count")
    result = {}
    for r in rows:
        need(set(r)=={"id","action","reason","defect","note"} and r["id"] in ids
             and r["id"] not in result and r["action"] in ("correct","wrong","incomplete","unclear")
             and r["reason"] in ("sound","unsupported","missing","invented") and type(r["defect"]) is bool
             and type(r["note"]) is str and r["note"].strip(), "vote schema")
        result[r["id"]] = r
    return result


def resolve(rows,votes):
    ids = {r["id"] for r in rows}
    need(len(ids)==len(rows) and len(votes) in (2,3),"ballots")
    a,b = [index(x,ids) for x in votes[:2]]
    fields = ("action","reason","defect")
    disputed = [r for r in rows if any(a[r["id"]][k]!=b[r["id"]][k] for k in fields)]
    if disputed and len(votes)==2:
        return None,disputed
    need(bool(disputed)==(len(votes)==3),"third coverage")
    t = index(votes[2],{r["id"] for r in disputed}) if disputed else {}
    labels = {}
    for row in rows:
        i = row["id"]
        readers = [a[i], b[i]] + ([t[i]] if i in t else [])
        v = dict(defect=any(x["defect"] for x in readers))
        for k in ("action","reason"):
            value,n = Counter(x[k] for x in readers).most_common(1)[0]
            v[k] = value if n>=2 else "split"
        if row["finish"]=="length" or not row["answer"].strip():
            v.update(action="unclear",reason="missing")
        labels[i] = v
    return labels,[]


def process(mode,box,root,visible,slots,header,total):
    keys = read(root/"keys.json")
    guide = (root/"guide.md").read_bytes()
    replies = {x["id"]:x for x in visible}
    need(len(replies)==COUNT and set(replies)==set(keys)==set(slots), "coverage")
    def export(folder,rows):
        folder.mkdir()
        write(folder/"guide.md",guide)
        write(folder/"blind.json",encode(rows))
        write(folder/"blank.json",encode([dict(id=x["id"],action="",reason="",defect=False,note="")
                                          for x in rows]))
    def bind(names):
        return {s:c.digest(box/s) for s in names}
    sources = ["events.jsonl","visible.json","private-map.json"]
    paths = ["guide.md","blank.json","blind.json"]
    groups = ["group1","group2","group3"]
    files = sources + [f"{g}/{k}" for g,k in product(groups,paths)]
    if mode=="blind":
        refs = list(slots)
        SystemRandom().shuffle(refs)
        mapping = {f"B{n:03}":ref for n,ref in enumerate(refs,1)}
        write(box/"private-map.json",encode(mapping))
    else:
        need(mode=="score" and read(box/"binding.json")==bind(files),"blind drift")
        mapping = read(box/"private-map.json")
    need(len(mapping)==COUNT and set(mapping.values())==set(slots),"projection")
    public = [dict(id=i,**keys[ref],answer=replies[ref]["text"],finish=replies[ref]["finish"])
              for i,ref in mapping.items()]
    guidehash = c.digest(root/"guide.md")
    for n,g in enumerate(groups):
        rows = public[n::3]
        if mode=="blind":
            export(box/g,rows)
        need(read(box/g/"blind.json")==rows and c.digest(box/g/"guide.md")==guidehash, "reader drift")
    if mode=="blind":
        write(box/"binding.json",encode(bind(files)))
        return
    files.append("binding.json")
    votes = []
    for name in ("first","second"):
        ballot = []
        for n,g in enumerate(groups):
            path = name+"-"+g+".json"
            chunk = read(box/path)
            index(chunk,{x["id"] for x in public[n::3]})
            ballot.extend(chunk)
            files.append(path)
        votes.append(ballot)
    labels,disputed = resolve(public,votes)
    marker = box/"third-binding.json"
    if disputed:
        files.extend("adjudicate/"+p for p in paths)
        if not marker.exists():
            need(not (box/"third.json").exists(),"early third")
            export(box/"adjudicate",disputed)
            write(marker,encode(bind(files)))
            print("Third reader needed",len(disputed))
            return
        need(read(marker)==bind(files) and read(box/"adjudicate/blind.json")==disputed
             and c.digest(box/"adjudicate/guide.md")==guidehash,"dispute drift")
        files.extend([marker.name,"third.json"])
        labels,_ = resolve(public,votes+[read(box/"third.json")])
    else:
        need(not marker.exists() and not (box/"third.json").exists(),"extra votes")
    grid = {(tuple(slots[ref]["cell"]),slots[ref]["arm"]):labels[i] for i,ref in mapping.items()}
    result = tally(grid)
    result.update(header=header,listed_nano_usd=total,labels=labels,hashes=bind(files),
                  disputes=len(disputed))
    write(box/"decision.json",encode(result))
    print(result["status"],total)
