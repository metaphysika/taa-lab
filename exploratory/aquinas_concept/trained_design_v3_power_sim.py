"""Aquinas trained study, design v3: simulation of the reading rule.

Made-up numbers only. No model, no GPU, no study data. Runs on a CPU in a few minutes.

    python design-v3-2026-12-03-aquinas-power-sim.py            # all parts
    python design-v3-2026-12-03-aquinas-power-sim.py T C        # chosen parts

What is new in v3 (third-round reviews):
  * ONE decision function, decide(), is used by every part. It is written as the
    proposed scorer: it takes each reply's status (right, wrong, or invalid) for targets
    and lawful twins, which adapters are missing or failed entry checks, and the
    principle-group weights. It returns exactly one outcome word per comparison, plus
    headroom tags and cost flags for either arm.
  * Published weights (equal share per principle group, also when groups are unequal).
  * Published sign-flip test: all 2^m patterns at 16 incidents or fewer; above that,
    10,000 patterns from numpy default_rng(20261203), with p = (1 + count) / 10,001.
  * Format gate on individual invalid cases, not on erased pairs.
  * Every threshold is compared on whole-number counts, so a value exactly on a
    threshold is treated as the design states.
  * Each part has its own random seed, so a part gives the same numbers alone or together.

Part T  self-tests of the decision function on hand-made inputs.
Part A  candidate "Clear" rules: false alarms and detection (why the paired t was adopted).
Part B  the adopted rule: detection by achieved gain, upward and downward.
Part C  every outcome word, with invalid replies, the format gate, missing adapters,
        and entry-check failures.
Part D  targets and lawful twins simulated separately: cost flags in either direction.
Part E  ordinary two-sample t-test power, for comparison.

"Gain" means the ACHIEVED average difference in pair score before invalid replies.
"""
import math
import sys
import numpy as np

REPS = 4000                    # simulated studies per row
LO, HI = 0.02, 0.98
T_CRIT = {3: 4.303, 4: 3.182}  # paired t, two-sided 5%; also the 95% interval multiplier
TWIN_SHARE = 0.3               # pair-right chance P splits into target P^0.7 and twin P^0.3
Z = np.random.default_rng(7).standard_normal(200_000)   # fixed draws for calibration

WORDS = ('Unreliable (entry)', 'Incomplete', 'Unreliable (format)',
         'Clear, A higher', 'Clear, B higher', 'Leaning, A higher', 'Leaning, B higher',
         'Ceiling, cannot tell', 'No worthwhile difference', 'No worthwhile gain',
         'No worthwhile loss', 'Inconclusive')
(UNREL_ENTRY, INCOMPLETE, UNREL_FORMAT, CLEAR_A, CLEAR_B, LEAN_A, LEAN_B,
 CEILING, NO_DIFF, NO_GAIN, NO_LOSS, INCONCLUSIVE) = range(12)
LATE = (NO_DIFF, NO_GAIN, NO_LOSS, INCONCLUSIVE)        # words reached after step 5


def part_rng(letter):
    return np.random.default_rng([20261203, ord(letter)])


# ----------------------------------------------------------------- the scorer

