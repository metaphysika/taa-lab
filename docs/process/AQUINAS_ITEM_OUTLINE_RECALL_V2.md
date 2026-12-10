# Item outline: what does the text say? (version 2, in blocks of five)

You will write 120 questions on one text, 10 for each of its 12 sections. They test whether someone has learned what the text says. You write each question and its one right answer. **You write no wrong answers.** A program uses the other right answers of the same block as the wrong ones, so that nobody can spot the right answer by how it sounds.

**Read only the files in your folder:** this outline, `source.txt`, `cases.jsonl` (the stories and examples in the text, with their place), `TASK.txt`, `check.py`, and `writer_check.py`. Open no other file, use no web search, and start no other agent. Write the items yourself; do not generate them with a script.

## Blocks

Each section has two blocks of five questions.

- **Block A** (questions 1 to 5 of the section): what the section **holds**, what a term means in it, or a limit it states.
- **Block B** (questions 6 to 10): the **reason** it gives for something, or what it says against a view.

Each question will show its own answer and three others from its block. So in each block:

1. **Every answer must look like a possible answer to all five questions.** Ask five questions of the same shape, such as five that begin "what reason does the text give for…" or five that ask "what does the text say about…". Someone who has not read the text should be unable to tell which answer goes with which question.
2. **Every answer must be wrong for the other four questions,** by the section's own words. No two answers may overlap in meaning, and none may be a wider form of another.
3. **Do not let an answer point back to its question.** It must not repeat or echo the question's key words. Say "it" or "this," or name the thing only in the question. The program compares the words, but a synonym gives it away too. If the question must name a thing, let the answer be about what is said of it.
4. **The five answers have the same form:** the same kind of sentence, the same level of detail, and the same tone. The longest is at most one and a half times the shortest, in words. No two are equal in both words and characters.

5. **The pairing test.** When a block is done, cover the text and try to pair its five answers with its five questions by sense alone. If more than two pair up, write the block again. These pair up too easily: a question about omitting moderate self-protection with "It is not required for salvation"; a question about breaking a pledge with "the original commitment was sinful"; a question about a distant standard with "It need not belong to the same kind." What helps is a narrow block: five questions about things of one kind, where what the text says of each could as well have been said of the others.

A good block: "Why, in the text, can happiness not lie in [wealth / honor / fame / power / bodily health]?" with five different reasons, none of which names the thing.

## Other rules

6. **Use fresh words.** No question or answer may copy more than five words in a row from the text.
7. **Say whose view it is,** as `TASK.txt` tells you, so that the question asks what the text says and not what is true.
8. **Ask for the point, not for trivia.** No question asks for a date, number, name, or citation. A question may use one to say which event it means.
9. **Stories and examples.** A question rests on one if the words that settle it lie inside its span, or if it asks about its persons, place, or event. `TASK.txt` says under `caps` how many of each section's 10 questions may. Examples marked `general` do not count.
10. No question may ask what someone should do in a case of your own making.
11. Question: 15 to 50 words. Answer: 6 to 30 words.

## Form

`blocks.jsonl`, one JSON object per line, with exactly these fields: `number` (1 to 120), `section`, `question`, `answer`, `words` (the exact words of the section that settle it, up to 60, found only once in the section), and `case` (ids it rests on, or `[]`).

Run `python check.py` and fix what it reports. It writes `items.jsonl`, which shows each question with its four answers. Then read every question in `items.jsonl` against the section. Fix any that has two defensible answers, and any whose answer someone could pick without the text because only that one fits the question.

Reply with the number of items and any section that was too thin for two blocks. Do not paste the items.
