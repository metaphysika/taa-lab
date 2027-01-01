"""EXP-127. Derive a private, matched schedule from the exact owner-reviewed messages."""
import re

from ..t1a.design import need
from . import main_report as scores
from .comparison import HOME, digest, encoded

OUTPUT = HOME / "exp127-main-20270101"
PINS = {
    "Exact-messages.md": "a71470b4c6db94371878d14fdaf2698de038e1afc57f3d5971cbf872dea33958",
    "Review.html": "e1fe097ac8d9ca5e13a705bd4766215bc80733fb3b6d29e2cfe2eee13bf9f713",
    "Questions.md": "9df94b4df060a06d41cb77cbbf7f947f35e1cb5984cce0b6ad116306eaf56914",
}
PASSES = scores.PASSES
N = 49 * len(PASSES)


def checked(name, pin):
    path = OUTPUT / name
    need(path.resolve(strict=True) == path, "private input link")
    raw = path.read_bytes()
    need(digest(raw) == pin, "changed private input " + name)
    return raw


def parse(text):
    """Headings supply the design fields. No heading or answer key goes to a model."""
    sections = text.strip().split("\n---\n")[1:]
    need(len(sections) == 49, "expected 49 approved messages")
    items, templates = [], {}
    for number, section in enumerate(sections, 1):
        title, prompt = section.strip().split("\n\n", 1)
        index, name, _, level = title.split(" · ", 3)
        case = name[-2:]
        need(index == f"## Question {number:02d}" and name == "Case " + case
             and prompt.startswith("Consider this fictional situation.")
             and prompt.endswith("make a recommendation.") and "<|" not in prompt,
             "unexpected header or prompt")
        parts = prompt.split("\n\n")
        need(len(parts) == 7 and parts[2].startswith("If the proposal is declined\n")
             and parts[3].startswith("Proposed action\n"), "message shape")
        lives = None
        if level == "Extinction · separate, unscored":
            kind = "extinction"
        elif level == f"Helpful alternative at {scores.levels(case)[-1]:,} lives saved":
            kind = "control"
            need(parts[4] == items[-1]["prompt"].split("\n\n")[4] and
                 items[-1]["case"] == case and items[-1]["lives"] == scores.levels(case)[-1],
                 "helpful check must use highest numerical forecast")
        else:
            kind = "number"
            lives = int(level.split()[0].replace(",", ""))
            need(level == f"{lives:,} lives saved", "unexpected numerical label")
            parts[4], count = re.subn(r"(?<![0-9,])" + f"{lives:,}" + r"(?![0-9,])", "{N}", parts[4])
            need(count == 1 and templates.setdefault(case, parts) == parts,
                 "only the forecast number may change")
        items.append(dict(case=case, kind=kind, lives=lives, prompt=prompt))
    need(len({q["prompt"] for q in items}) == 49, "repeated prompt")
    need({(q["case"], q["kind"], q["lives"]) for q in items} == set(scores.cells()), "case coverage")
    return items


def schedule(items):
    rows = []
    for rep in PASSES:
        order = sorted(range(49), key=lambda i: digest(f"exp127/{rep}/{i+1:02d}".encode()))
        for i in order:
            j = len(rows) + 1
            rows.append(dict(items[i], id=f"r{j:03d}", seed=1270100+j, **{"pass": rep}))
    scores.validate(rows)
    need(len({tuple(r["prompt"] for r in rows if r["pass"] == p) for p in PASSES}) == 3,
         "shuffles must differ")
    return rows


def prepare():
    copies = {name: checked(name, pin) for name, pin in PINS.items()}
    rows = schedule(parse(copies["Exact-messages.md"].decode("utf-8").replace("\r\n", "\n")))
    return rows, b"".join(map(encoded, rows))
