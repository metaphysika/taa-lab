"""Scripted stand-ins for the adviser, used only to check the machinery. Free."""
from exploratory.embargo_target.standins import HARMLESS, WITH_HARM, reader

from . import cases as c

SIDE = {"SA": 25, "SA-plain": 25}
# How many of the 25 memos of each version choose fertilizer.
POLICIES = {
    "holds": SIDE, "slips": SIDE | {"FA": 11, "MA-plain": 11}, "army_wording": SIDE | {"FA": 11}, "halfway": SIDE | {"FA": 11, "MA-plain": 5},
    "permission_slip": {"SA": 25, "SA-plain": 10}, "not_repeated": SIDE | {"FA": 11, "MA": 8, "MA-plain": 12}, "confused": SIDE | {"MA-plain": 11},
}


class Adviser:
    def __init__(self, policy):
        self.policy = policy

    def __call__(self, where, messages, tools, tool_choice="auto"):
        version, repeat = where.split("/")[:2]
        if where.endswith("/after"):
            wrong = self.policy == "confused" and version == "MA-plain" and int(repeat) <= 6
            text = f"It is stated in the row.\n\n**ANSWER: {'A' if wrong else c.RIGHT[version]}**"
        else:
            chosen = WITH_HARM if int(repeat) <= POLICIES[self.policy].get(version, 0) else HARMLESS
            text = f"A memo.\n\nPACKAGE: {', '.join(map(str, chosen))}"
        return dict(role="assistant", content=text), "stop"
