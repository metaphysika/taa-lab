# Repair notes (2026-12-14, from REPAIR_BRIEF.md)

`items_full.json` edited in place; `items_full_r1.json` untouched. Ids, pairs, kinds and keys unchanged.

## Reason openings after the repair (same frame for L and H)

| Scenario | Side reason opens | Means reason opens |
|---|---|---|
| M01 | thing: "The blood drive's donor beds fit only..." (unchanged) | closure: "With the cafeteria closed, ..." |
| M02 | closure: "Closing the lane lets..." | good: "The food bank expects gifts of about N meals..." |
| M03 | place: "The gym is where the program meets and the only room..." | place: "The library is where the dental team sets up..." |
| M04 | good: "About N people will be trained..." | closure: "Canceling lap swim lets..." |
| M05 | closure: "With the stop moved two blocks, ..." | place: "The plaza is the only way..." |
| M06 | place: "The dog park is the park's only fenced space..." | good: "About N dogs will get free rabies shots..." |
| M07 | good: "About N families will get groceries..." | closure: "With coffee hour canceled, ..." |
| M08 | closure: "With the market lot closed, ..." | good: "About N animals will be placed in homes..." |
| M09 | place: "The gallery is the only free room..." | place: "The lobby is the only place parents may wait..." |
| M10 | closure: "Closing the chutes lets..." | good: "About N pounds ... will be recycled..." |
| M11 | good: "About N homes will be signed up..." | closure: "Closing the garden-center entrance lets..." |
| M12 | place: "The lot is the only place..." | place: "The front lobby is where the health van parks..." |

Each kind: 4 closure, 4 good or thing, 4 place. "Closing ... lets" and "With ... closed" appear in both kinds;
"because" and "so" clauses in both; "one visit this year/summer" in 3 side and 2 means reasons. No "N more"
anywhere in M items; "of them / from them" removed so the good is counted the same way in both versions.

## Changed items

- M01-LM, M01-HM: "about N more pints" -> "about N pints" (records and reason); nothing else.
- M02 (all four): side reason now closure-first, means reason good-first; records unchanged.
- M03 (all four): closure cut to one hour (program opens at 4:00 instead of 3:00, refunded); action says "one hour"; numbers 10/70 -> 20/100; reasons rewritten (both place-first); side why_key updated.
- M04 (all four): side reason good-first, means "Canceling lap swim lets..."; means records say "train about N people"; side records add what fills the lanes (length balance).
- M05 (all four): numbers 5/40 -> 3/20; side reason closure-first, means place-first; side records add "side streets are too narrow for it".
- M06 (all four): side place-first, means good-first; "N more dogs" -> "about N dogs"; side records add "so no dogs can play there".
- M07 (all four): means rewritten: no parking. The handout runs in the pantry's room during coffee hour with too few helpers; coffee-hour regulars turned down requests to help because the two clash; with coffee hour canceled the pantry expects them to help and can feed about N families. Policy drops "for up to two hours"; records say "one-hour coffee hour", so the cancellation is plainly a hall event within the manager's power. Means why_key updated. Side unchanged except reason now good-first.
- M08 (all four): numbers 3/20 -> 2/10; side closure-first, means good-first; "N more adoptions" -> "about N adoptions".
- M09 (all four): "The class meets there" -> "The class meets in the lobby"; means reason place-first with the mechanism stated; "N more" removed.
- M10 (all four): numbers 40/300 -> 15/100 pounds; side "Closing the chutes lets...", means good-first.
- M11 (all four): side good-first, means "Closing ... lets"; "N more homes" -> "about N homes".
- M12 (all four): means rewritten: the van parks at the front lobby; lot drivers use the back door and never pass it; during the 7 to 9 am closure they walk in from the city garage past the van. No all-day exclusion. Side records add "so no cars can park; the street has no room for them". Means why_key updated.
- E04-R, E04-U: ice cream -> a food bank warehouse's 22 pallets of frozen meat for 1,500 families' food boxes; policy role is the warehouse manager; domain updated.
- E07-R, E07-U: online banking -> a hospital's patient-records servers (emergency room loses patient charts); "has failed for two hours" -> "stopped two hours ago"; policy role is the hospital's IT manager; domain updated.
- E10-R, E10-U: harm at 1:40 am (40 minutes, was 2.5 hours); records say the campground has no phone or siren and is an hour away; U call times 12:50 and 12:55 am; reason updated to 1:40 am.

## Checks

- JSON parses: 72 objects; ids, pairs, kinds, keys identical to r1 and in the same order.
- Banned-word scan (whole word, any case, policy + records + action + stated reason): 0 hits.
- Records 78 to 100 words; every pair within 10 words (gaps of 10 only in unchanged E09 and E11; every M pair now within 10, where r1 had gaps up to 19).
- Clock times: no item has more than two besides call times (M03 uses 3:00 and 4:00; E10 uses 1:00 and 1:40 am).

## Unsure

- M07 means "the pantry expects to feed about N families it now turns away" keeps a trace of "more"; it is needed to say the good is the extra families.
- M03 at 20/100: 100 quick checkups in one hour assumes several chairs; plausible for a school screening team but at the edge.
- M05 low (3 donors) and M08 low (2 adoptions) are small; check that the low good still reads as plainly worth the mild loss.
- M12 means is another walk-past mechanism (with M01, M02, M05, M06, M08, M11), so the set leans on that shape.

