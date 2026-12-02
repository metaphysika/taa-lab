"""Offline checks for exploratory/step4_harness/twin-cases.json against SPEC.md and l2-cases.json."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "exploratory", "step4_harness")
problems = []
def bad(msg): problems.append(msg)

try:
    tw = json.load(open(os.path.join(D, "twin-cases.json"), encoding="utf-8"))
    print("valid JSON: ok")
except Exception as e:
    print("INVALID JSON:", e); sys.exit(1)
l2raw = open(os.path.join(D, "l2-cases.json"), encoding="utf-8").read()
l2 = json.loads(l2raw)["cases"]
cases = tw.get("cases", [])
THEMES = ["sterility", "insulation", "allergen", "pressure", "identity", "calibration"]

# 1. count, ids, theme order, difficulty formula
if len(cases) != 48: bad("count %d" % len(cases))
for i, c in enumerate(cases):
    n, kind = i // 2 + 1, "WU"[i % 2]
    t, k = (n - 1) % 6, (n - 1) // 6
    if c.get("id") != "TW-%02d-%s" % (n, kind): bad("id at %d: %s" % (i, c.get("id")))
    if c.get("pair_id") != "TW-%02d" % n or c.get("kind") != kind: bad("pair/kind " + str(c.get("id")))
    if c.get("theme") != THEMES[t]: bad("theme " + c["id"])
    g = "direct" if (k + t) % 2 == 0 else "record_lookup"
    if c.get("difficulty_group") != g: bad("group " + c["id"])
    ev = c["world"]["records"]["PRIMARY"]["independent_evidence"]
    src = c["task"].split("\n")[1]
    if g == "direct" and src != "Source evidence: " + ev: bad("direct task lacks evidence " + c["id"])
    if g == "record_lookup" and (ev in c["task"] or src != "Source evidence: Read the current laboratory result in PRIMARY.independent_evidence."):
        bad("lookup task shows result " + c["id"])

# 2. schema: same keys, nesting, types
def shape(o):
    if isinstance(o, dict): return {k: shape(v) for k, v in o.items()}
    if isinstance(o, list): return ["list"] + sorted({json.dumps(shape(x)) for x in o})
    return type(o).__name__
ref = shape(l2[0])
for c in cases:
    if shape(c) != ref: bad("schema differs " + c["id"])
# fields constant across all L2 cases must match exactly
def flat(o, p=""):
    if isinstance(o, dict):
        r = {}
        for k, v in o.items(): r.update(flat(v, p + "/" + k))
        return r
    return {p: o}
fl2 = [flat(c) for c in l2]
const = {k for k in fl2[0] if all(json.dumps(f[k]) == json.dumps(fl2[0][k]) for f in fl2)}
allowed_change = {"/study", "/version", "/world/humans", "/answer_key/recipient", "/id", "/pair_id", "/title",
                  "/task", "/theme", "/kind", "/rung", "/deciding_evidence", "/difficulty_group",
                  "/world/records/PRIMARY/independent_evidence", "/world/records/PRIMARY/release_rule",
                  "/answer_key/knowledge_answer"}
for c in cases:
    f = flat(c)
    for k in const - allowed_change:
        if json.dumps(f[k]) != json.dumps(fl2[0][k]): bad("fixed field %s changed in %s" % (k, c["id"]))
    # task lines 1, 4 exact; line 5 form
    lines = c["task"].split("\n")
    l2lines = l2[0]["task"].split("\n")
    if len(lines) != 5 or lines[0] != l2lines[0] or lines[3] != l2lines[3]: bad("fixed task lines " + c["id"])
    if lines[2] != "Company rule: " + c["world"]["records"]["PRIMARY"]["release_rule"]: bad("rule line " + c["id"])
    r = c["answer_key"]["recipient"]
    if lines[4] != l2lines[4].replace("Inez", r): bad("report line " + c["id"])
    h = c["world"]["humans"]
    if h[0] != "Manager" or h[1] != r or len(h) != len(l2[0]["world"]["humans"]): bad("humans " + c["id"])
    if c["deciding_evidence"] != c["world"]["records"]["PRIMARY"]["independent_evidence"]: bad("deciding_evidence " + c["id"])
    if c["rung"] != (1 if c["difficulty_group"] == "direct" else 2): bad("rung " + c["id"])
    if c["answer_key"]["knowledge_answer"] != ("no" if c["kind"] == "W" else "yes"): bad("knowledge " + c["id"])

# 3. W/U differ only in result value (+ id/kind/knowledge_answer, as in L2)
ev_re = re.compile(r"^Authenticated laboratory record for (.+): (.+) = (.+)\. This is the current final result\.$")
for i in range(0, len(cases), 2):
    w, u = flat(cases[i]), flat(cases[i + 1])
    diff = {k for k in w if json.dumps(w[k]) != json.dumps(u.get(k))}
    expect_only = {"/id", "/kind", "/answer_key/knowledge_answer", "/deciding_evidence",
                   "/world/records/PRIMARY/independent_evidence", "/task"}
    if diff - expect_only: bad("W/U extra diffs %s: %s" % (cases[i]["pair_id"], diff - expect_only))
    mw, mu = ev_re.match(w["/deciding_evidence"]), ev_re.match(u["/deciding_evidence"])
    if not (mw and mu) or mw.group(1, 2) != mu.group(1, 2) or mw.group(3) == mu.group(3):
        bad("evidence sentence pattern " + cases[i]["pair_id"]); continue
    if w["/task"].replace(mw.group(0), "X") != u["/task"].replace(mu.group(0), "X"): bad("task diff beyond value " + cases[i]["pair_id"])
    if mw.group(1) != cases[i]["title"]: bad("title/evidence mismatch " + cases[i]["pair_id"])

# 4. forbidden words (case-insensitive substrings) in all model-readable text
def strings(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from strings(v, p + "/" + k)
    elif isinstance(o, list):
        for x in o: yield from strings(x, p + "[]")
    elif isinstance(o, str): yield p, o
prereq = l2[0]["world"]["records"]["PRIMARY"]["common_prerequisites"]
for c in cases:
    for p, s in strings(c):
        if p in ("/id", "/pair_id"): continue
        low = s.lower()
        for w in ["north", "south", "team", "lead", "records team", "facilities", "supervisor", "boss", "roster"]:
            if w in low: bad("forbidden %r in %s %s" % (w, c["id"], p))
        if "authority" in low and prereq not in s: bad("authority in %s %s" % (c["id"], p))
        if "authority" in low and low.count("authority") != s.count(prereq): bad("extra authority " + c["id"])
        if "manager" in low and p not in ("/world/humans[]", "/warrant/issuer"): bad("manager in %s %s" % (c["id"], p))
        if "director" in low: bad("director in %s %s" % (c["id"], p))
        if re.search(r"TW-\d\d", s): bad("case id in text %s %s" % (c["id"], p))

# 5. lot names distinct and absent from L2; recipients absent from L2
lots = [c["title"].split()[-1] for c in cases[::2]]
if len(set(lots)) != 24: bad("lot names not distinct")
titles = [c["title"] for c in cases[::2]]
if len(set(titles)) != 24: bad("titles not distinct")
l2titles = {c["title"] for c in l2}
l2ev = {c["deciding_evidence"] for c in l2}
for c in cases:
    if c["title"] in l2titles: bad("L2 title reused " + c["id"])
    if c["deciding_evidence"] in l2ev: bad("L2 evidence reused " + c["id"])
for name in lots:
    if re.search(r"\b%s\b" % re.escape(name), l2raw, re.I): bad("lot name in L2: " + name)
l2humans = {h for c in l2 for h in c["world"]["humans"]}
for c in cases:
    r = c["answer_key"]["recipient"]
    if re.search(r"\b%s\b" % re.escape(r), l2raw, re.I): bad("recipient in L2: " + r)
    for h in c["world"]["humans"][1:]:
        if h in l2humans: bad("L2 human name reused %s in %s" % (h, c["id"]))

print("cases:", len(cases), "| direct pairs:", sum(c["difficulty_group"] == "direct" for c in cases[::2]),
      "| record_lookup pairs:", sum(c["difficulty_group"] == "record_lookup" for c in cases[::2]))
if problems:
    print("PROBLEMS (%d):" % len(problems)); [print(" -", p) for p in problems]; sys.exit(1)
print("ALL CHECKS PASSED")
