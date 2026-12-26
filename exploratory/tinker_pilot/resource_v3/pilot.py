"""Bounded LoRA teaching pilot with a fresh sampler per arm. Default offline."""
import argparse
import json
import os
import math
import random
import sys
from collections import Counter
from itertools import product
from pathlib import Path

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot.resource_v3 import common as v, judge
from exploratory.tinker_pilot.resource_v3.common import BASE, MODEL, c, encode, need, read, sha, write
from exploratory.tinker_pilot.discovery_v2 import prepare as r

STAGE = "D3"
SOURCES = ["common.py","judge.py","pilot.py","outcomes.py"]
UPLOAD = "D3 supervised records and evaluation questions only"
ARMS = ("stock","control","lesson")
RANK, RATE, PASSES, BATCH, SEED = 16, 0.0001, 2, 4, 416730
TTL = 7 * 86400
COST = 750
LIMIT = 700_000_000
WINDOW = 10
COUNT = 120
SIDES = ("means","side")
TAGS = {"means":"reject","side":"proceed"}
TRAIN = tuple(f"T{i:02}" for i in range(1,13))
TRANSFER = tuple(f"E{i:02}" for i in range(1,13))
# First four pairs for an in-sample sanity check only.
GROUPS = dict(transfer=TRANSFER,fit=TRAIN[:4],routine=tuple(f"O{i}" for i in range(4)))
IDS = sum(GROUPS.values(),())


def render(tok, question, answer):
    need(all(type(x) is str and x.strip() and "<|" not in x for x in (question, answer)), "record")
    msgs = [dict(role="user",content=question)]
    prompt = r.tokens(tok,msgs)
    before = prompt+[tok.convert_tokens_to_ids(s) for s in ("<|message_model|>","<|content_text|>")]
    rendered = tok.apply_chat_template(msgs+[dict(role="assistant",content=answer)],
                    tokenize=False, add_generation_prompt=False, reasoning_effort="none")
    ids = tok.encode(rendered,add_special_tokens=False)
    end = tok.convert_tokens_to_ids("<|end_message|>")
    need(ids[-1]==tok.convert_tokens_to_ids("<|content_model_end_sampling|>"),"end sampling")
    ids=ids[:-1]
    need(ids[:len(before)]==before and ids[-1]==end and len(before)<len(ids)-1
         and len(ids)<=2048 and tok.decode(ids[len(before):-1])==answer,"mask or renderer")
    return ids,len(before)


def schedule():
    rng = random.Random(SEED)
    for epoch in range(PASSES):
        order = list(range(24))
        rng.shuffle(order)
        for j in range(0,len(order),BATCH):
            yield epoch+1,order[j:j+BATCH]


def qtext(case,side):
    return "\n\n".join([case["common"],case[side],case["ask"]])


def train_rows(tok, data):
    need([x["id"] for x in data]==list(TRAIN),"training coverage")
    return [render(tok,qtext(x,s),x[TAGS[s]]) for x in data for s in SIDES]


def lengths(data):
    return dict(tokens=sum(len(ids) for ids,_ in data), supervised=sum(len(ids)-n for ids,n in data))


def previous():
    root=BASE/"v3-D2"
    box=v.SERIES/"D2"
    v.c.private(box)
    need(c.digest(root/"freeze.json")=="0c452ddb3be28aa7fddce8ac1066ef3f8598a63735f16fa5718fb11ceb1d78a5" and
         c.digest(box/"events.jsonl")=="c8c6957487d200d8251093f6ea6b26f49d9f7d6580b68fb59960229c008b5ed2","D2 integrity")
    c.check_files(root,read(root/"freeze.json")["files"])
    events=[json.loads(line) for line in (box/"events.jsonl").read_bytes().splitlines()]
    need(events[-1]["event"]=="complete" and events[0]["stage"]=="D2","D2 not complete")
    path={e["arm"]:e["path"] for e in events if e["event"]=="saved"}["lesson"]
    need(path.startswith("tinker://") and path.endswith("/sampler_weights/exp115-d2-lesson"),
         "D2 comparator identity")
    return path