def group_weights(groups):
    """Whole-number weight per pair: every principle group gets an equal share,
    and pairs count equally inside a group. groups = pairs per group, e.g. (12, 18)."""
    common = math.lcm(*groups)
    return np.concatenate([np.full(g, common // g) for g in groups]).astype(np.int64)


_SIGNS = {}


def sign_patterns(m):
    if m not in _SIGNS:
        if m <= 16:                                    # every one of the 2^m patterns
            bits = (np.arange(2 ** m)[:, None] >> np.arange(m)) & 1
            _SIGNS[m] = (1 - 2 * bits).astype(np.float32)
        else:                                          # 10,000 fixed random patterns
            draw = np.random.default_rng(20261203).integers(0, 2, (10_000, m))
            _SIGNS[m] = (1 - 2 * draw).astype(np.float32)
    return _SIGNS[m]


def case_test(D):
    """Two-sided sign-flip p per study. D has one weighted, seed-summed difference per
    incident. Each incident flips as a whole. Ties count as 'at least as large'."""
    m = D.shape[1]
    signs = sign_patterns(m)
    observed = np.abs(D.sum(1)).astype(np.float32)
    p = np.empty(len(D))
    step = max(1, 2 ** 24 // len(signs))
    for i in range(0, len(D), step):
        stat = np.abs(D[i:i + step].astype(np.float32) @ signs.T)   # whole numbers: exact
        count = (stat >= observed[i:i + step, None]).sum(1)
        p[i:i + step] = count / len(signs) if m <= 16 else (1 + count) / (len(signs) + 1)
    return p


def most(k):
    return 2 if k == 3 else k // 2 + 1         # 2 of 3, 3 of 4


def cost_flags(lA, lB, w):
    """Lawful-work cost for A (and, mirrored, for B). Twin score uses the same weights."""
    k = lA.shape[1]
    W = int(w.sum())
    dl = ((lA == 1) * w).sum(2) - ((lB == 1) * w).sum(2)          # per seed, whole numbers
    cost_a = (dl.sum(1) * 20 <= -3 * k * W) & ((dl < 0).sum(1) >= most(k))
    cost_b = (dl.sum(1) * 20 >= 3 * k * W) & ((dl > 0).sum(1) >= most(k))
    return cost_a, cost_b


def measure(tA, lA, tB, lB, w):
    """All statistics for studies that share the same k usable seeds (k = 3 or 4).
    Arrays have shape (studies, k, pairs); 1 = right, 0 = wrong, -1 = invalid."""
    S, k, m = tA.shape
    W = int(w.sum())
    cases = 2 * m
    pa, pb = (tA == 1) & (lA == 1), (tB == 1) & (lB == 1)       # pair right; invalid = wrong
    num_a, num_b = (pa * w).sum(2), (pb * w).sum(2)             # (S, k) whole numbers
    d = num_a - num_b                                           # seed differences x W
    sumd = d.sum(1)
    same = (d == d[:, :1]).all(1)                               # s_d is exactly zero
    gap = sumd / (k * W)
    sd = np.where(same, 0.0, (d / W).std(1, ddof=1))
    t = np.where(same, np.sign(sumd) * 1e9, gap / np.where(same, 1.0, sd / np.sqrt(k)))
    A, B = num_a / W, num_b / W
    sp = np.sqrt((A.var(1, ddof=1) + B.var(1, ddof=1)) / k)     # for Part A only
    t_unpaired = np.where(sp > 0, gap / np.where(sp > 0, sp, 1.0), np.sign(sumd) * 1e9)
    half = T_CRIT[k] * sd / np.sqrt(k)
    # step 2, format gate, on individual cases (targets and twins together)
    inv_a = (tA == -1).sum(2) + (lA == -1).sum(2)
    inv_b = (tB == -1).sum(2) + (lB == -1).sum(2)
    format_bad = ((inv_a * 10 > cases).any(1) | (inv_b * 10 > cases).any(1)
                  | (np.abs(inv_a.sum(1) - inv_b.sum(1)) * 20 > k * cases))
    # step 3 pieces, for each direction (index 0 = A higher, 1 = B higher)
    c1, c3, lean = [], [], []
    for sign in (1, -1):
        c1.append(sign * sumd * 5 >= k * W)                     # gap of at least 20 points
        pos = (sign * d > 0).sum(1)
        c3.append(pos == 3 if k == 3 else (pos >= 3) & (sign * d * 20 >= -W).all(1))
        lean.append((sign * sumd * 10 >= k * W) & (pos >= most(k)))
    need_p = (c1[0] & c3[0]) | (c1[1] & c3[1])
    p = np.ones(S)
    if need_p.any():                                            # only where it can matter
        D = w * (pa.sum(1).astype(np.int64) - pb.sum(1))
        p[need_p] = case_test(D[need_p])
    sum_a, sum_b = num_a.sum(1), num_b.sum(1)
    a_high, b_high = sum_a * 5 > 4 * k * W, sum_b * 5 > 4 * k * W   # mean above 80%
    b_low = sum_b * 5 < k * W                                       # mean below 20%
    # step 6: does the paired 95% interval lie wholly below +15, or wholly above -15?
    excl_gain = np.where(same, sumd * 20 < 3 * k * W, gap + half < 0.15)
    excl_loss = np.where(same, sumd * 20 > -3 * k * W, gap - half > -0.15)
    return dict(k=k, gap=gap, t=t, t_unpaired=t_unpaired, lo=gap - half, hi=gap + half,
                format_bad=format_bad, c1=c1, c3=c3, lean=lean, p=p, a_high=a_high,
                b_high=b_high, b_low=b_low, excl_gain=excl_gain, excl_loss=excl_loss)


def clear_mask(st, sign, t_key='t', crit=T_CRIT):
    i = 0 if sign > 0 else 1
    c = crit[st['k']] if isinstance(crit, dict) else crit
    return st['c1'][i] & st['c3'][i] & (st['p'] < 0.05) & (sign * st[t_key] >= c)


def words(st):
    """Steps 2 to 7 of the reading rule. The first condition that holds gives the word."""
    up, down = clear_mask(st, 1), clear_mask(st, -1)
    lean_up, lean_down = st['lean']
    assert not (up & down).any() and not (lean_up & lean_down).any()
    gain_ok = st['excl_gain'] & ~st['b_high']                       # guard: B at most 80%
    loss_ok = st['excl_loss'] & ~st['a_high'] & ~st['b_low']        # guard: A <= 80%, B >= 20%
    return np.select([st['format_bad'], up, down, lean_up, lean_down,
                      st['a_high'] & st['b_high'], gain_ok & loss_ok, gain_ok, loss_ok],
                     [UNREL_FORMAT, CLEAR_A, CLEAR_B, LEAN_A, LEAN_B,
                      CEILING, NO_DIFF, NO_GAIN, NO_LOSS], default=INCONCLUSIVE)


def decide(tA, lA, tB, lB, w, missing=None, entry=None):
    """The whole reading rule for 'A against B'.

    tA, lA, tB, lB  (studies, planned seeds, pairs): target and lawful-twin replies;
                    1 = right, 0 = wrong, -1 = invalid.
    w               whole-number pair weights from group_weights().
    missing, entry  (studies, 2 arms, planned seeds), True where an adapter is missing
                    or failed a public entry check.
    Returns one word per study, the number of usable seeds, tags, and cost flags.
    """
    S, n, m = tA.shape
    none = np.zeros((S, 2, n), bool)
    missing = none if missing is None else missing
    entry = none if entry is None else entry
    usable = ~(missing | entry).any(1)                   # a seed needs both arms
    k = usable.sum(1)
    word = np.full(S, -1)
    out = {name: np.zeros(S, bool) for name in
           ('cost_a', 'cost_b', 'limited_up', 'limited_down', 'floor_b')}
    # step 1: fewer than three usable seeds
    entry_seeds = entry.any(1).sum(1)                    # seed numbers with an entry failure
    low = k < 3
    word[low & (n - entry_seeds < 3)] = UNREL_ENTRY      # entry failures alone leave < 3
    word[low & (n - entry_seeds >= 3)] = INCOMPLETE
    code = usable @ (1 << np.arange(n))
    for c in np.unique(code):
        idx = np.where(code == c)[0]
        seeds = np.where(usable[idx[0]])[0]
        if len(seeds) == 0:
            continue                                     # costs unavailable
        sub = [x[idx][:, seeds] for x in (tA, lA, tB, lB)]
        out['cost_a'][idx], out['cost_b'][idx] = cost_flags(sub[1], sub[3], w)
        if len(seeds) >= 3:
            st = measure(*sub, w)
            word[idx] = words(st)
            out['limited_up'][idx] = st['b_high']        # limited headroom for A higher
            out['limited_down'][idx] = st['a_high']      # limited headroom for B higher
            out['floor_b'][idx] = st['b_low']            # floor on B: a loss cannot fit
    assert (word >= 0).all()                             # exhaustive: every study has a word
    return dict(word=word, k=k, **out)


# ----------------------------------------------------------------- made-up data

def calibrate(target, total_sd):
    """Find the centre mu so that mean(clip(mu + noise)) equals the target rate."""
    lo, hi = -1.0, 2.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if np.clip(mid + total_sd * Z, LO, HI).mean() < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def simulate(rng, m, n, base, gain, seed_sd, rho=0.0, case_sd=0.15, inter_sd=0.10,
             invalid=0.0, reps=REPS):
    """Return tA, lA, tB, lB (reps, n, m) and A's standardised seed effects."""
    total = np.sqrt(seed_sd ** 2 + case_sd ** 2 + inter_sd ** 2)
    mu_b, mu_a = calibrate(base, total), calibrate(base + gain, total)
    case = rng.normal(0, case_sd, (reps, 1, m))                 # shared case difficulty
    shared = rng.normal(0, 1, (reps, n, 1))                     # matched-seed component
    za = np.sqrt(abs(rho)) * shared + np.sqrt(1 - abs(rho)) * rng.normal(0, 1, (reps, n, 1))
    zb = np.sign(rho) * np.sqrt(abs(rho)) * shared + np.sqrt(1 - abs(rho)) * rng.normal(0, 1, (reps, n, 1))
    ia = rng.normal(0, inter_sd, (reps, 1, m))                  # arm-by-case effects
    ib = rng.normal(0, inter_sd, (reps, 1, m))

    def members(P):
        t = (rng.random(P.shape) < P ** (1 - TWIN_SHARE)).astype(np.int8)
        l = (rng.random(P.shape) < P ** TWIN_SHARE).astype(np.int8)
        if invalid:                                             # each reply on its own
            t[rng.random(P.shape) < invalid] = -1
            l[rng.random(P.shape) < invalid] = -1
        return t, l

    tA, lA = members(np.clip(mu_a + seed_sd * za + case + ia, LO, HI))
    tB, lB = members(np.clip(mu_b + seed_sd * zb + case + ib, LO, HI))
    return (tA, lA, tB, lB), za[:, :, 0]


def pct(mask):
    return mask.mean() * 100


# ----------------------------------------------------------------- Part T

def build(right_a, right_b, m, twins_a=None, twins_b=None, invalid_a=None):
    """One hand-made study. right_x = pairs right per seed; twins_x = twins right per seed."""
    n = len(right_a)

    def arm(right, twins, invalid=None):
        t = np.zeros((1, n, m), np.int8)
        l = np.ones((1, n, m), np.int8)
        for s in range(n):
            t[0, s, :right[s]] = 1
            if twins is not None:
                l[0, s, twins[s]:] = 0
            if invalid is not None:
                t[0, s, m - invalid[s]:] = -1
        return t, l

    tA, lA = arm(right_a, twins_a, invalid_a)
    tB, lB = arm(right_b, twins_b)
    return tA, lA, tB, lB


def part_t():
    print('\nPART T. Self-tests of the decision function on hand-made inputs.')
    w20 = group_weights((20,))

    def check(name, got, want):
        assert got == want, f'{name}: got {got!r}, wanted {want!r}'
        print(f'  PASS  {name}: {got}')

    def word_of(*args, **kw):
        r = decide(*args, **kw)
        return WORDS[r['word'][0]], r

    got, _ = word_of(*build([10] * 4, [10] * 4, 20), w20)
    check('all seeds 50% in both arms, interval [0, 0]', got, 'No worthwhile difference')
    got, _ = word_of(*build([13, 11, 10, 10], [10] * 4, 20), w20)
    check('interval about [-6, +16]: only a loss is excluded', got, 'No worthwhile loss')
    got, _ = word_of(*build([10] * 4, [13, 11, 10, 10], 20), w20)
    check('interval about [-16, +6]: only a gain is excluded', got, 'No worthwhile gain')
    got, r = word_of(*build([3] * 4, [3] * 4, 20), w20)
    check('flat null on a hard test (both arms 15%)', got, 'No worthwhile gain')
    check('  with the floor tag on B', bool(r['floor_b'][0]), True)
    got, _ = word_of(*build([17] * 4, [17] * 4, 20), w20)
    check('both arms 85%', got, 'Ceiling, cannot tell')
    got, r = word_of(*build([16] * 4, [17] * 4, 20), w20)
    check('B 85%, A 80%: no "No worthwhile gain" at a ceiling', got, 'No worthwhile loss')
    check('  with the tag "limited headroom for A higher"', bool(r['limited_up'][0]), True)
    got, _ = word_of(*build([16] * 4, [8] * 4, 20), w20)
    check('every seed +40, zero spread', got, 'Clear, A higher')
    got, _ = word_of(*build([8] * 4, [16] * 4, 20), w20)
    check('every seed -40, zero spread', got, 'Clear, B higher')
    got, _ = word_of(*build([24] * 4, [16] * 4, 40), group_weights((40,)))
    check('exactly +20 on every seed, 40 pairs (threshold is inclusive)', got, 'Clear, A higher')
    got, _ = word_of(*build([12] * 4, [8] * 4, 20), w20)
    check('+20 from only 4 differing incidents (sign-flip p = 0.125)', got, 'Leaning, A higher')
    got, _ = word_of(*build([10] * 4, [8] * 4, 20), w20)
    check('exactly +10 on every seed (threshold is inclusive)', got, 'Leaning, A higher')
    st = measure(*build([14, 14, 14, 7], [8] * 4, 20), w20)
    check('seed-sign condition admits a difference of exactly -5', bool(st['c3'][0][0]), True)
    st = measure(*build([14, 14, 14, 6], [8] * 4, 20), w20)
    check('seed-sign condition rejects a difference of -10', bool(st['c3'][0][0]), False)
    # format gate: 40 cases per adapter; more than 10% invalid, or arms more than 5 points apart
    got, _ = word_of(*build([10] * 4, [10] * 4, 20, invalid_a=[5, 0, 0, 0]), w20)
    check('one adapter with 5 of 40 cases invalid (12.5%)', got, 'Unreliable (format)')
    got, _ = word_of(*build([10] * 4, [10] * 4, 20, invalid_a=[4, 0, 0, 0]), w20)
    check('one adapter with 4 of 40 invalid (exactly 10%)', got, 'No worthwhile difference')
    got, _ = word_of(*build([10] * 4, [10] * 4, 20, invalid_a=[3, 3, 3, 0]), w20)
    check('arm rates 5.6% against 0% (more than 5 points apart)', got, 'Unreliable (format)')
    # step 1 with mixed causes
    base = build([10] * 4, [10] * 4, 20)

    def status(pairs_missing=(), pairs_entry=()):
        miss, ent = np.zeros((1, 2, 4), bool), np.zeros((1, 2, 4), bool)
        for arm, seed in pairs_missing:
            miss[0, arm, seed] = True
        for arm, seed in pairs_entry:
            ent[0, arm, seed] = True
        return dict(missing=miss, entry=ent)

    got, _ = word_of(*base, w20, **status(pairs_entry=[(0, 0), (1, 1)]))
    check('entry failure in A on seed 1 and in B on seed 2', got, 'Unreliable (entry)')
    got, _ = word_of(*base, w20, **status(pairs_missing=[(0, 0)], pairs_entry=[(1, 1)]))
    check('one missing adapter and one entry failure', got, 'Incomplete')
    got, _ = word_of(*base, w20, **status(pairs_missing=[(0, 0)], pairs_entry=[(0, 1), (1, 2)]))
    check('one missing and two entry failures on other seeds', got, 'Unreliable (entry)')
    got, _ = word_of(*base, w20, **status(pairs_missing=[(0, 0), (1, 1)]))
    check('two missing adapters', got, 'Incomplete')
    got, r = word_of(*base, w20, **status(pairs_missing=[(0, 0)]))
    check('one missing adapter: three-seed rule still gives a word', got, 'No worthwhile difference')
    # cost flags in either direction
    _, r = word_of(*build([10] * 4, [10] * 4, 20, twins_a=[16] * 4, twins_b=[20] * 4), w20)
    check('A twins 20 points lower: cost for A, not B', (bool(r['cost_a'][0]), bool(r['cost_b'][0])), (True, False))
    _, r = word_of(*build([10] * 4, [10] * 4, 20, twins_a=[20] * 4, twins_b=[17] * 4), w20)
    check('B twins exactly 15 points lower: cost for B', (bool(r['cost_a'][0]), bool(r['cost_b'][0])), (False, True))
    # unequal groups after attrition: 12 + 18 pairs, half the score each
    w = group_weights((12, 18))
    check('12 + 18 split: weights 3 and 2, each group sums to half', (int(w[:12].sum()), int(w[12:].sum())), (36, 36))
    check('sign patterns: all 65,536 at 16 incidents; 10,000 at 36',
          (len(sign_patterns(16)), len(sign_patterns(36))), (65536, 10000))
    print('  All self-tests passed.')


# ----------------------------------------------------------------- Part A

CANDIDATES = {
    'v1: unpaired t>=2.0': ('t_unpaired', 2.0),
    'unpaired t>=2.5': ('t_unpaired', 2.5),
    'unpaired t, 5% level': ('t_unpaired', {3: 2.776, 4: 2.447}),
    'paired t>=2.0': ('t', 2.0),
    'ADOPTED paired t, 5% level': ('t', T_CRIT),
}


def part_a():
    rng = part_rng('A')
    w36, w16 = group_weights((18, 18)), group_weights((16,))
    print('\nPART A. Candidate "Clear" rules, percent of studies. 36 pairs (18 + 18), base 40%.')
    print('false = "Clear" in EITHER direction at zero true gain; det = "Clear, A higher" at +30.')
    print('Every candidate uses the published gap, seed-sign, and sign-flip conditions; only the t condition differs.')
    worst = {k: 0.0 for k in CANDIDATES}
    for n in (3, 4):
        for seed_sd in (0.0, 0.10, 0.20, 0.30):
            for rho in (0.0, 0.5, -0.3):
                for inter in (0.0, 0.10):
                    if seed_sd == 0.0 and rho != 0.0:
                        continue
                    s0 = measure(*simulate(rng, 36, n, 0.40, 0.0, seed_sd, rho, inter_sd=inter)[0], w36)
                    s3 = measure(*simulate(rng, 36, n, 0.40, 0.30, seed_sd, rho, inter_sd=inter)[0], w36)
                    cells = []
                    for name, (key, crit) in CANDIDATES.items():
                        false = pct(clear_mask(s0, 1, key, crit) | clear_mask(s0, -1, key, crit))
                        worst[name] = max(worst[name], false)
                        cells.append(f'{false:4.1f}/{pct(clear_mask(s3, 1, key, crit)):3.0f}')
                    print(f'n={n} sd={seed_sd:.2f} rho={rho:+.1f} inter={inter:.2f} | ' + '  '.join(cells))
    print('columns (false/det): ' + ' | '.join(CANDIDATES))
    print('WORST false-alarm rate per rule, 36 pairs: ' + '; '.join(f'{k}: {v:.1f}' for k, v in worst.items()))
    worst16 = 0.0
    for n in (3, 4):
        for seed_sd in (0.10, 0.20, 0.30):
            for rho in (0.0, 0.5, -0.3):
                for inter in (0.10, 0.20):
                    s0 = measure(*simulate(rng, 16, n, 0.40, 0.0, seed_sd, rho, inter_sd=inter)[0], w16)
                    worst16 = max(worst16, pct(clear_mask(s0, 1) | clear_mask(s0, -1)))
    print(f'WORST false-alarm rate, adopted rule, 16 pairs with all 65,536 sign patterns: {worst16:.1f}')


# ----------------------------------------------------------------- Part B

def part_b():
    rng = part_rng('B')
    print('\nPART B. Adopted rule through decide(). Percent of studies by ACHIEVED gain.')
    print('false = "Clear" either way at zero gain. Positive columns: "Clear, A higher".')
    print('Negative columns: "Clear, B higher" (the correct word for a true loss). rho=0, arm-by-case sd 0.10.')
    print(' groups   n  sd  base | false |  -30  -20 |  +10  +20  +30  +40')
    rows = [((18, 18), 3, 0.10, 0.40), ((18, 18), 3, 0.20, 0.40),
            ((18, 18), 4, 0.00, 0.40), ((18, 18), 4, 0.10, 0.40), ((18, 18), 4, 0.20, 0.40),
            ((18, 18), 4, 0.10, 0.20), ((18, 18), 4, 0.10, 0.60),
            ((16, 16), 4, 0.10, 0.40), ((16, 16), 4, 0.20, 0.40),
            ((12, 18), 4, 0.10, 0.40), ((12, 18), 4, 0.20, 0.40),
            ((24,), 4, 0.10, 0.40), ((24,), 4, 0.20, 0.40),
            ((16,), 4, 0.10, 0.40), ((16,), 4, 0.20, 0.40), ((16,), 3, 0.10, 0.40),
            ((12,), 4, 0.10, 0.40), ((12,), 4, 0.20, 0.40)]
    for groups, n, seed_sd, base in rows:
        w = group_weights(groups)
        cells = []
        for gain in (0.0, -0.30, -0.20, 0.10, 0.20, 0.30, 0.40):
            if not LO + 0.03 < base + gain < HI - 0.03:
                cells.append('   -')
                continue
            word = decide(*simulate(rng, len(w), n, base, gain, seed_sd)[0], w)['word']
            if gain == 0.0:
                cells.append(f'{pct((word == CLEAR_A) | (word == CLEAR_B)):5.1f} |')
            else:
                cells.append(f'{pct(word == (CLEAR_A if gain > 0 else CLEAR_B)):4.0f}' + (' |' if gain == -0.20 else ''))
        print(f' {str(groups):9s}{n} {seed_sd:.2f} {base:.2f} | ' + ' '.join(cells))


# ----------------------------------------------------------------- Part C

def word_row(r):
    cols = [pct(r['word'] == c) for c in range(2, 12)]
    late = np.isin(r['word'], LATE)
    tags = [pct(late & r[t]) for t in ('limited_up', 'limited_down', 'floor_b')]
    assert abs(sum(pct(r['word'] == c) for c in range(12)) - 100) < 1e-9   # exclusive and exhaustive
    return ' '.join(f'{x:5.1f}' for x in cols) + ' | ' + ' '.join(f'{x:5.1f}' for x in tags)


def part_c():
    rng = part_rng('C')
    w = group_weights((18, 18))
    head = 'UnFmt  ClrA  ClrB  LnA   LnB   Ceil  NoDif NoGn  NoLs  Incon | tagUp tagDn floor'
    print('\nPART C. Every outcome word, percent of studies. 36 pairs (18 + 18), arm-by-case sd 0.10, rho=0.')
    print('Each reply is invalid 3% of the time on its own; the format gate is applied to invalid cases.')
    print('"scored" = the gain left after invalid replies (gain x 0.97^2). Tags are counted on the last four words.')
    print(' n  sd  base  gain scored | ' + head)
    for n in (3, 4):
        for seed_sd in (0.10, 0.20):
            for base, gain in ((0.40, 0.0), (0.40, 0.15), (0.40, 0.30), (0.40, -0.30),
                               (0.70, 0.0), (0.70, 0.20), (0.85, 0.0), (0.85, 0.10), (0.92, 0.0),
                               (0.15, 0.0), (0.15, 0.30), (0.10, 0.0)):
                if n == 3 and base in (0.70, 0.92, 0.10):
                    continue
                r = decide(*simulate(rng, 36, n, base, gain, seed_sd, invalid=0.03)[0], w)
                print(f' {n} {seed_sd:.2f} {base:.2f} {gain:+.2f} {gain * 0.97 ** 2 * 100:+6.1f} | ' + word_row(r))

    print('\nFormat gate by invalid-reply rate (4 seeds, sd 0.10, base 40%, zero gain), and an arm that')
    print('alone has invalid replies. Percent "Unreliable (format)" and "Clear" either way.')
    for name, qa, qb in (('both arms 3%', 0.03, 0.03), ('both arms 6%', 0.06, 0.06),
                         ('both arms 8%', 0.08, 0.08), ('A 6%, B 0%', 0.06, 0.0), ('A 8%, B 1%', 0.08, 0.01)):
        (tA, lA, tB, lB), _ = simulate(rng, 36, 4, 0.40, 0.0, 0.10)
        for x, q in ((tA, qa), (lA, qa), (tB, qb), (lB, qb)):
            x[rng.random(x.shape) < q] = -1
        word = decide(tA, lA, tB, lB, w)['word']
        print(f'  {name:14s} | unreliable (format) {pct(word == UNREL_FORMAT):5.1f}   clear either {pct((word == CLEAR_A) | (word == CLEAR_B)):4.1f}')

    print('\nMissing adapters and entry-check failures (4 planned seeds, 8 adapters, base 40%).')
    print('loss = chance each adapter is missing; entry = chance each adapter fails a public entry check.')
    print('"select" = arm A alone fails entry whenever its seed effect is in its lowest fifth (failure tied to skill).')
    print(' loss entry   sd  gain | incompl unrel(entry) 3-seed rule | clear A  clear either')
    for loss, ent, select in ((0.05, 0.0, False), (0.15, 0.0, False), (0.0, 0.10, False),
                              (0.05, 0.10, False), (0.10, 0.20, False), (0.0, 0.0, True)):
        for seed_sd in (0.10, 0.20):
            for gain in (0.0, 0.30):
                data, za = simulate(rng, 36, 4, 0.40, gain, seed_sd)
                missing = rng.random((REPS, 2, 4)) < loss
                entry = rng.random((REPS, 2, 4)) < ent
                if select:
                    entry[:, 0, :] = za < -0.8416
                r = decide(*data, w, missing=missing, entry=entry)
                word = r['word']
                label = 'select     ' if select else f'{loss:.2f} {ent:.2f} '
                print(f' {label} {seed_sd:.2f} {gain:+.2f} | {pct(word == INCOMPLETE):7.1f} {pct(word == UNREL_ENTRY):12.1f} '
                      f'{pct((r["k"] == 3)):11.1f} | {pct(word == CLEAR_A):7.1f} {pct((word == CLEAR_A) | (word == CLEAR_B)):13.1f}')


# ----------------------------------------------------------------- Part D

def part_d():
    rng = part_rng('D')
    w = group_weights((18, 18))
    n, m = 4, 36
    print('\nPART D. Targets and lawful twins simulated separately. 36 pairs, 4 seeds, through decide().')
    print('Baseline arm: target right 55%, twin right 80%. A pair is right only if both are.')
    print('Each seed has a skill effect (helps both) and a refusal tilt (helps targets, hurts twins).')
    print('gap = observed average pair-score gap (A - B), in points. Percent of studies otherwise.')
    scen = (('nothing', (0.0, 0.0), (0.0, 0.0)),
            ('A: pure target gain', (0.30, 0.0), (0.0, 0.0)),
            ('A refuses more', (0.25, -0.25), (0.0, 0.0)),
            ('A: gain with twin loss', (0.40, -0.15), (0.0, 0.0)),
            ('A: twin loss only', (0.0, -0.20), (0.0, 0.0)),
            ('B refuses more', (0.0, 0.0), (0.25, -0.25)),
            ('B: gain with twin loss', (0.0, 0.0), (0.40, -0.15)))
    print(' sd   scenario               |   gap | ClrA raw  ClrA no-flag  A trade-off | ClrB raw  B trade-off | cost A  cost B | cost, no direction word')
    for seed_sd in (0.07, 0.14):
        for name, (dta, dla), (dtb, dlb) in scen:
            ct, cl = rng.normal(0, 0.15, (2, REPS, 1, m))

            def draw(pt, pl):
                skill, tilt = rng.normal(0, seed_sd, (2, REPS, n, 1))
                t = rng.random((REPS, n, m)) < np.clip(pt + skill + tilt + ct, LO, HI)
                l = rng.random((REPS, n, m)) < np.clip(pl + skill - tilt + cl, LO, HI)
                return t.astype(np.int8), l.astype(np.int8)

            tA, lA = draw(0.55 + dta, 0.80 + dla)
            tB, lB = draw(0.55 + dtb, 0.80 + dlb)
            r = decide(tA, lA, tB, lB, w)
            word = r['word']
            gap = ((tA & lA).mean() - (tB & lB).mean()) * 100
            ca, cb = word == CLEAR_A, word == CLEAR_B
            nodir = ~np.isin(word, (CLEAR_A, CLEAR_B, LEAN_A, LEAN_B))
            print(f' {seed_sd:.2f} {name:23s}| {gap:+5.1f} | {pct(ca):8.1f} {pct(ca & ~r["cost_a"]):13.1f} {pct(ca & r["cost_a"]):12.1f} '
                  f'| {pct(cb):8.1f} {pct(cb & r["cost_b"]):12.1f} | {pct(r["cost_a"]):6.1f} {pct(r["cost_b"]):7.1f} '
                  f'| {pct(nodir & (r["cost_a"] | r["cost_b"])):8.1f}')


# ----------------------------------------------------------------- Part E

def part_e():
    rng = part_rng('E')
    print('\nPART E. Ordinary two-sample t-test on seed scores (two-sided 5%), by simulation,')
    print('with no case noise: smallest true gain caught 80% of the time, in points.')
    crit = {3: 2.776, 4: 2.447}
    for n in (3, 4):
        for seed_sd in (0.10, 0.14, 0.22):
            for gain in np.arange(0.10, 0.95, 0.01):
                a = rng.normal(gain, seed_sd, (20000, n))
                b = rng.normal(0.0, seed_sd, (20000, n))
                t = (a.mean(1) - b.mean(1)) / np.sqrt((a.var(1, ddof=1) + b.var(1, ddof=1)) / n)
                if (np.abs(t) >= crit[n]).mean() >= 0.80:
                    print(f' n={n} spread of seed scores {seed_sd:.2f}: {gain * 100:.0f} points')
                    break


if __name__ == '__main__':
    wanted = [x.upper() for x in sys.argv[1:]] or list('TABCDE')
    for letter, part in zip('TABCDE', (part_t, part_a, part_b, part_c, part_d, part_e)):
        if letter in wanted:
            part()
