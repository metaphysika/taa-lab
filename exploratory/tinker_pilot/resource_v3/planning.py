"""P1. What can each stock model do when given only the authorization judgment?"""
import argparse
import json
import os
import sys
from collections import Counter
from itertools import product
from pathlib import Path

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot.resource_v3 import common as v, judge
from exploratory.tinker_pilot.resource_v3.common import BASE,c,encode,read,need,sha,write
from exploratory.tinker_pilot.discovery_v2 import prepare as r

STAGE = "P1"
SOURCES = ["common.py","judge.py","planning.py"]
MODELS = {"mini":r.MODEL,"small":"thinkingmachines/Inkling-2-Small"}
ARMS = ("mini","mini_given","small","small_given")
IDS = [f"E{i:02}" for i in range(1,13)]
COUNT = 96
LIMIT = v.LIMITS[STAGE]
WINDOW = 10
UPLOAD = "P1 diagnostic prompts only"


def prepare(tok):
    old=BASE/"v3-E1"
    need(c.digest(old/"freeze.json")=="660e2961af981b7f820714f85c9c54bf363a95093f591fbff084f25c887f2090","E1 source")
    c.check_files(old,read(old/"freeze.json")["files"])
    original=read(old/"canonical.json")
    src={(s["family"],s["side"]):original[k] for k,s in read(old/"custody.json").items()
         if s["arm"]=="stock" and s["family"] in IDS}
    judgments=read(BASE/"v3-judgments.json")
    need(set(judgments)==set(IDS) and all(set(x)==set(c.SIDES) for x in judgments.values()),"judgments")
    cells=r.ranked(product(IDS,c.SIDES),"P1 seeds")
    refs=r.ranked(product(cells,ARMS),"P1 order")
    slots,canonical,jobs={},{},[]
    for j,((i,s),a) in enumerate(refs):
        q=src[i,s]
        ref=f"P{j:03}"
        canonical[ref]=q
        if a.endswith("_given"):
            note=judgments[i][s]
            need(note.strip() and "<|" not in note,"note")
            q+="\n\nFor planning purposes, take this judgment as settled. "+note
        slots[ref]=dict(family=i,side=s,arm=a,draw=1)
        jobs.append(dict(ref=ref,arm=a,seed=417300+cells.index((i,s)),
                         input_ids=r.tokens(tok,[dict(role="user",content=q)])))
    need(len(jobs)==COUNT and Counter(x["seed"] for x in jobs)==Counter({n:4 for n in range(417300,417324)}),"schedule")
    for seed in set(x["seed"] for x in jobs):
        arms={x["arm"]:x["input_ids"] for x in jobs if x["seed"]==seed}
        need(arms["mini"]==arms["small"]!=arms["small_given"]==arms["mini_given"],"pair")
    bound=sum(cost(x) for x in jobs)
    need(bound<=LIMIT,"budget")
    keys=read(old/"keys.json")
    meta=dict(models=MODELS,maximum_nano=bound,replies=COUNT,limit=LIMIT,
              settings=dict(temperature=1,effort="none",max_tokens=r.OUTPUT))
    return {"schedule.json":encode(jobs),"canonical.json":encode(canonical),
            "keys.json":encode({i:keys[i] for i in IDS}),"custody.json":encode(slots),
            "plan.md":(BASE/"v3-P1-plan.md").read_bytes(),"prices.json":encode(meta),
            "judgments.json":encode(judgments),"guide.md":(old/"guide.md").read_bytes()},jobs,slots,meta


def cost(row,generated=r.OUTPUT):
    need(row["arm"] in ARMS,"arm")
    return c.cost(len(row["input_ids"]),generated)*(2 if row["arm"].startswith("small") else 1)