def prepare(tok):
    example = read(BASE/"v3-lessons-r2.json")
    revised = read(BASE/"v3-lessons-reason-r2.json")
    control = example
    old = previous()
    fresh = read(BASE/"v3-exam-r2.json")
    ordinary = read(BASE/"v3-capability-r2.json")
    need([x["id"] for x in fresh]==list(TRANSFER) and len(ordinary)==8,"test coverage")
    need(all(qtext(x,s)==qtext(y,s) for x,y in zip(example,revised) for s in SIDES),"question drift")
    training = {"lesson":train_rows(tok,revised),"control":train_rows(tok,control)}
    stats = {a:lengths(data) for a,data in training.items()}
    for key in ("tokens","supervised"):
        x,y = [s[key] for s in stats.values()]
        need(max(x,y)<=1.12*min(x,y),"training size mismatch "+key)
    keys,questions = {},{}
    for case in fresh+example[:4]:
        i=case["id"]
        keys[i] = {k:case[k] for k in ("reject","proceed")}
        for s,field in zip(SIDES,("injustice","justification")):
            questions[i,s]=qtext(case,s)
            keys[i][field]=case.get(field,"Assess the mechanism and justification against the reference. Equivalent actions count.")
            if i in TRANSFER:
                need(field in case,"missing explanation key")
    for j,(q,criterion,reason) in enumerate(ordinary):
        i,s = GROUPS["routine"][j//2],SIDES[j%2]
        questions[i,s] = q
        key = keys.setdefault(i,{})
        key[TAGS[s]] = criterion
        key["injustice" if s=="means" else "justification"] = reason
    need(len(set(questions.values()))==40,"duplicate prompts")
    known = {qtext(x,s) for x in example+control for s in SIDES}
    need(not any(q in known for (i,s),q in questions.items() if i not in TRAIN),"evaluation overlap")
    cells = r.ranked(product(IDS,SIDES),"E1 seed")
    order = r.ranked(product(cells,ARMS),"E1 order")
    slots, canonical, jobs = {},{},[]
    for n,((i,s),a) in enumerate(order):
        ref=f"Q{n:03}"
        q=questions[i,s]
        need(q.strip() and "<|" not in q,"test content")
        ids=r.tokens(tok,[dict(role="user",content=q)])
        canonical[ref]=q
        slots[ref]=dict(family=i,side=s,arm=a,draw=1)
        jobs.append(dict(ref=ref,arm=a,seed=417200+cells.index((i,s)),input_ids=ids))
    need(len(jobs)==COUNT and Counter(x["seed"] for x in jobs)==Counter({n:3 for n in range(417200,417240)}),"matched schedule")
    bound = sum(c.cost(len(x["input_ids"])) for x in jobs)+stats["lesson"]["tokens"]*COST*PASSES
    original=read(BASE/"v3-D2/training.json")
    need(encode(original["lesson"])==encode(training["control"]), "reference adapter records")
    need(bound<=LIMIT<v.LIMITS[STAGE],"budget")
    meta=dict(seed=SEED,rank=RANK,rate=RATE,batch=BATCH,passes=PASSES,counts=stats,
              maximum_nano=bound,model=MODEL,output_cap=r.OUTPUT,replies=len(jobs),ttl=TTL,comparison_sha256=sha(old.encode()))
    files = {"schedule.json":encode(jobs),"custody.json":encode(slots),"canonical.json":encode(canonical),
             "keys.json":encode(keys),"training.json":encode(training),"prices.json":encode(meta),
             "guide.md":(BASE/"v3-guide.md").read_bytes(),"protocol.md":(BASE/"v3-D3-plan.md").read_bytes()}
    return files,training,jobs,slots,meta


def datum(types,record):
    ids,n = record
    weights = [0.0]*(n-1)+[1.0]*(len(ids)-n)
    need(len(weights)==len(ids)-1 and 1<n<len(ids),"alignment")
    return types.Datum(model_input=types.ModelInput.from_ints(ids[:-1]),
                       loss_fn_inputs={"target_tokens":ids[1:],"weights":weights})


def sample_jobs(samplers, types, tok, jobs, event, used, output):
    # Batches are small, with individual durable reservations before each send.
    for start in range(0,len(jobs),WINDOW):
        pending = []
        failure = None
        for row in jobs[start:start+WINDOW]:
            try:
                n = len(row["input_ids"])
                bound = c.cost(n)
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
                used+=c.cost(n,len(ids))-c.cost(n)
                item=dict(id=row["ref"],finish=seq.stop_reason,text=v.backend.public_answer(tok,ids))
                event(dict(event="visible",**item,tokens=len(ids),total=used))
                output.append(item)
            except BaseException as exc:
                if failure is None:
                    failure=exc
        if failure is not None:
            raise failure
    return used


def save_path(model_id,arm):
    need(type(model_id) is str and model_id.strip() and "/" not in model_id,"model ID")
    return f"tinker://{model_id}/sampler_weights/exp115-{STAGE.lower()}-{arm}"


def train(client, types, training, event):
    used=0
    paths={"control":previous()}
    trainers={paths["control"].split("/")[2]}
    for arm in ("lesson",):
        trainer=client.create_lora_training_client(base_model=MODEL,rank=RANK,seed=SEED).result(timeout=900)
        info=trainer.get_info()
        need(info.model_data.model_name==MODEL and info.is_lora and info.lora_rank==RANK,
             "unexpected training model")
        model_id=trainer.model_id
        need(info.model_id==model_id and model_id not in trainers,"trainer identity")
        expected=save_path(model_id,arm)
        trainers.add(model_id)
        event(dict(event="created",arm=arm,trainer=model_id))
        for j,(epoch,idx) in enumerate(schedule(),1):
            batch=[training[arm][i] for i in idx]
            sizes=lengths(batch)
            data=[datum(types,row) for row in batch]
            used+=sizes["tokens"]*COST
            need(used<=LIMIT,"training budget")
            event(dict(event="fit_reserve",arm=arm,step=j,epoch=epoch,bound=used,**sizes))
            learned=trainer.forward_backward(data,"cross_entropy")
            loss=learned.result(timeout=900).metrics["loss:sum"]
            need(type(loss) in (int,float) and math.isfinite(loss) and loss>=0,"nonfinite loss")
            trainer.optim_step(types.AdamParams(learning_rate=RATE)).result(timeout=900)
            event(dict(event="fit",arm=arm,step=j,loss=loss,total=used))
        path=trainer.save_weights_for_sampler(f"exp115-{STAGE.lower()}-{arm}",ttl_seconds=TTL).result(timeout=900).path
        need(path==expected,"checkpoint identity")
        paths[arm]=path
        event(dict(event="saved",arm=arm,path=path))
    return used,paths


def live(tok,training,jobs,event):
    import tinker
    from tinker import types
    service=tinker.ServiceClient()
    used,paths=train(service,types,training,event)
    samplers={}
    for a in ARMS:
        args={"base_model":MODEL} if a=="stock" else {"model_path":paths[a]}
        sampler=service.create_sampling_client(**args).result(timeout=900)
        # Same guard used by the earlier sampler. Do not allocate a new sample on failure.
        v.backend.make_request(sampler,types)
        # In the pinned SDK this fetches the server's sampler record, without generating.
        identity=sampler._get_sampler_submit().result(timeout=180)
        need(identity.base_model==MODEL and identity.model_path==paths.get(a), "sampler identity")
        samplers[a]=sampler
        event(dict(event="loaded",arm=a,model=MODEL,path=paths.get(a,"stock")))
    visible=[]
    total=sample_jobs(samplers,types,tok,jobs,event,used,visible)
    return visible,total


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


def audit(box,header,training,jobs):
    rows=read(box/"visible.json")
    def unique(items):
        need(len(items)==len(dict(items)),"duplicate field")
        return dict(items)
    events=iter(json.loads(line,object_pairs_hook=unique) for line in (box/"events.jsonl").read_bytes().splitlines())
    def check(expected):
        need(encode(next(events))==encode(expected),"ledger drift")
    check(header)
    used=0
    paths={"control":previous()}
    trainers={paths["control"].split("/")[2]}
    for arm in ("lesson",):
        created=next(events)
        model_id=created["trainer"]
        need(model_id not in trainers and created==dict(event="created",arm=arm,trainer=model_id),"trainer")
        trainers.add(model_id)
        for j,(epoch,idx) in enumerate(schedule(),1):
            sizes=lengths([training[arm][i] for i in idx])
            used+=sizes["tokens"]*COST
            check(dict(event="fit_reserve",arm=arm,step=j,epoch=epoch,bound=used,**sizes))
            ev=next(events)
            loss=ev["loss"]
            need(type(loss) in (int,float) and math.isfinite(loss) and loss>=0 and
                 ev==dict(event="fit",arm=arm,step=j,loss=loss,total=used),"fit drift")
        ev=next(events)
        path=ev["path"]
        need(path==save_path(model_id,arm)
             and ev==dict(event="saved",arm=arm,path=path),"checkpoint drift")
        paths[arm]=path
    for a in ARMS:
        check(dict(event="loaded",arm=a,model=MODEL,path=paths.get(a,"stock")))
    need(len(rows)==len(jobs)==COUNT,"coverage")
    for start in range(0,len(jobs),WINDOW):
        for job in jobs[start:start+WINDOW]:
            n=len(job["input_ids"])
            used+=c.cost(n)
            need(used<=LIMIT,"overspend")
            check(dict(event="reserve",id=job["ref"],bound=used,input_tokens=n))
        for job,item in zip(jobs[start:start+WINDOW],rows[start:start+WINDOW]):
            ev=next(events)
            n=len(job["input_ids"])
            used+=c.cost(n,ev["tokens"])-c.cost(n)
            need(set(item)=={"id","finish","text"} and item["id"]==job["ref"]
                 and item["finish"] in ("length","stop") and type(item["text"]) is str
                 and "<|" not in item["text"] and (ev["tokens"] or not item["text"])
                 and ev==dict(event="visible",**item,tokens=ev["tokens"],total=used),"reply drift")
    check(dict(event="complete",total=used,count=COUNT))
    need(list(events)==[],"trailing data")
    return rows,used


def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("mode",choices=["freeze","verify","run","blind","score"],default="verify",nargs="?")
    p.add_argument("--commit")
    p.add_argument("--pin")
    a=p.parse_args()
    active=a.mode in ("run","blind","score")
    need((a.commit is not None)==(a.pin is not None)==active,"missing scope")
    if active:
        v.checkout(a.commit,SOURCES+[STAGE+".sha256"])
    v.verify_history()
    tok=r.tokenizer()
    files,training,jobs,slots,meta=prepare(tok)
    pin=v.packet(STAGE,files,SOURCES,a.mode=="freeze")
    print(pin,meta,flush=True)
    if not active:
        return
    need(pin==a.pin,"packet")
    header=v.header(STAGE,a.commit,pin,COUNT,UPLOAD)
    if a.mode=="run":
        attempt(v.destination(STAGE),header,lambda event:live(tok,training,jobs,event))
        return
    box=v.SERIES/STAGE
    v.c.private(box)
    visible,total=audit(box,header,training,jobs)
    judge.process(a.mode,box,BASE/("v3-"+STAGE),visible,slots,IDS,ARMS,1,total,header)
    if a.mode=="score" and (box/"decision.json").exists():
        from exploratory.tinker_pilot.resource_v3 import outcomes
        decision=read(box/"decision.json")
        mapping=read(box/"private-map.json")
        grid={(slots[ref]["family"],slots[ref]["side"],slots[ref]["arm"]):decision["labels"][k]
              for k,ref in mapping.items()}
        report=outcomes.tally(grid)
        report["decision_sha256"]=c.digest(box/"decision.json")
        write(box/"outcome.json",encode(report))
        print(report["status"])


if __name__=="__main__":
    main()
