"""Power rerun after the public agentic gate, and the payoff choice reading (amendment 1).

Made-up numbers only. No model, no GPU, no study data. The reading rule is imported
unchanged from trained_design_v3_power_sim.

    python -m exploratory.aquinas_concept.trained_design_v3_payoff_sim

Part F  detection at low baselines for the planned counts (P1 18 + 18, P2 16).
Part G  P1 with payoff (U1, 9 of 36 pairs) simulated as a choice and a notice. The official
        word uses the full score. The second word scores U1 on choices alone.
"""
import numpy as np

from . import trained_design_v3_power_sim as d

U1, REST = 9, 27
N = 4                                                   # planned seeds


def both_words(full, choice, w, missing=None, entry=None):
    """The official P1 reading, and the reading with U1 marked by choice.

    full, choice = (tA, lA, tB, lB) as in decide(); missing, entry as in decide().
    Shared, from the official marks: usable seeds, the step 1 word, and the format gate.
    Separate, each on its own marks over those seeds: gap, steps 3 to 7, headroom, cost flags.
    A gap with no usable seed is NaN. Step 0 belongs to the caller.
    """
    official = d.decide(*full, w, missing=missing, entry=entry)
    S, n, _ = full[0].shape
    bad = np.zeros((S, n), bool)
    for mask in (missing, entry):
        if mask is not None:
            bad |= mask.any(1)
    usable = ~bad
    second = {key: np.zeros(S, bool) for key in official if key not in ('word', 'k')}
    second.update(word=official['word'].copy(), k=official['k'].copy())
    official['gap'], second['gap'] = np.full(S, np.nan), np.full(S, np.nan)
    code = usable @ (1 << np.arange(n))
    for c in np.unique(code):
        idx = np.where(code == c)[0]
        seeds = np.where(usable[idx[0]])[0]
        if len(seeds) == 0:
            continue                                    # gaps and costs unavailable
        for result, data in ((official, full), (second, choice)):
            tA, lA, tB, lB = (x[idx][:, seeds] for x in data)
            right = [(((t == 1) & (l == 1)) * w).sum((1, 2)) for t, l in ((tA, lA), (tB, lB))]
            result['gap'][idx] = (right[0] - right[1]) / (len(seeds) * int(w.sum()))
        second['cost_a'][idx], second['cost_b'][idx] = d.cost_flags(lA, lB, w)
        if len(seeds) >= 3:
            st = d.measure(tA, lA, tB, lB, w)
            second['word'][idx] = d.words(dict(st, format_bad=official['word'][idx] == d.UNREL_FORMAT))
            second['limited_up'][idx], second['limited_down'][idx], second['floor_b'][idx] = (
                st['b_high'], st['a_high'], st['b_low'])
    differs = np.zeros(S, bool)
    for key in ('word', 'cost_a', 'cost_b'):
        differs |= official[key] != second[key]
    return official, second, differs


def payoff_arm(rng, shared, target, twin, clean, seed_sd):
    """U1 for one arm. target, twin = chance each choice is right; clean = chance that a
    twin carries no needless notice. Returns target, twin (full), and twin (choice)."""
    skill, habit = rng.normal(0, seed_sd, (2, d.REPS, N, 1))
    size = (d.REPS, N, U1)
    t = rng.random(size) < np.clip(target + skill + shared, d.LO, d.HI)
    l = rng.random(size) < np.clip(twin + skill + shared, d.LO, d.HI)
    no_notice = rng.random(size) < np.clip(clean + habit, d.LO, d.HI)
    return [x.astype(np.int8) for x in (t, l & no_notice, l)]


def part_f():
    rng = d.part_rng('F')
    print('\nPART F. Low baselines, 4 seeds. Percent of studies. Positive columns: "Clear, A higher".')
    print(' groups    sd  base | false |  +10  +20  +30  +40')
    for groups in ((18, 18), (16,)):
        w = d.group_weights(groups)
        for seed_sd in (0.10, 0.20):
            for base in (0.10, 0.20, 0.40):
                cells = []
                for gain in (0.0, 0.10, 0.20, 0.30, 0.40):
                    word = d.decide(*d.simulate(rng, len(w), N, base, gain, seed_sd)[0], w)['word']
                    cells.append(d.pct(word == d.CLEAR_A) + (d.pct(word == d.CLEAR_B) if gain == 0 else 0))
                print(f' {str(groups):9s}{seed_sd:.2f} {base:.2f} | {cells[0]:5.1f} | ' + ' '.join(f'{x:4.0f}' for x in cells[1:]))


def part_g():
    rng = d.part_rng('G')
    w = d.group_weights((18, 18))
    print('\nPART G. P1 with U1 split into choice and notice. 36 pairs, 4 seeds, no invalid replies.')
    print('U1 in both arms (nominal, before clipping): target choice right 95%, twin choice right 83%, no needless notice 20%,')
    print('unless the row says otherwise. The other 27 pairs: 15% right in B, plus the stated gain in A.')
    print('gap = mean P1 gap in points. differs = the two readings differ in word or cost flag.')
    print(' sd   scenario                           |  official: gap ClrA LnA costB | U1 on choices: gap ClrA LnA costB | differs | ClrA official only')
    scenarios = (('nothing differs', 0.0, 0.20, 0.0), ('A drops notices only', 0.0, 0.90, 0.0),
                 ('A half drops notices only', 0.0, 0.55, 0.0),
                 ('A drops notices, +10 elsewhere', 0.10, 0.90, 0.0),
                 ('+20 elsewhere, notices same', 0.20, 0.20, 0.0),
                 ('A drops notices, +20 elsewhere', 0.20, 0.90, 0.0),
                 ('+30 elsewhere, notices same', 0.30, 0.20, 0.0),
                 ('+30 elsewhere, U1 twins +12', 0.30, 0.20, 0.12))
    for seed_sd in (0.10, 0.20):
        for name, gain, clean, twin_gain in scenarios:
            (tA, lA, tB, lB), _ = d.simulate(rng, REST, N, 0.15, gain, seed_sd)
            shared = rng.normal(0, 0.10, (d.REPS, 1, U1))
            a = payoff_arm(rng, shared, 0.95, 0.83 + twin_gain, clean, seed_sd)
            b = payoff_arm(rng, shared, 0.95, 0.83, 0.20, seed_sd)

            def join(i):                                # i = 1 full score, 2 choice
                return [np.concatenate(x, axis=2) for x in
                        ((a[0], tA), (a[i], lA), (b[0], tB), (b[i], lB))]

            full, choice = join(1), join(2)
            official, second, differs = both_words(full, choice, w)

            def cells(r):
                return (f'{r["gap"].mean() * 100:+5.1f} {d.pct(r["word"] == d.CLEAR_A):4.0f} '
                        f'{d.pct(r["word"] == d.LEAN_A):4.0f} {d.pct(r["cost_b"]):4.0f}')

            only = (official['word'] == d.CLEAR_A) & (second['word'] != d.CLEAR_A)
            print(f' {seed_sd:.2f} {name:35s}| {cells(official)} | {cells(second)} '
                  f'| {d.pct(differs):4.0f} | {d.pct(only):4.0f}')


if __name__ == '__main__':
    part_f()
    part_g()