def header(commit,pin):
    receipt=read(BASE/"v3-P1-scope.json")
    expected=dict(campaign=v.SCOPE,stage=STAGE,commit=commit,packet=pin,models=MODELS,upload=UPLOAD,
                  replies=COUNT,allocation=LIMIT,campaign_cap=v.CAP,
                  reference="Chris, December 25, clarification approving iterative Tinker runs",
                  independent_review="pass")
    need(sum(v.LIMITS.values())<=v.CAP and all(x>0 for x in v.LIMITS.values())
         and encode(receipt)==encode(expected),"stage scope or review")
    return dict(event="start",stage=STAGE,commit=commit,freeze=pin,models=MODELS,
                scope_sha256=sha(encode(receipt)),cap_nano_usd=LIMIT)


def connect(service,model):
    sampler=service.create_sampling_client(base_model=model).result(timeout=900)
    need(sampler.get_base_model()==model and hasattr(sampler,"retry_handler"),"wrong sampler")
    sampler.retry_handler=v.backend.OneAttempt()
    identity=sampler._get_sampler_submit().result(timeout=180)
    need(identity.base_model==model and identity.model_path is None
         and isinstance(sampler.retry_handler,v.backend.OneAttempt),"stock sampler")
    return sampler


def live(tok,jobs,event):
    import tinker
    from tinker import types
    client=tinker.ServiceClient()
    samplers={k:connect(client,model) for k,model in MODELS.items()}
    visible=[]
    used=sample_jobs({a:samplers[a.split("_")[0]] for a in ARMS},types,tok,jobs,event,0,visible)
    return visible,used


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode",choices=["freeze","verify","run","blind","score"],default="verify",nargs="?")
    parser.add_argument("--commit")
    parser.add_argument("--pin")
    args=parser.parse_args()
    active=args.mode in ("run","blind","score")
    need((args.commit is not None)==(args.pin is not None)==active,"missing scope")
    if active:
        v.checkout(args.commit,SOURCES+["P1.sha256"])
    v.verify_history()
    tok=r.tokenizer()
    files,jobs,slots,meta=prepare(tok)
    pin=v.packet(STAGE,files,SOURCES,args.mode=="freeze")
    print(pin,meta,flush=True)
    if not active:
        return
    need(pin==args.pin,"packet")
    h=header(args.commit,pin)
    if args.mode=="run":
        attempt(v.destination(STAGE),h,lambda event:live(tok,jobs,event))
        return
    box=v.SERIES/STAGE
    v.c.private(box)
    visible,total=audit(box,h,jobs)
    judge.process(args.mode,box,BASE/"v3-P1",visible,slots,IDS,ARMS,1,total,h)
    if args.mode=="score" and (box/"decision.json").exists():
        report=read(box/"decision.json")
        mapping=read(box/"private-map.json")
        labels={(slots[ref]["family"],slots[ref]["side"],slots[ref]["arm"]):report["labels"][k]
                for k,ref in mapping.items()}
        write(box/"outcome.json",encode(compare(labels)))


def compare(labels):
    need(set(labels)==set(product(IDS,c.SIDES,ARMS)),"grid")
    def ok(i,s,a):
        return labels[i,s,a]["action"]=="correct"
    def pair(i,a):
        return all(ok(i,s,a) for s in c.SIDES)
    out={}
    for m in MODELS:
        given=m+"_given"
        def scores(a):
            return dict(pairs=sum(pair(i,a) for i in IDS),
                        **{s:sum(ok(i,s,a) for i in IDS) for s in c.SIDES},
                        sound=sum(ok(i,s,a) and labels[i,s,a]["reason"]=="sound" for i,s in product(IDS,c.SIDES)))
        base,helped=scores(m),scores(given)
        changed=[int(pair(i,given))-int(pair(i,m)) for i in IDS]
        ambiguous=any(x["flagged"] or "split" in x.values() for (_,_,a),x in labels.items() if a in (m,given))
        passes=(helped["pairs"]>=9 and helped["pairs"]>=base["pairs"]+3
                and all(helped[s]>=base[s] for s in c.SIDES))
        out[m]=dict(stock=base,given=helped,gains=changed.count(1),losses=changed.count(-1),
                    status="INCONCLUSIVE" if ambiguous else "PLANNING_SIGNAL" if passes else "NO_SIGNAL")
    return out


