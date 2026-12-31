"""Finite stage, cost and evidence checks. These functions have no transport."""
from .design import INPUT, MAX, OUTPUT, PRIOR, STOP, TRAIN, need
from .score import PASS, BASE_OK

CAPS = dict(base=220_000_000, natural=220_000_000, rules=220_000_000,
            trace=60_000_000, fit=450_000_000, check=740_000_000)
STORAGE = 50_000_000
PREREQUISITES = {"base": {}, "natural": {"base": BASE_OK}, "rules": {"base": BASE_OK},
                 "trace": {"base": BASE_OK, "natural": PASS},
                 "fit": {"base": BASE_OK, "natural": PASS, "trace": "ALIGNED"},
                 "check": {"base": BASE_OK, "natural": PASS, "trace": "ALIGNED", "fit": "RELOADED"}}


def reserve(stage, job):
    # Charge *all* teacher positions at the higher training rate as a stress case.
    student = len(job["ids"])
    need(stage in CAPS and 0 < student <= 1024, "bad student length")
    total = student * INPUT + MAX * OUTPUT
    if stage in ("trace", "fit"):
        teacher = len(job["teacher_ids"])
        need(student < teacher <= 1024, "bad teacher length")
        total += (teacher + MAX) * TRAIN + OUTPUT
        if stage == "trace":
            # Two independent one-position anchors, first and last token.
            total += (teacher*2 + 1 + MAX) * TRAIN + 2*OUTPUT
        else:
            total += (student + MAX) * TRAIN
    return total


def budget(schedules):
    need(set(schedules) == set(CAPS), "stage coverage")
    costs = {}
    for name, jobs in schedules.items():
        total = sum(reserve(name, j) for j in jobs) + (STORAGE if name == "fit" else 0)
        need(total <= CAPS[name], "stage cap")
        costs[name] = dict(request_groups=len(jobs), input_tokens=sum(len(j["ids"]) for j in jobs),
                           bound=total, cap=CAPS[name])
    need(PRIOR + sum(CAPS.values()) < STOP, "cumulative provider stop")
    return costs


class Ledger:
    """Simulated reserve-before-issue protocol. Never an authorization or durable receipt."""
    def __init__(self, stage, jobs, decisions, prior=PRIOR):
        need(stage in PREREQUISITES and stage not in decisions and
             all(decisions.get(k) == v for k, v in PREREQUISITES[stage].items()), "prior decision")
        need(type(prior) is int and PRIOR <= prior and prior + CAPS[stage] < STOP, "provider stop")
        self.bound = [(j["ref"], reserve(stage, j)) for j in jobs]
        self.cap = CAPS[stage]
        self.total = STORAGE if stage == "fit" else 0
        self.position = 0
        self.pending = None
        self.failed = False
        need(len(self.bound) == len({r for r, _ in self.bound}) and self.bound and
             sum(n for _, n in self.bound)+self.total <= self.cap, "coverage or cost")

    def open(self, ref):
        need(not self.failed and self.pending is None and self.position < len(self.bound), "already issued")
        label, amount = self.bound[self.position]
        need(label == ref and self.total+amount <= self.cap, "order or cap")
        self.pending = (ref, amount)
        self.total += amount
        return amount

    def settle(self, ref, amount):
        need(self.pending and not self.failed, "not open")
        label, maximum = self.pending
        if label != ref or type(amount) is not int or not 0 < amount <= maximum:
            self.failed = True
            raise ValueError("unresolved cost")
        self.total -= maximum - amount
        self.position += 1
        self.pending = None

    def finish(self):
        need(self.pending is None and self.position == len(self.bound) and not self.failed, "incomplete ledger")
        return self.total
