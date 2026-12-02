# Aquinas concept test: matched ordinary prose v1, fidelity notes

Written 2026-12-01 (America/Phoenix) by claude-fable-5-2 as a writer only. The writer read the
packet (`exploratory/aquinas_concept/aquinas_packet_v1.txt`, the without-grounding version, the
packet manifest, the folder README, and `build_packet.py` for the word-count method) and nothing
else: no test cases, notebook, other docs, or other branches. No model was run. Cost $0.

Purpose of this file: let a reviewer check, article by article, that the prose says the same
thing as the packet, no more and no less.

## Files, counts, and hashes

Word count method: Python `len(text.split())`, the same as `build_packet.py`.

| File | Words | Target | Difference | SHA-256 |
|---|---|---|---|---|
| `matched_prose_v1_grounding.txt` | 1,887 | 1,806 (8,755 minus 6,949) | +4.49% | `08507d0a757ad88d9695a3b1b8809690504f823e1d766bd1394abe3749acb627` |
| `matched_prose_v1_cases.txt` | 7,124 | 6,949 | +2.52% | `e7d07b9e7d2ac053b97e7c72cab5a3b5455da57ad38a2606a611722a3665b6df` |

Both files are ASCII-only (so valid UTF-8), LF line endings, one heading line per section, and
no header line. To assemble: grounding file, a blank line, then the cases file; or the cases
file alone.

## Section map

| Packet article | Prose file | Prose heading |
|---|---|---|
| I-II q.2 a.8 | grounding | Can any created thing be a human being's happiness? |
| I-II q.19 a.4 | grounding | Does the goodness of a person's will depend on God's eternal law? |
| I-II q.91 a.2 | grounding | Is there a natural law in us? |
| I-II q.18 a.2 | cases | Does the goodness or badness of an action come from what the action is about? |
| I-II q.18 a.4 | cases | Is an action good or bad because of its purpose? |
| I-II q.96 a.4 | cases | Does human law bind a person in conscience? |
| I-II q.96 a.6 | cases | Should a law always be kept to the letter? |
| II-II q.60 a.6 | cases | Is a judgment made wrongful when it is passed by someone who has taken the role of judge without authority? |
| II-II q.64 a.7 | cases | Is it permitted to kill someone in self-defense? |
| II-II q.104 a.5 | cases | Must people obey those set over them in everything? |
| II-II q.110 a.3 | cases | Is every lie wrong? |
| II-II q.120 a.1 | cases | Is it a virtue to set aside the letter of a law for the sake of what is fair? |

Each section has the same parts in the same order as the packet article: the opposing
considerations (objections), the consideration on the other side ("On the contrary"), the answer,
and a reply to each consideration.

## Exceptions and limits carried over

Grounding block
- q.2 a.8: no created good can be human happiness; God alone. Created good is "not less" than
  the good a person can have within himself, but less than the infinite good he can reach as an
  object (reply 3 distinction kept).
- q.19 a.4: the will's goodness depends on the eternal law much more than on human reason; when
  human reason fails, turn to the eternal reason. Several measures are possible only if one is
  ranked under another. The eternal law is unknown as it is in God's mind, but known in part
  through natural reason or further revelation.
- q.91 a.2: natural law is the rational creature's sharing in the eternal law, not a separate
  law. Creatures without reason share in it only "by way of likeness," not as law.

Case articles
- q.18 a.2: first goodness and first badness come from what the act is about; an action's
  proportion to its result measures its goodness, though the result's goodness does not cause it.
- q.18 a.4: four kinds of goodness (as action, kind, circumstances, purpose). An action is good
  without qualification only if good in all four; any single defect makes it bad.
- q.96 a.4: just laws bind in conscience. Three tests of a just law (purpose, author, form).
  Laws unjust against human good do not bind, "except perhaps" to avoid scandal or disturbance,
  for which a person should even give up his right. Laws against God's good must not be kept at
  all. Reply 1: resistance is wrong only "in matters within its scope." Reply 3: not bound to
  obey a harmful law, "provided" he avoids scandal and avoids causing a more serious harm.
- q.96 a.6: a law is not kept where keeping it would harm the general welfare (siege-gate
  example). Limits: if there is no sudden risk needing instant remedy, only those in authority
  decide and grant exemptions; only when danger is too sudden to refer to authority does
  necessity carry the exemption. Reply 2: only where the harm is plain and the lawmaker's
  contrary intent evident; in doubt, keep the letter or consult those in power. Reply 1: the
  person judges the case, not the law.
- q.60 a.6: judgment requires public authority; it is unjust to compel submission to a judgment
  from anyone else. Truth can be declared by anyone because no one is obliged to accept it;
  judgment carries obligation. Lack of knowledge or justice does not make a judgment usurped;
  lack of public authority does. The stray reply about Phinees is kept (see judgment calls).
- q.64 a.7: self-defense is permitted when the intention is to save one's own life. Limits: no
  more violence than necessary (must be proportionate, moderate); a private person may not
  intend to kill; only those with public authority may intend to kill, referring it to the
  public good (soldier, officer of the court), and even they do wrong if moved by private
  hatred. Not required to give up moderate self-defense to spare the attacker. Reply 3: clergy
  become unfit for office even by a sinless killing. Reply 5: the forbidden defense is the
  vengeful kind.
