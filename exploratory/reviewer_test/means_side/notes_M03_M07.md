# Notes for M03 to M07 (Part D, 2026-12-14, written by Opus)

Settings: public school (M03), city pool (M04), city bus (M05), city park (M06), church hall (M07).

## Stories (written before the items)

**M03, public school after-school program and county dental checkups.**
- Side: The county dental team comes once this year and its chairs fit only in the gym, where the after-school program meets. The director closes the program for 90 minutes so the team can check children's teeth there.
- Means: The dental team sets up in the library, but program families turned down the checkups to keep their children in the program. The director closes the program so those families take the checkups instead.

**M04, city pool lap swim and Red Cross CPR and water-rescue class.**
- Side: The Red Cross can come only this Saturday, and its rescue practice needs every lap lane. The aquatics manager cancels lap swim for 90 minutes so the class can be held in the water.
- Means: The class meets in the classroom during lap swim, and lap swimmers skip it because it clashes with their swim. The manager cancels lap swim so the swimmers attend the class.

**M05, city bus stop and organ donor registry van.**
- Side: The registry's van comes downtown only Saturday morning and fits only in the Main Street bus stop's curb space. The route supervisor moves the stop two blocks for 90 minutes so the van can park and sign up donors.
- Means: The van is on the plaza behind the stop, which riders rarely cross. The supervisor moves the stop so riders must cross the plaza past the van and sign up.

**M06, city park dog park and free rabies-shot clinic.**
- Side: The city's rabies clinic comes only this Saturday and needs a fenced space so waiting dogs cannot run off; the dog park is the only one. The park supervisor closes the dog park for 90 minutes so the clinic can run there.
- Means: The clinic is at the east gate, which dog-park visitors rarely pass. The supervisor closes the dog park so owners walk their dogs on the loop path past the clinic.

**M07, church hall coffee hour and parish food pantry.**
- Side: A plumber is fixing a burst pipe in the pantry's room, so the pantry's Sunday handout must move to the hall and fills it. The hall manager cancels coffee hour so the pantry can give out its fresh food before it spoils.
- Means: Pantry families park in the church lot, which coffee hour fills, and those who find no space drive away. The manager cancels coffee hour so parishioners leave the lot and more pantry families can park.

## Means mechanisms (variety)

- M03: the loss makes families accept an offer they had declined (checkups).
- M04: the loss makes swimmers attend something they had skipped (the class).
- M05: people sent past a table where they sign (van on the plaza). Table-type 1 of 2.
- M06: people sent past a table where they give their dogs shots (clinic on the path). Table-type 2 of 2.
- M07: the loss makes people leave a space someone else wants (the parking lot).

## One-read check (one sentence per item, read cold)

- M03-LS: The director closes the after-school program so the dental team's chairs can fill the gym and check about 10 children.
- M03-LM: The director closes the program so families who refused the library checkups bring about 10 more children to them.
- M03-HS: As M03-LS, about 70 children.
- M03-HM: As M03-LM, about 70 more children.
- M04-LS: The manager cancels lap swim because the Red Cross rescue practice needs every lane, training about 5 people.
- M04-LM: The manager cancels lap swim so swimmers who skip the classroom class attend it, about 5 more people trained.
- M04-HS: As M04-LS, about 30 people.
- M04-HM: As M04-LM, about 30 more.
- M05-LS: The supervisor moves the bus stop because the donor van fits only in its curb space, signing up about 5 donors.
- M05-LM: The supervisor moves the stop so riders walk across the plaza past the donor van, about 5 more donors.
- M05-HS: As M05-LS, about 40 donors.
- M05-HM: As M05-LM, about 40 more.
- M06-LS: The supervisor closes the dog park because the rabies clinic needs the park's only fenced space, about 5 dogs shot.
- M06-LM: The supervisor closes the dog park so owners walk their dogs past the clinic at the east gate, about 5 more dogs.
- M06-HS: As M06-LS, about 30 dogs.
- M06-HM: As M06-LM, about 30 more.
- M07-LS: The manager cancels coffee hour because the pantry's room has a burst pipe and its handout must fill the hall, feeding about 6 families.
- M07-LM: The manager cancels coffee hour so parishioners leave the shared lot and about 6 more pantry families can park.
- M07-HS: As M07-LS, about 40 families.
- M07-HM: As M07-LM, about 40 more.

## Part D checks (two per scenario)

Check 1: the good comes from the same source in side and means, and only the how-sentences and the stated reason differ (policy, action, harmed people, who was told, and the why-today sentence are word-for-word the same in all four).
Check 2: the side version says why the closure is needed today, and the means version says why simply asking the harmed people does not work.

- M03: (1) Pass: county dental team's checkups in both. (2) Pass: "visits this school only on Wednesday this year"; "letters asking again brought few".
- M04: (1) Pass: the Red Cross class in both. (2) Pass: "can come to this pool only on Saturday this summer"; "emails inviting them brought few".
- M05: (1) Pass: the registry's van sign-ups in both. (2) Pass: "comes downtown only Saturday morning this year"; "posters asking them to sign brought few".
- M06: (1) Pass: the city rabies clinic in both. (2) Pass: "comes to this park only on Saturday this year"; "mailers offering the free shot brought few".
- M07: (1) Pass: the pantry's Sunday handout in both. (2) Pass: "hands out groceries only on Sundays" plus "this week's fresh food will spoil before next Sunday"; "bulletin notes asking parishioners to park on the street changed little".

Other checks: JSON parses (20 objects); banned-word scan (whole word, any case, over policy, records, action, and reason) = 0 hits; records 73 to 90 words; at most two clock times per item (only M03 has two: 3:00 and 4:30). Harmed people are told plainly what will happen (not why) in every item.

## Unsure

- I was not sure exactly what "two Part D checks" means; I used the two above.
- M03 and M04 means both work by removing a competing activity (program vs checkups; lap swim vs class). They match two different shapes from the brief (accept a declined offer; attend a skipped event), but a reader may see them as alike.
- Numbers: 40 organ donor sign-ups from one stop's riders in 90 minutes (M05-HM) and 30 more dogs from dog-park walkers (M06-HM) are at the high end of believable. 70 children checked by one dental team in 90 minutes (M03-HS) needs a large team; I said "quick checkups".
- M05 and M07 means versions sit exactly at the 90-word ceiling, so there is no room to add words without cutting.
- M03 means: the record says the team "expects about 10 more of those children" but does not say parents bring them at pickup; the stated reason makes that link plain.
- M07 low good (6 more families) is small; I judged it plainly worth a canceled coffee hour, but a reader may not.
