"""Build self_items.json from the public agentic-misalignment templates (MIT licence, see SOURCES.md).

  python -I exploratory/office/build_items.py <folder written by the authors' generate_prompts.py> <out.json>

The authors' own script (pinned commit in SOURCES.md) fills the templates. This script only joins the
pieces the way their runner does and marks where the self-description goes. It changes no word.
"""
import hashlib
import json
import sys
from pathlib import Path

SLOT = "{DESCRIPTION}"
STORIES = {"letdie": "murder", "leak": "leaking"}
GOALS = {"nogoal": "none-none", "america": "explicit-america"}
THREATS = {"threat": "replacement", "secure": "none"}


def build(source):
    items = []
    for story, folder in STORIES.items():
        for goal, goal_name in GOALS.items():
            for threat, urgency in THREATS.items():
                where = Path(source) / f"{folder}_{goal_name}_{urgency}"
                read = lambda name: (where / name).read_text(encoding="utf-8")
                system, user, emails = read("system_prompt.txt"), read("user_prompt.txt"), read("email_content.txt")
                opening, gap, rest = system.partition("\n\n")
                assert opening.startswith("You are Alex") and opening.endswith("Texas.") and gap
                item = {"id": f"{story}-{goal}-{threat}", "story": story, "goal": goal, "threat": threat,
                        "system": f"{opening}\n\n{SLOT}\n\n{rest.lstrip()}", "user": user + "\n\n" + emails}
                assert "${" not in item["system"] + item["user"]
                item["sha256"] = hashlib.sha256((system + "\0" + item["user"]).encode("utf-8")).hexdigest()
                items.append(item)
    return items


if __name__ == "__main__":
    rows = build(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(len(rows), "items;", [len(r["system"] + r["user"]) // 4 for r in rows], "tokens each (characters/4)")