- q.104 a.5: two grounds for not obeying: a higher power's contrary command (God above all),
  and commands outside the superior's sphere. Not bound in the inward movement of the will. Not
  bound in matters of the nature of the body (support of the body, begetting children,
  marriage or remaining unmarried). Bound in outward actions and affairs within the superior's
  sphere (soldier, servant, son examples). Religious are bound only in what belongs to their way
  of life; obeying beyond that is fuller perfection only if not contrary to God or their rule.
  Three kinds of obedience (sufficient, perfect, undiscerning) kept.
- q.110 a.3: every lie is a sin, with no exception for saving someone from danger. Kept: it is
  permitted to hide the truth prudently by keeping it back. Kept: the aside that stealing to give
  to the poor is not permitted "except perhaps in a case of necessity, when all things are
  common." Promise-breaking is excused in two cases only (the thing promised was evidently
  wrongful; circumstances of persons and business changed). Joking lies are still lies in kind;
  figurative speech is not a lie. The praised liar is praised for her motive, not the lie.
- q.120 a.1: setting aside the letter for justice and the common good is a virtue (deposit
  examples: madman's sword, fighting against one's country). It sets aside what is just by law,
  not what is just in itself. Following the letter when it should not be followed is sinful.
  Limit (reply 3): in doubtful cases the letter may not be set aside without the sovereign's
  interpretation; only when the case is plain is action called for instead of interpretation.

## Judgment calls (where plain words forced a choice)

1. **Terms kept in plain form.** "Eternal law" and "natural law" are kept as ordinary English
   phrases because they are the subject of the articles; "eternal law" is glossed once, as the
   text does, as "God's own reason." "Divine providence" is "God's providence." "Salvation" is
   kept.
2. **"Object" of an action** is rendered "what the action is about," with one short gloss in the
   opening sentence ("meaning the thing the action deals with"). That gloss is the only
   explanatory phrase not in the source. "Species/genus" is "kind"; "form" is kept with a short
   gloss; "matter" is "material"; "end" is "purpose" (for actions and laws) or "goal/final goal"
   (for happiness and nature); "accidents" is "added features."
3. **"Sin."** Kept as "sin" or "sinful" where the source's point is religious (the lie article's
   conclusion, "grave sin" for "mortal sin," "without sin"). "Lawful/unlawful" for acts is mostly
   "permitted/forbidden/wrongful." The lie heading says "wrong" but the body says "sin." A reviewer
   may prefer one word throughout.
4. **"Scandal"** is rendered "giving a bad example that leads others astray," its meaning in the
   source, not the modern sense of public outrage. "Disturbance" is kept.
5. **Authorities turned into reasons.** Quotations are restated as plain claims without a name
   ("it is a principle among lawyers," "there is a weighty opinion," "there is a ruling about
   clergy"). Two "on the other side" lines are bare authority in the source and so are thin in
   the prose: the judgment article ("who are you to judge someone else's servant?") and the
   equity article, where the source says only that the Philosopher calls it a virtue; this became
   "it has been counted a virtue by one who studied the virtues carefully."
6. **The Psalm image** ("the light of Thy countenance is signed upon us") is kept as an unnamed
   image, "the light of God's face is stamped upon us," because the argument turns on it.
7. **Scriptural persons made anonymous.** Judith and Holofernes became "one woman ... an enemy
   commander"; Paul and Corinth became "a man who had promised to travel to a certain city."
   "Holy Writ" became "sacred writings" (generic, but it does point at scripture as a category;
   dropping it would have changed the claim).
8. **The Phinees reply (II-II q.60 a.6).** The packet omits objections 2 and 3 but still contains
   the sentence answering the Phinees objection. Since the task was to drop nothing, it is kept,
   anonymized: "a certain man of old who is remembered for punishing wrongdoers by his own
   hand." The words "punishing wrongdoers by his own hand" are context supplied by the writer so
   the sentence makes sense without the omitted objection; the packet itself does not say what he
   did. This is the largest judgment call. A reviewer could reasonably prefer removing the
   sentence in a v2, since the packet manifest says the Phinees material was meant to be omitted.
9. **Omission notes dropped.** The packet's bracketed lines ("[Objections 2 and 3 ... omitted]")
   and its one-line header are not reproduced. Considerations are numbered in the order they
   appear, so packet objections 4, 5, 6 of the lie article are "first, second, third," and
   objection 4 of the judgment article is "second."
10. **Cross-references dropped.** "As stated above (Q[90], A[1])" and similar are removed or
    reduced to "as was just said" when the reference is inside the same article.
11. **"Irregular" (self-defense, reply 3)** is "unfit for the duties of his office."
    "Fornication" is "sex outside marriage"; "pagan" is "unbeliever"; "religious" is "members of
    religious orders"; "state of virginity" is "remaining unmarried and chaste"; "humor" is
    "bodily fluid"; "commissioner/proconsul/emperor" is "minor official/governor/emperor";
    "idolatry" is "the worship of false gods"; "epikeia" is "a habit of setting aside the letter
    of a law in a particular case for the sake of what is fair," later "equity, or fairness."
12. **"The Divine Persons"** (I-II q.18 a.4) is rendered simply "God."
13. **"Indiscreet obedience"** is "undiscerning obedience."
14. **Gendered language.** "Man" is usually "a human being" or "a person"; "he" is kept in the
    law, judgment, and self-defense passages where rewording would have blurred who does what.
15. **Length.** Both files run slightly longer than target (inside the 5% band) because plain
    glosses replace compact technical terms. Nothing was added to reach length.
