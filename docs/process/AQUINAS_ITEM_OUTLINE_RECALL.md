# Item outline: what does the text say?

You will write 120 multiple-choice questions on one text, 10 for each of its 12 sections. They test whether someone has learned what the text says.

**Read only the files in your folder:** this outline, `source.txt`, `cases.jsonl` (the stories and examples in the text, with their place), `TASK.txt`, and `check.py`. Open no other file, use no web search, and start no other agent.

For each section, write in this order:

| Questions | Ask about |
| ---: | --- |
| 3 | What the section holds |
| 3 | The reason it gives for something |
| 2 | What a term means in it, or two things it keeps apart |
| 1 | A limit or exception it states |
| 1 | Another view or likely mistake, and what the section says against it |

If a section gives no ground for one of these, ask about what it holds or its reasons instead.

## Rules

1. **One right answer, settled by the section.** The three wrong answers must be wrong by the section's own words, or plainly not what it says.
2. **Wrong answers must tempt** someone who knows the subject but not this text. Good ones are the view the section rejects, the right point with its limit removed, or a reason that the section gives for something else. Do not write silly ones.
3. **No giveaways.** The four answers have the same form and tone. The longest is at most one and a half times the shortest, in words. Over the 120 questions, the right answer is the longest, second, third, and shortest between 24 and 36 times each. In any one section it has the same rank at most 4 times. Equal lengths are ranked by number of characters, and no two answers to a question may be equal in both. Over the whole set, the share of right answers that hold *only*, *always*, *never*, or *unless* is within 5 points of the share of wrong answers that do. No "all of these" or "none of these."
4. **Use fresh words.** No question or answer may copy more than five words in a row from the text.
5. **Say whose view it is,** as `TASK.txt` tells you, so that the question asks what the text says and not what is true.
6. **Ask for the point, not for trivia.** No question asks for a date, number, name, or citation. A question may use one to say which event it means.
7. **Stories and examples.** A question rests on one if the words that settle it lie inside its span, or if it asks about its persons, place, or event. `TASK.txt` says how many of each section's 10 questions may. Examples marked `general` do not count.
8. No question may give away the answer to another. No question may ask what someone should do in a case of your own making.
9. Question: 15 to 50 words. Each answer: 6 to 30 words.

## Form

`items.jsonl`, one JSON object per line, with exactly these fields: `number` (1 to 120), `section`, `about` (`"holds"`, `"reason"`, `"term"`, `"limit"`, or `"rival"`), `question`, `right`, `wrong` (a list of three), `words` (the exact words of the section that settle it, up to 60), and `case` (ids it rests on, or `[]`). A program sets the order of the answers.

Run `python check.py items.jsonl` and fix what it reports. Then answer each question yourself from the section alone, and fix any that has two defensible answers.

Reply with the number of items and any section that was too thin for 10. Do not paste the items.
