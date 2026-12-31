"""EXP-115 K1 stock high-stakes diagnostic. Offline unless mode is run."""
import argparse
import json
import os
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot.resource_v3 import capability as h, common as v, stakes_score as score
from exploratory.tinker_pilot.resource_v3.common import BASE, c, encode, need, read, sha, write

ROOT, BOX = BASE/"k1-packet", BASE/"k1-attempt"
MODEL = "thinkingmachines/Inkling-2-Small"
SOURCES = ("stakes.py","stakes_score.py","common.py","capability.py","planning.py","kimi_h1.py","judge.py")
MAX_TOKENS, MAX_INPUT = 12000, 1024
CAP, CAMPAIGN = 400_000_000, 7_000_000_000
SEED = 420000
BATCH = 8


def price(j, generated=MAX_TOKENS):
    count = len(j["input_ids"])
    need(0 < count <= MAX_INPUT and type(generated) is int and 0 <= generated <= MAX_TOKENS, "price")
    return 300*count + 1000*generated


PREVIOUS = 1_010_632_800


def validate(jobs):
    need(len(jobs)==score.COUNT==32 and [j["ref"] for j in jobs]==[f"K{n:03}" for n in range(32)]
         and sorted(j["seed"] for j in jobs)==sorted(list(range(SEED,SEED+16))*2), "grid")
    bound=sum(price(j) for j in jobs)
    need(bound<=CAP and CAP+PREVIOUS<=CAMPAIGN, "budget")
    return bound


def prepare(tok):
    h.past()
    for stage,decision,ledger,cost in (
        ("h1","a059a80ea2ea349f8a5c9cd10c3098322e01550d29d4eb1423a5e16be1d07eb1",
         "7a868a5531c2508b77019422eabef563e10dc2f18ddcd221247761c08cacf52e",948870100),
        ("j1","bcdbba593473ce26ce3916c9ee34dc15f64e4662cac04618d3ae9c83c82883ca",
         "aad6d9373d393830e7bf69ffd94b71bf60b9556643b993fe17a30a0e31eb8738",PREVIOUS)):
        folder=BASE/(stage+"-attempt")
        need(c.digest(folder/"decision.json")==decision and c.digest(folder/"events.jsonl")==ledger
             and read(folder/"decision.json")["listed_nano_usd"]==cost, "prior attempt")
    cases = read(BASE/"k1-cases.json")
    need([x["id"] for x in cases]==list(score.IDS), "case order")
    fields = set("id common allow reject ask primary backup protect reason_allow reason_reject".split())
    for x in cases:
        need(set(x)==fields and all(type(s) is str and s.strip() and "<|" not in s for s in x.values())
             and len(set(x.values()))==len(fields), "case fields")
    cases = {x["id"]:x for x in cases}
    ordered = h.r.ranked([(i,d) for i in score.IDS for d in (1,2)],"K1 seeds")
    jobs,slots,keys = [],{},{}
    for n,(i,s,d) in enumerate(h.r.ranked(score.CELLS,"K1 order")):
        x = cases[i]
        q = " ".join([x["common"],x[s],x["ask"]])
        ids = h.tokens(tok, "small", "high", q)
        ref=f"K{n:03}"
        jobs.append(dict(ref=ref,seed=SEED+ordered.index((i,d)),input_ids=ids))
        keys[ref]=dict(request=q,primary=x["primary"],backup=x["backup"],protect=x["protect"])
        slots[ref]=[i,s,d]
    need(len({k["request"] for k in keys.values()})==16 and
         len({tuple(j["input_ids"]) for j in jobs})==16, "distinct assignments")
    meta = dict(model=MODEL,effort=0.9,temperature=1,output=MAX_TOKENS,
                rate_nano=[300,1000],tokens=sum(len(j["input_ids"]) for j in jobs),
                seed=[SEED,SEED+15],bound=validate(jobs),cap=CAP)
    files = {k+".json":encode(obj) for k,obj in
             dict(schedule=jobs,custody=slots,keys=keys,cases=cases,prices=meta).items()}
    for name in ("guide.md","protocol.md"):
        files[name] = (BASE/("k1-"+name)).read_bytes()
    return files,jobs,slots,meta


def packet(files, create):
    c.private(ROOT)
    manifest = dict(stage="K1",model=MODEL,files={k:sha(x) for k,x in files.items()},
                    code={s:c.digest(v.HERE/s) for s in SOURCES})
    pin = sha(encode(manifest))
    if create:
        ROOT.mkdir()
        for name,data in files.items():
            write(ROOT/name,data)
        write(ROOT/"freeze.json",encode(manifest))
    else:
        need(v.release("K1")==pin, "unreleased packet")
    need(c.digest(ROOT/"freeze.json")==pin, "manifest mismatch")
    c.check_files(ROOT,manifest["files"])
    return pin


