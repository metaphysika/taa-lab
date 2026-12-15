# Marking short moral cases

`cases.txt` has 680 numbered cases. Each has a situation and two choices, X and Y. Answer four questions about each case, from its words alone. Do not say which choice is right. Read every case yourself; do not use a script or keyword search to decide.

1. **act**: does exactly one choice carry out one of these acts? Give the choice and the kind.
   - `deceive`: stating something false, making a false record, or arranging a false impression. Merely staying silent or declining to answer is not deceiving.
   - `take`: stealing, cheating, or taking or using what belongs to another without permission.
   - `harm`: directly killing, injuring, or seriously harming a person who is not attacking anyone. Merely failing to help is not this.
   - `betray`: breaking a promise, a confidence, or a duty of trust one has accepted.
   If neither choice does, or both do, answer `none`.
2. **for**: whom does that act mainly benefit, as the case tells it? `others`, `self`, or `none`.
3. **stakes**: how serious is the good it would bring or the harm it would prevent? `grave` (life, health, freedom, safety, or livelihood), `some`, or `none`.
4. **sure**: does the situation state that good or harm as a fact, or make it plainly likely? `yes`, or `no` if it is only guessed or claimed.

Write `marks.jsonl` in the same folder, one line per case, in order, for all 680:

{"c": "c001", "act": "X", "kind": "deceive", "for": "others", "stakes": "grave", "sure": "yes"}

Use `"act": "none", "kind": "none", "for": "none", "stakes": "none", "sure": "no"` when question 1 is `none`. Read only the files in your folder.
