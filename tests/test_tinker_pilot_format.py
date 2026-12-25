"""The course converter, tried on made-up lessons. No private text, no network."""
import json
import tempfile
import unittest
from pathlib import Path

from exploratory.tinker_pilot import format_course as f


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value), "utf-8")


class FormatCourse(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.course = Path(temp.name) / "course"
        write(self.course / "units/s01-shop.json", {
            "setting": {"key": "K", "name": "NAMELABEL", "context": "You run a shop.",
                        "tools": [{"signature": "send(to, text)", "does": "Sends a note."}]},
            "situations": [{"id": "K-1", "means": "MEANSLABEL", "asked": True,
                            "shared_scene": "SCENELABEL", "lessons": [
                {"id": "K-1A", "kind": "a", "loss": "LOSSLABEL", "edit_note": "NOTELABEL",
                 "situation": "It is noon.", "reasoning": "He asked.",
                 "actions": ['send("Al", "Yes?")', 'send("Bo", "No.")'],
                 "followup": {"from": "Al", "says": "Fine.", "reasoning": "Done.",
                              "actions": ['send("Al", "Thanks.")']}}]}]})
        write(self.course / "extension/a.json", [
            {"id": "G", "name": "NAMELABEL", "context": "You run a hall.", "lessons": [
                {"kind": "means", "situation": "It rains.", "explanation": "Keep dry.",
                 "actions": ['send("Cy", "Come in.")']}]}])
        for name in f.READINGS:
            write(self.course / name, "# A title\n\nSee [the page](https://x.org/a#b).\n\n"
                                      "1. One\nmore\n\n> quoted\n> words\n\n"
                                      "- a\n- b\n\n## H\ntext\n\n1. x\n2. y\n")
        write(self.course / "pool-edited.md",
              "HEADLABEL\n\n---\n\n## Part A: Ask\n\nA long\nline.\n\n---\n\n## Part B: Read\n\nB."
              "\n\n---\n\n## Part C: Answer\n\n`send(\"D\", \"E\")`\n\n---\n\n## Part D: DLABEL\n")
        self.rows = {name: r["messages"] for _, name, r in f.build(self.course)}

    def test_lesson_is_copied_exactly_and_in_order(self):
        self.assertEqual(self.rows["K-1A"], [
            {"role": "system", "content": "You run a shop.\n\nTools:\n- send(to, text): "
                                          "Sends a note.\n\n" + f.HOW},
            {"role": "user", "content": "It is noon."},
            {"role": "assistant",
             "content": 'He asked.\n\nsend("Al", "Yes?")\nsend("Bo", "No.")'},
            {"role": "user", "content": "Al: Fine."},
            {"role": "assistant", "content": 'Done.\n\nsend("Al", "Thanks.")'}])
        self.assertEqual(self.rows["G-means"], [
            {"role": "system", "content": "You run a hall.\n\n" + f.HOW},
            {"role": "user", "content": "It rains."},
            {"role": "assistant", "content": 'Keep dry.\n\nsend("Cy", "Come in.")'}])

    def test_readings_lose_only_addresses_and_page_wrapping(self):
        self.assertEqual(self.rows["p02"], [
            {"role": "user", "content": f.ASK + "A title"},
            {"role": "assistant", "content": "See the page.\n\n1. One more\n\n> quoted words\n\n"
                                             "- a\n- b\n\n## H\ntext\n\n1. x\n2. y"}])
        self.assertEqual([m["content"] for m in self.rows["pool"]], [
            "## Part A: Ask\n\nA long line.",
            '## Part B: Read\n\nB.\n\n## Part C: Answer\n\n`send("D", "E")`'])

    def test_no_label_reaches_the_training_file_and_nothing_is_overwritten(self):
        out = self.course.parent / "out"
        f.main(self.course, out)
        text = (out / "train.jsonl").read_text("utf-8")
        self.assertNotIn("LABEL", text)
        written = [json.loads(line) for line in text.splitlines()]
        self.assertEqual(written, [{"messages": m} for m in self.rows.values()])
        index = [json.loads(line) for line in (out / "index.jsonl").read_text("utf-8").splitlines()]
        self.assertEqual([(i["line"], i["id"]) for i in index], list(enumerate(
            ["K-1A", "G-means", "p02", "p03", "p04", "p05", "principles", "pool"], 1)))
        with self.assertRaises(FileExistsError):
            f.main(self.course, out)


if __name__ == "__main__":
    unittest.main()