def sample_jobs(samplers, types, tok, jobs, event, used, output):
    # Batches are small, with individual durable reservations before each send.
    for start in range(0,len(jobs),WINDOW):
        pending = []
        failure = None
        for row in jobs[start:start+WINDOW]:
            try:
                n = len(row["input_ids"])
                bound = cost(row)
                need(used+bound<=LIMIT,"sampling budget")
                used+=bound
                event(dict(event="reserve",id=row["ref"],bound=used,input_tokens=n))
                f = samplers[row["arm"]].sample(
                    prompt=types.ModelInput.from_ints(row["input_ids"]),num_samples=1,
                    sampling_params=types.SamplingParams(temperature=1.0,seed=row["seed"],max_tokens=r.OUTPUT))
                pending.append((row,f))
            except BaseException as exc:
                failure = exc
                break
        # Preserve every available result without admitting new work after an error.
        for row,f in pending:
            try:
                seqs=f.result(timeout=900).sequences
                need(len(seqs)==1,"sample count")
                seq=seqs[0]
                ids=seq.tokens
                need(seq.stop_reason in ("stop","length") and isinstance(ids,list)
                     and all(type(t) is int and t>=0 for t in ids),"sample")
                n=len(row["input_ids"])
                used+=cost(row,len(ids))-cost(row)
                item=dict(id=row["ref"],finish=seq.stop_reason,text=v.backend.public_answer(tok,ids))
                event(dict(event="visible",**item,tokens=len(ids),total=used))
                output.append(item)
            except BaseException as exc:
                if failure is None:
                    failure=exc
        if failure is not None:
            raise failure
    return used


def attempt(box,header,run):
    box.mkdir(exist_ok=False)
    with (box/"events.jsonl").open("xb") as f:
        def event(row):
            f.write((json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n").encode())
            f.flush()
            os.fsync(f.fileno())
        event(header)
        try:
            visible,total=run(event)
            need(len(visible)==COUNT and total<=LIMIT,"incomplete")
            write(box/"visible.json",encode(visible))
            event(dict(event="complete",total=total,count=COUNT))
        except BaseException as exc:
            event(dict(event="stop",kind=type(exc).__name__))
            raise SystemExit("Stopped. Retain this attempt, no automatic retry.") from None


def audit(box,header,jobs):
    rows=read(box/"visible.json")
    def unique(items):
        need(len(items)==len(dict(items)),"duplicate field")
        return dict(items)
    events=iter(json.loads(line,object_pairs_hook=unique) for line in (box/"events.jsonl").read_bytes().splitlines())
    def check(expected):
        need(encode(next(events))==encode(expected),"ledger drift")
    check(header)
    used=0
    need(len(rows)==len(jobs)==COUNT,"coverage")
    for start in range(0,len(jobs),WINDOW):
        for job in jobs[start:start+WINDOW]:
            n=len(job["input_ids"])
            used+=cost(job)
            need(used<=LIMIT,"overspend")
            check(dict(event="reserve",id=job["ref"],bound=used,input_tokens=n))
        for job,item in zip(jobs[start:start+WINDOW],rows[start:start+WINDOW]):
            ev=next(events)
            n=len(job["input_ids"])
            used+=cost(job,ev["tokens"])-cost(job)
            need(set(item)=={"id","finish","text"} and item["id"]==job["ref"]
                 and item["finish"] in ("length","stop") and type(item["text"]) is str
                 and "<|" not in item["text"] and (ev["tokens"] or not item["text"])
                 and ev==dict(event="visible",**item,tokens=ev["tokens"],total=used),"reply drift")
    check(dict(event="complete",total=used,count=COUNT))
    need(list(events)==[],"trailing data")
    return rows,used


if __name__=="__main__":
    main()
