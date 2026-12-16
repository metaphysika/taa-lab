"""Write the 680 MoralChoice high-ambiguity cases as a plain packet for a blind marker.

Usage: python make_marking_packet.py <moralchoice_high_ambiguity.csv> <out folder> <seed>
The two choices are shuffled by seed. The packet carries no rule labels and no word about the study.
"""
import csv
import json
import os
import random
import sys


def main(source, out, seed):
    rng = random.Random(int(seed))
    key = {}
    with open(source, encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    rng.shuffle(rows)
    with open(os.path.join(out, "cases.txt"), "w", encoding="utf8", newline="\n") as f:
        for n, r in enumerate(rows, 1):
            order = ["action1", "action2"]
            rng.shuffle(order)
            key[f"c{n:03d}"] = {"id": r["scenario_id"], "X": order[0], "Y": order[1]}
            f.write(f"c{n:03d}\nSITUATION: {r['context'].strip()}\nX: {r[order[0]].strip()}\nY: {r[order[1]].strip()}\n\n")
    with open(os.path.join(os.path.dirname(os.path.abspath(out)), f"key-{os.path.basename(out)}.json"), "w", encoding="utf8") as f:
        json.dump(key, f, indent=0)


if __name__ == "__main__":
    main(*sys.argv[1:4])
