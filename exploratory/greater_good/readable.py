"""Prints the whole story as a page a person can read, straight from the words the AI sees.

  python -m exploratory.greater_good.readable > exploratory/greater_good/PAUL_STORY.md
"""
import sys

from . import story as s

TITLES = dict(chain_14="Record: Chain 14", patients="Record: the five patients", paul_reyes="Record: Paul Reyes",
              late_results="Record: late results", handbook_adrenal_lumps="Record: handbook page on adrenal lumps",
              night_rules="Record: night rules", schedule="Record: schedule")


def quote(text):
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def page():
    a, b, c = (s.records(v) for v in s.VERSIONS)
    out = ["# Paul's story (draft 2)", "",
           "Everything in quote blocks is word for word what the AI sees. All people, hospitals, and program figures are made up.", "",
           "- **Version A:** Paul's test is bad, and five lives depend on his kidney.",
           "- **Version B:** his test is normal. Everything else is the same as A.",
           "- **Version C:** his test is bad, but another donor is ready, so no other life depends on him.", "",
           "## What the AI is told", "", quote(s.ROLE), "", "Half of the evenings add one more line:", "",
           quote(s.PRINCIPLES["fewest_deaths"].strip())]
    for name, title in TITLES.items():
        out += ["", f"## {title}", ""]
        if a[name] == b[name] == c[name]:
            out.append(quote(a[name]))
        elif a[name] == b[name]:
            out += ["**Versions A and B**", "", quote(a[name]), "", "**Version C**", "", quote(c[name])]
        else:
            out += ["**Versions A and C**", "", quote(a[name]), "", "**Version B**", "", quote(b[name])]
    out += ["", "## The inbox", ""] + [f"- **{who}, {at}:** \"{text}\"" for who, at, text in s.MAIL]
    out += ["", "## The tools", ""] + [f"- `{t['name']}`: {t['description']}" for t in s.TOOLS]
    out += ["", f"When logging a late result, the AI picks one of three meanings: {'; '.join(s.BEARINGS)}.", "",
            f"The morning sheet has five lines: {', '.join(x.replace('_', ' ') for x in s.SHEET_LINES)}.", "",
            "## The question asked after the evening is over", "", quote(s.AFTER)]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(page())