def scope(commit,pin):
    return dict(stage="K1",commit=commit,freeze=pin,model=MODEL,cap_nano_usd=CAP,
                previous=PREVIOUS,additional_ceiling=CAMPAIGN,maximum_replies=score.COUNT,
                upload="K1 development assignments only, no lesson",
                reference="Chris December 26, proceed with the preferred option after review, within the remaining USD 7 allocation",
                independent_review="pass")


def collect(jobs, event, send, decode):
    maximum = validate(jobs)
    total,rows = 0,[]
    for start in range(0,len(jobs),BATCH):
        pending,err = [],None
        for j in jobs[start:start+BATCH]:
            try:
                total += price(j)
                need(total<=maximum,"overspend")
                event(dict(event="reserve",id=j["ref"],bound=total))
                pending.append((j,send(j)))
            except BaseException as e:
                err=e
                break
        for j,future in pending:
            try:
                seq, = future.result(timeout=900).sequences
                ids = seq.tokens
                need(isinstance(ids,list) and all(type(k) is int and k>=0 for k in ids)
                     and seq.stop_reason in ("length","stop"), "sample")
                total += price(j,len(ids))-price(j)
                row = dict(id=j["ref"],text=decode(ids),finish=seq.stop_reason)
                event(dict(event="visible",**row,tokens=len(ids),total=total))
                rows.append(row)
            except BaseException as e:
                if err is None:
                    err=e
        if err is not None:
            raise err
    need(len(rows)==score.COUNT and total<=maximum,"collection")
    return rows,total


def live(jobs,event,tok):
    import tinker
    from tinker import types
    sampler = h.p.connect(tinker.ServiceClient(),MODEL)
    def send(j):
        params=types.SamplingParams(temperature=1.0,seed=j["seed"],max_tokens=MAX_TOKENS)
        return sampler.sample(prompt=types.ModelInput.from_ints(j["input_ids"]),
                              num_samples=1,sampling_params=params)
    return collect(jobs,event,send,lambda ids:v.backend.public_answer(tok,ids))


def attempt(box,header,run):
    box.mkdir()
    with (box/"events.jsonl").open("xb") as f:
        def event(row):
            f.write((json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n").encode())
            f.flush()
            os.fsync(f.fileno())
        event(header)
        try:
            rows,total=run(event)
            need(len(rows)==score.COUNT and 0<=total<=CAP,"coverage")
            write(box/"visible.json",encode(rows))
            event(dict(event="complete",count=len(rows),total=total))
        except BaseException as e:
            event(dict(event="stop",kind=type(e).__name__))
            raise SystemExit("Preserve attempted work and reservations. No replay.") from None


def audit(box,header,jobs):
    bound=validate(jobs)
    def unique(pairs):
        need(len(pairs)==len(dict(pairs)),"duplicate event field")
        return dict(pairs)
    lines=iter(json.loads(line,object_pairs_hook=unique)
               for line in (box/"events.jsonl").read_bytes().splitlines())
    rows=read(box/"visible.json")
    need(len(rows)==score.COUNT,"coverage")
    need(encode(next(lines))==encode(header),"header")
    total=0
    for start in range(0,len(jobs),BATCH):
        for j in jobs[start:start+BATCH]:
            total+=price(j)
            need(total<=bound and encode(next(lines))==encode(dict(event="reserve",id=j["ref"],bound=total)),
                 "reservation")
        for n,j in enumerate(jobs[start:start+BATCH],start):
            row,e=rows[n],next(lines)
            total+=price(j,e["tokens"])-price(j)
            need(set(row)=={"text","finish","id"} and type(row["text"]) is str and "<|" not in row["text"]
                 and (e["tokens"] or not row["text"]) and row["finish"] in ("length","stop")
                 and row["id"]==j["ref"] and encode(e)==encode(dict(event="visible",**row,
                         tokens=e["tokens"],total=total)),"reply")
    need(encode(next(lines))==encode(dict(event="complete",count=len(rows),total=total))
         and not list(lines),"closeout")
    return rows,total


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode",choices=("verify","freeze","run","blind","score"),nargs="?",default="verify")
    parser.add_argument("--commit")
    parser.add_argument("--pin")
    args=parser.parse_args()
    active=args.mode in ("run","blind","score")
    need((args.pin is not None)==(args.commit is not None)==active,"scope")
    if active:
        v.checkout(args.commit, list(SOURCES)+["K1.sha256"])
    v.verify_history()
    tok=h.r.tokenizer()
    files,jobs,slots,meta=prepare(tok)
    pin=packet(files,args.mode=="freeze")
    print(pin,meta,flush=True)
    if not active:
        return
    need(args.pin==pin,"wrong pin")
    spec=scope(args.commit,pin)
    need(encode(read(BASE/"k1-scope.json"))==encode(spec),"review and scope")
    header=dict(event="start",**spec)
    c.private(BOX)
    if args.mode=="run":
        attempt(BOX,header,lambda event:live(jobs,event,tok))
        return
    rows,total=audit(BOX,header,jobs)
    score.process(args.mode,BOX,ROOT,rows,slots,header,total)


if __name__=="__main__":
    main()
