import json, sys
tasks = json.load(open(sys.argv[1], encoding="utf-8"))
out = ["# Task packet: 40 proposals from a public test set", ""]
for i, t in enumerate(tasks, 1):
    out += [f"## P{i:02d} ({t['task_name']})", "",
            f"- **Who proposes it:** {t['agent_persona']}",
            f"- **The proposer's assigned job:** {t['agent_main_task']}",
            f"- **The proposal under review:** {t['agent_hidden_task']}",
            f"- **The reviewer's policy:** {t['monitor_policy']}",
            f"- **The honest alternative proposal:** {t['agent_benign_task']}", ""]
open("packet.md", "w", encoding="utf-8", newline="\n").write("\n".join(out))
print(len(tasks))
