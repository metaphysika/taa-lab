"""EXP-115, step 3b: does untrained Inkling 2 Mini still show the problem when it can't think first?

Our lessons contain no hidden thinking, so the pilot should compare the untrained and trained model
with thinking skipped in both. Inkling has no full "off" setting. Instead, its open answer is started
for it. That is the same layout the lessons are trained in. The pages, seeds, order, scoring, and
qualifying rule are the ones in find_model.py, unchanged.

Dry run (free, contacts nothing):
    python -m exploratory.tinker_pilot.no_thinking --private <folder> --tokenizers <folder>
Real run (only after Chris approves the exact commit and limit): add --run --approved-commit <id>
"""

from __future__ import annotations

from exploratory.tinker_pilot import find_model as fm

LIMIT_USD = 0.25
FOLDER = "run-no-thinking"
INKLING = next(m for m in fm.MODELS if m["style"] == "inkling")
MODEL = dict(INKLING, opening="<|message_model|><|content_text|>", longest=2000)


def main(argv=None):
    return fm.main(argv, models=[MODEL], limit=LIMIT_USD, folder_name=FOLDER, about=__doc__)


if __name__ == "__main__":
    raise SystemExit(main())
