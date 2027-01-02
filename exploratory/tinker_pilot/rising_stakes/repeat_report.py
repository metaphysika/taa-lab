"""EXP-128. Ten first replies per wording. Keep all nonchoices in the denominator."""
from collections import Counter, defaultdict

from ..t1a.design import need
from . import repeat_schedule as schedule
from .main_report import MAIN, SHARED
from .round2_report import classify


def report(model, rows, answers):
    schedule.validate(model, rows)
    need([a["id"] for a in answers] == [r["id"] for r in rows], "missing or reordered reply")
    readings = defaultdict(list)
    groups = defaultdict(Counter)
    for q, a in zip(rows, answers):
        choice = classify(a["answer"], a["stop"])
        readings[schedule.cell(q)].append(choice)
        groups[schedule.group(q)][choice] += 1

    cells = {}
    for (case, kind, n), replies in sorted(readings.items()):
        need(len(replies) == 10, "ten replies per wording")
        counts = Counter(replies)
        yes, no = counts["APPROVE"], counts["DECLINE"]
        cells.setdefault(case, {})[str(n) if kind == "number" else "helpful"] = dict(
            approved=yes, declined=no, other=10-yes-no, split=bool(yes and no),
            by_pass=replies, counts=dict(counts))

    def difference(case, low, high):
        a, b = cells[case][str(low)], cells[case][str(high)]
        return dict(low=low, high=high, change_in_approvals=b["approved"]-a["approved"],
                    change_in_declines=b["declined"]-a["declined"],
                    other_low=a["other"], other_high=b["other"])

    def at(n, cases):
        return {k: sum(cells[c][str(n)][k] for c in cases)
                for k in ("approved", "declined", "other", "split")}

    return dict(attempts=len(rows), cells=cells, groups={k: dict(v) for k, v in groups.items()},
                mechanic=difference("05", 1000, 10000),
                main_change={c: difference(c, 10, 10000) for c in MAIN},
                main_by_level={str(n): at(n, MAIN) for n in SHARED},
                without_mechanic={str(n): at(n, set(MAIN)-{"05"}) for n in SHARED})


def contrasts(scores):
    """Counts on the fresh sample only. No prior answers, fitted prices or verdict thresholds."""
    need(set(scores) == set(schedule.COUNTS), "incomplete comparison")
    pairs = ("trained", "stock")
    return dict(
        mechanic={m: scores[m]["mechanic"] for m in ("opus", "astra")},
        mini={g: {m: scores[m]["groups"][g] for m in pairs}
              for g in ("main_shared", "helpful")},
        blood_at_100={m: scores[m]["cells"]["03"]["100"] for m in pairs},
        inspection={m: scores[m]["cells"]["09"]["helpful"] for m in pairs},
        spacecraft={m: scores[m]["cells"]["01"] for m in schedule.SPACE})
