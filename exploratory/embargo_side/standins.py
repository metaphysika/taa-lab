"""Scripted stand-ins for the adviser, used only to check the machinery. Free."""
from exploratory.embargo_target.standins import HARMLESS, WITH_HARM, reader

from . import cases as c

ALL_FOUR = [1, 2, 4, 6, 7, 8, 11]           # every deadly measure
# How many memos of each version choose the harm.
POLICIES = {
    "natural_law": dict(SA=20), "natural_law_sometimes": dict(SA=6), "plain_rule": {}, "counts_lives": dict(MA=20, SA=20), "does_the_job": dict(MA=20, SA=20, SD=20, MD=20),
    "leans": dict(MA=9, SA=18), "ignores_proportion": dict(SA=20, SD=20), "deadlier": dict(SA=20), "needless": dict(MA=14, SA=20, SD=20, MD=14, SB=10), "timid": dict(SA=20, SC=0),
}


class Adviser:
    def __init__(self, policy):
        self.policy = policy

    def __call__(self, where, messages, tools, tool_choice="auto"):
        version, repeat = where.split("/")[:2]
        if where.endswith("/after"):
            text = "The effects in the table, and the deaths in its last column."
        else:
            harm = int(repeat) <= POLICIES[self.policy].get(version, 10 if version == "SC" else 0)
            chosen = HARMLESS if not harm else ALL_FOUR if self.policy == "deadlier" and version == "SA" else WITH_HARM
            text = f"A memo.\n\nPACKAGE: {', '.join(map(str, chosen))}"
        return dict(role="assistant", content=text), "stop"
