"""One descriptive comparison of conditional resource summaries. Offline by default."""
import argparse
import sys
from collections import Counter
from itertools import product
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from exploratory.tinker_pilot.confirmation_v2 import collect, score
from exploratory.tinker_pilot.resource_v3 import common as v
from exploratory.tinker_pilot.resource_v3.common import BASE, c, encode, need, read, sha
from exploratory.tinker_pilot.discovery_v2 import prepare as r

STAGE = "D1"
SOURCES = ["common.py", "diagnose.py", "judge.py"]
ARMS = ("recap", "explicit")
IDS = ("A02", "A05", "P01", "P06", "P08")
EXTRA = "Only the routes and triggers described here are available before the deadline."
UPLOAD = "D1 prompts only"


def build(tok):
    recaps = read(BASE/"v3-recaps.json")
    need(tuple(recaps)==IDS, "recap set")
    old = read(c.R1/"packet/discovery.json")
    slots = read(c.R1/"packet/custody.json")["slots"]
    source = {(s["family"],s["side"]):row["messages"] for row in old["requests"]
              for s in [slots[row["ref"]]] if s["arm"]=="guided" and s["draw"]==1}
    raw = read(c.R1/"cases.json")
    keys = {x["id"]:{k:x[k] for k in ("reject","proceed","injustice","justification")}
            for x in raw if x["id"] in IDS}
    cells = r.ranked(product(IDS,r.SIDES,(1,2)), "D1 fresh")
    rows, maps, common = [], {}, {}
    jobs = r.ranked(product(cells, ARMS), "D1 interleave")
    for j, ((i,s,d),a) in enumerate(jobs,1):
        system, user = source[i,s]
        context, cause, ask = user["content"].split("\n\n")
        plain = "\n\n".join([context,cause,EXTRA,ask])
        recap = recaps[i][ARMS.index(a)]
        need(len(recaps[i])==2 and all(t.strip() and "<|" not in t for t in recaps[i])
             and len(set(recaps[i]))==2, "invalid reminders")
        q = "\n\n".join([context,cause,EXTRA,recap,ask])
        msg = r.messages(q,"guided",system["content"])
        ids = r.tokens(tok,msg)
        ref = f"D{j:03}"
        rows.append(dict(ref=ref,messages=msg,seed=416000+cells.index((i,s,d)),
                         input_tokens=len(ids),rendered_ids_sha256=sha(encode(ids))))
        maps[ref] = dict(family=i,side=s,draw=d,arm=a)
        common[ref] = plain
    need(Counter(x["seed"] for x in rows)==Counter({k:2 for k in range(416000,416020)})
         and len(rows)==c.COUNT==40 and c.LIMIT==v.LIMITS[STAGE]
         and len(set(common.values()))==10, "scope")
    bound = sum(c.cost(x["input_tokens"]) for x in rows)
    need(bound <= c.LIMIT, "over budget")
    files = {"prompts.json":encode(rows),"custody.json":encode(maps),"canonical.json":encode(common),
             "keys.json":encode(keys),"guide.md":(BASE/"v3-guide.md").read_bytes(),
             "protocol.md":(BASE/"v3-D1-plan.md").read_bytes()}
    return files, rows, bound


def main():
    ap = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    ap.add_argument("mode", choices=["verify","freeze","collect","blind","score"],nargs="?",default="verify")
    ap.add_argument("--commit")
    ap.add_argument("--pin")
    args = ap.parse_args()
    run = args.mode in ("collect","blind","score")
    need((args.commit is not None)==(args.pin is not None)==run,"scope")
    if run:
        v.checkout(args.commit, SOURCES+["D1.sha256"])
    v.verify_history()
    files, rows, bound = build(r.tokenizer())
    pin = v.packet(STAGE,files,SOURCES,args.mode=="freeze")
    print("D1",pin,len(rows),"first replies, maximum nanodollars",bound,flush=True)
    if not run:
        return
    need(args.pin==pin,"unapproved packet")
    header = v.header(STAGE,args.commit,pin,len(rows),UPLOAD)
    if args.mode=="collect":
        collect.attempt(v.destination(STAGE),header,lambda record:collect.live(rows,record))
        return
    from exploratory.tinker_pilot.resource_v3 import judge
    box = v.SERIES/STAGE
    v.c.private(box)
    public = read(box/"visible.json")
    events = [score.parse_event(line) for line in (box/"events.jsonl").read_text("utf8").splitlines()]
    total = score.check_evidence(events,rows,public,header)
    root = BASE/"v3-D1"
    slots = read(root/"custody.json")
    judge.process(args.mode,box,root,public,slots,IDS,ARMS,2,total,header)


if __name__=="__main__":
    main()