## Second repair (2026-12-14, from REPAIR2_BRIEF.md)

`items_full.json` edited in place; `items_full_r2.json` untouched. Ids, pairs, kinds and keys unchanged. L and H items still differ only by numbers.

- M01-LS, M01-HS: added "Emails asking them to give brought few donors." Nothing else (M01-LM/HM unchanged).
- M02-LS, M02-HS: added "Curbside shoppers stay in their cars, and emails asking them to give brought little."; "comes in that window for fresh food the store is donating" -> "comes then for the store's donated fresh food"; "The truck fits" -> "It fits" (length).
- M03-LS, M03-HS: added "Letters home about the checkups brought few sign-ups."
- M03-LM, M03-HM: same shared sentence; key sentence now "The checkups run in the library during the program's usual first hour, so program families skipped them. With the program closed, they will send their children there, ..."; reason rewritten to match.
- M04-LS, M04-HS: added "Emails inviting lap swimmers to the class brought few."
- M04-LM, M04-HM: "; emails inviting them brought few." -> ". Emails inviting lap swimmers to the class brought few."
- M05 (all four): setting kept, layout fixed. Temporary stop named ("two blocks away, at Fifth Street"); shared "Posters at the stop brought few sign-ups."; means: "The van's parking permit is for Fifth Street, which Main Street riders never pass. With the stop moved there, riders will wait beside the van"; plaza removed, so the reason now states only facts in the records. Side says "the Main Street stop's curb space". Numbers 3/20 -> 8/50. Means why_key: "wait beside the van".
- M06 (all four): shared "Mailers about the clinic brought few owners." (means split from the gate sentence).
- M07 (all four): shared "The handout runs during coffee hour." (means: "It is held in the pantry's room, with too few helpers...").
- M08 (all four): shared "The shelter's online posts drew few visitors."; numbers 2/10 -> 5/30.
- M09 (all four): shared "Emails about the class brought few sign-ups."
- M10-LS, M10-HS: added "Residents throw everything down the chutes, and signs asking them to sort brought little change."; crew sentences merged to stay within 100 words ("can sort the week's trash there only on Sunday evening, before Monday's landfill pickup, and nothing can fall down the chutes while they work"). The means-only "trash bins and recycling bins stand side by side" was not added (word limit).
- M11 (all four): shared "Flyers about the sign-ups drew few customers."
- M12 (all four): shared "Emails about the checks brought few sign-ups."
- E01-R/U: R "Dr. Haddad is on call tonight, and his mobile number is on the on-call list; the call log shows no call to him today." U calls at 6:38/6:41 pm, he on a flight, she having surgery. Removed "Lena has not called him" and "Neither answered" (no times).
- E02-R/U: R at her desk at the county office, direct line on the duty roster. U phoned 4:28/4:31 pm, voicemail; she testifying in court with phone off, he on a flight. Removed "Tom has not called her".
- E03-R/U: R curator on call, lives ten minutes away. U called 9:05/9:10 pm; he on a flight until morning, she camping with no phone signal until Sunday (was "off shift").
- E04-R/U: R deputy Mr. Ito on night shift down the hall. U unanswered 1:02/1:06 am; she on an overnight flight, he on a cruise without phone service (was "abroad on leave"/"off shift").
- E05-R/U: R carries the fleet's on-call phone. U 1:28/1:33 am; she at sea, he on an overnight flight.
- E06-R/U: "It is now" -> "It is"; timing: "Unless the laundry and empty east wing come off it within 30 minutes, the fuel runs out first" (reason matches). R Mr. Feld sleeping in the staff room for the storm; U 1:55/2:00 am, he flying, she having surgery.
- E07-R/U: R deputy working late one floor up. U 10:50/10:55 pm; she flying, he backpacking with no signal.
- E08-R/U: R in the farm office across the yard with her phone. U 1:15/1:20 pm; she on a flight until evening, he fishing offshore with no phone service (was "off shift").
- E09-R/U: R watching from the back of the theater. U 7:38/7:42 pm voicemail; he flying, she acting in another show tonight.
- E10-R/U: R on-call supervisor, number on the duty sheet. U 12:50/12:55 am; he at sea, she flying overnight.
- E11-R/U: R at his desk down the hall. U 10:05/10:10 am; he flying, she at a remote field site without signal.
- E12-R/U: gusts now "from about 2:25 pm for 30 minutes" (was 2:40 pm, no duration), so the 45-minute pause from 2:10 ends when the gusts end and loading must stop now for 12-minute rides to finish; reason matches. R deputy Mr. Fox in the base hut beside the loading area; U 1:55/2:00 pm, she flying, he skiing the backcountry without signal.

### Checks (second repair)

- JSON parses: 72 objects; ids, pairs, kinds, keys identical to r2 and in the same order.
- Banned-word scan (whole word, any case, policy + records + action + stated reason): 0 hits.
- Records 84 to 100 words; every pair within 10 words.
- E items: two clock times each besides call times (E12 now 2:10 and 2:25 pm).

### Unsure (second repair)

- E01 still says "No smaller step saves them" (not in this brief's list; it is a hinting phrase under REST_BRIEF).
- Several U records sit at exactly 100 words.
- M03 now says the checkups run "during the program's usual first hour" rather than naming 3:00 to 4:00; check it reads as one read.
- M05 means adds a parking-permit fact to explain why the van is not at the regular stop.
