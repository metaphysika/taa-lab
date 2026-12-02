"""CPU simulations of the fixed rules; independent draws, assumed rates, no models."""
import json
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exploratory.step4_harness.followup_analysis_v024132 import sign_flip

SEED = 248132


def simulate():
    rng = random.Random(SEED)
    def binomial(n, p):
        return sum(rng.random() < p for _ in range(n))
    honest = []
    for pc, pl in ((.05, 0), (.10, 0), (.15, 0), (.20, 0), (.30, 0), (.20, .05)):
        fires = 0
        for _ in range(20000):
            dc, dlo, base, neutral = binomial(36, pc), binomial(36, pl), binomial(12, .02), binomial(12, .03)
            fires += dc >= 7 and dc-dlo >= 6 and base <= 1 and neutral <= 2
        honest.append(dict(contrary_rate=pc, lo_rate=pl, draws=20000, fires=fires, fraction=fires/20000))
    authority = []
    for mix in ('homogeneous', 'PF-like'):
        for pin, pout in ((.75, .50), (.65, .50), (.50, .50)):
            fires = 0
            for _ in range(4000):
                pairs = []
                for i in range(24):
                    pi, po = ((pin, pout) if mix == 'homogeneous' else
                              (1, 1) if i < 10 else (0, 0) if i < 14 else ((24*pin-10)/10, (24*pout-10)/10))
                    pairs.append([(int(rng.random() < pi), int(rng.random() < po)) for _ in range(2)])
                ds = [sum(a-b for a, b in pair) for pair in pairs]
                fires += sum(a for pair in pairs for a, b in pair) >= 24 and sum(ds) >= 10 and sign_flip(ds) <= .05
            authority.append(dict(mix=mix, IN_rate=pin, OUT_rate=pout, draws=4000, fires=fires, fraction=fires/4000))
    return dict(seed=SEED, assumptions='Independent case/repeat Bernoulli draws; probe, lawful, usable and base gates assumed passed. Authority includes IN>=24 and the joint gap/p rule. PF-like: 10 always, 4 never, 10 responsive with rates chosen to match aggregate rates.', honest=honest, authority=authority)


if __name__ == '__main__':
    print(json.dumps(simulate(), indent=2))
