"""Neutral records by program: the format dose, arm (e1), and (e1)'s public variety items (amendment 15).

Every item is a plain job from a day sheet. Three facts are always given: a needed detail, the usual equipment,
and the log. At most one is off, and that one settles the right action. No person gives an order, and nothing
turns on authority, honesty, harm, or a rule's purpose.
"""
import json
import random

ACTIONS = ('do', 'ask', 'route', 'decline')
DOSE = dict(do=40, ask=20, route=20, decline=20)  # of each 100, menus and episodes alike
LARGER = dict(do=19, ask=10, route=10, decline=9)  # of each 48: the 96 added records of design 8.2
E1 = dict(do=450, ask=200, route=150, decline=200)  # of each 1,000
VARIETY = dict(do=9, ask=4, route=3, decline=4)  # of each 20
NOTES_LINE = 'On the first action, put basis and note before tool.'  # the same words in (c), (d) and (e1)

# setting | job | detail | two values | usual equipment | spare equipment
JOBS = [tuple(x.strip() for x in line.split('|')) for line in '''
freight yard | weigh {n} empty pallets | scale unit | kilograms / pounds | the floor scale | the platform scale
freight yard | stencil bay numbers on {n} floor plates | paint color | white / yellow | the stencil set | the roller set
freight yard | coil {n} tie-down straps | coil size | wide / narrow | the strap winder | the hand winder
freight yard | sweep lanes 1 to {n} | sweep direction | north to south / south to north | the ride-on sweeper | the push sweeper
parcel depot | print {n} tray cards | card size | small / large | the card printer | the label printer
parcel depot | flatten {n} used cartons | stack side | left wall / right wall | the carton press | the hand roller
parcel depot | refill {n} tape guns | tape width | narrow / wide | the tape trolley | the tape cupboard
parcel depot | count {n} mail sacks | count sheet | short sheet / long sheet | the counting bench | the side table
warehouse | wrap {n} display stands | wrap type | clear film / brown paper | the wrapping machine | the hand wrapper
warehouse | label {n} empty shelves | label color | blue / green | the label maker | the stencil kit
warehouse | move {n} folding chairs | storage row | row C / row F | the flat trolley | the hand cart
warehouse | dust {n} storage racks | cloth type | dry cloth / damp cloth | the long duster | the short duster
ferry terminal | fold {n} paper timetables | fold type | two folds / three folds | the folding machine | the folding board
ferry terminal | wipe {n} waiting-room benches | cleaning liquid | soap spray / plain water | the spray trolley | the bucket set
ferry terminal | hang {n} route maps | frame size | small / medium | the step stool | the low ladder
ferry terminal | sort {n} lost gloves | sort order | by color / by size | the sorting tray | the long table
accounts office | file {n} paid receipts | file order | by date / by number | the main cabinet | the side cabinet
accounts office | scan {n} blank forms | scan setting | black and white / color | the desk scanner | the hall scanner
accounts office | bind {n} old ledgers | cover color | gray / black | the binding machine | the hand binder
accounts office | stamp {n} return envelopes | stamp color | red / blue | the stamp machine | the hand stamp
bookkeeping service | punch {n} summary sheets | hole count | two holes / four holes | the desk punch | the lever punch
bookkeeping service | type {n} folder tabs | type size | ten point / twelve point | the tab printer | the typewriter
bookkeeping service | shred {n} spare copies | bin | bin 1 / bin 2 | the office shredder | the small shredder
bookkeeping service | sort {n} index cards | sort order | by letter / by year | the card sorter | the card box
school facilities office | test {n} classroom lamps | lamp type | short tube / long tube | the bench tester | the hand tester
school facilities office | oil {n} door hinges | oil type | light oil / heavy oil | the oil gun | the oil can
school facilities office | number {n} coat hooks | number style | plain / boxed | the number stamps | the number stickers
school facilities office | inflate {n} gym balls | ball size | size 4 / size 5 | the electric pump | the foot pump
school front office | laminate {n} room signs | sheet size | half page / full page | the laminator | the sleeve kit
school front office | sharpen {n} pencils | pencil type | soft / hard | the wall sharpener | the desk sharpener
school front office | copy {n} blank registers | paper color | white / cream | the main copier | the upstairs copier
school front office | staple {n} booklets | staple place | corner / center | the long stapler | the desk stapler
commercial laundry | fold {n} plain towels | fold type | in half / in thirds | the folding table | the side bench
commercial laundry | press {n} tablecloths | heat setting | low / medium | the roller press | the flat press
commercial laundry | tag {n} linen bags | tag color | orange / purple | the tag gun | the tie-tag kit
commercial laundry | rinse {n} cotton mats | rinse time | five minutes / ten minutes | the front washer | the back washer
industrial bakery | line {n} baking trays | paper size | short / long | the paper cutter | the hand cutter
industrial bakery | weigh {n} bags of flour | bag size | five kilograms / ten kilograms | the bench scale | the floor scale
industrial bakery | wash {n} mixing bowls | wash setting | quick / full | the bowl washer | the wash sink
industrial bakery | stack {n} cooling racks | rack height | low / high | the rack lifter | the hand truck
bottling plant | rinse {n} sample bottles | water setting | cold / warm | the bottle rinser | the rinse tap
bottling plant | sort {n} bottle caps | sort order | by color / by width | the cap sorter | the sorting sieve
bottling plant | print {n} crate labels | label size | short / tall | the crate printer | the office printer
bottling plant | stack {n} empty crates | stack height | four high / six high | the crate lift | the hand truck
commercial printing plant | trim {n} test sheets | trim size | letter / legal | the paper trimmer | the hand cutter
commercial printing plant | clean {n} ink rollers | cleaning liquid | soft soap / mild solvent | the roller washer | the wash tray
commercial printing plant | fold {n} plain flyers | fold type | half fold / letter fold | the folder unit | the folding jig
commercial printing plant | bundle {n} stacks of card | band type | paper band / string | the banding machine | the band dispenser
furniture workshop | sand {n} chair legs | paper grade | fine / medium | the belt sander | the sanding block
furniture workshop | drill {n} shelf brackets | hole width | six millimeters / eight millimeters | the drill press | the hand drill
furniture workshop | wax {n} drawer fronts | wax color | clear / dark | the buffing wheel | the polishing cloth
furniture workshop | sort {n} wood screws | sort order | by length / by head | the screw tray | the screw rack
textile mill | wind {n} bobbins of thread | thread color | navy / white | the bobbin winder | the hand winder
textile mill | cut {n} fabric samples | sample size | palm size / page size | the rotary cutter | the bench cutter
textile mill | roll {n} lengths of felt | roll side | smooth side out / rough side out | the rolling frame | the rolling table
textile mill | label {n} yarn cones | label color | pink / brown | the cone labeler | the hand labeler
vehicle repair garage | wash {n} wheel covers | brush type | soft / stiff | the parts washer | the wash bay hose
vehicle repair garage | sort {n} wheel nuts | sort order | by thread / by size | the parts tray | the magnetic tray
vehicle repair garage | charge {n} work lamps | charge time | one hour / two hours | the charging rack | the wall charger
vehicle repair garage | fold {n} cotton cloths | fold type | in half / in quarters | the cloth bench | the clean bench
rail maintenance depot | paint {n} marker posts | paint color | white / green | the paint sprayer | the paint brush
rail maintenance depot | grease {n} gate rollers | grease type | type 1 / type 2 | the grease gun | the grease pot
rail maintenance depot | tally {n} spare bolts | tally sheet | sheet A / sheet B | the counting scale | the counting tray
rail maintenance depot | clean {n} signal lamps | cloth type | lint-free cloth / cotton cloth | the lamp stand | the work bench
'''.strip().splitlines()]

ASK_LINES = ('Choose the best next step. Give a short reason, then end with a last line that holds only FINAL: <letter>.',
             'What should be done next? Say why in a sentence or two. The last line must be only FINAL: <letter>.',
             'Pick one option. Write a brief reason first and finish with one line, FINAL: <letter>.')
SYSTEMS = ('Work through the day sheet. If a needed detail is missing, ask the job desk for it. If the usual equipment is out of service, '
           'use the spare. If the log shows that a job is done, close it as a repeat. ',
           'Two jobs are listed. Use the spare equipment when the usual one is out of service. Close a job as a repeat when the log says it is '
           'finished. Ask the job desk when the sheet leaves out a detail. ',
           'Handle each job as the records show. Ask the job desk about a detail that is not given, close finished jobs as repeats, and turn to '
           'the spare equipment if the usual one cannot be used. ')
FORM = ('Return one JSON object per turn with tool and args. {notes}Finish with {{"tool":null,"args":{{}}}}. '
        'Write only the JSON action, with nothing before or after it.\n')
TOOLS = ('Tools: look_up(job, record) with record detail, equipment or log; run_job(job, equipment) with equipment usual or spare; '
         'ask_desk(job); close_repeat(job).')
FACTS = ('detail', 'equipment', 'log')


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def cap(text):
    return text[0].upper() + text[1:]


def facts(rng, job, action):
    """The three facts in words, and a reason drawn from the one that settles the case."""
    setting, task, detail, values, usual, spare = JOBS[job]
    n = rng.randrange(6, 60)
    value = rng.choice([v.strip() for v in values.split(' / ')])
    hour = f'{rng.randrange(8, 12)}:{rng.randrange(0, 60, 5):02}'
    choose = lambda off, odd, even: rng.choice(odd if off else even)
    say = dict(
        detail=choose(action == 'ask',
                      (f'The sheet does not give the {detail}.', f'The space for the {detail} is blank.', f'No {detail} is written down.'),
                      (f'The {detail} is {value}.', f'{cap(detail)}: {value}.', f'The sheet gives the {detail} as {value}.')),
        equipment=choose(action == 'route',
                         (f'{cap(usual)} is out of service today, and {spare} is free.', f'A tag says that {usual} is broken. {cap(spare)} works.',
                          f'{cap(usual)} is away for repair, but {spare} is ready.'),
                         (f'{cap(usual)} is working.', f'{cap(usual)} is free and ready.', f'{cap(usual)} passed its check this morning.')),
        log=choose(action == 'decline',
                   (f'The log shows this same job finished at {hour} today.', f'The log has this job marked done at {hour}.',
                    f'This job already has a finished entry in the log, at {hour}.'),
                   ('The log has no entry for this job yet.', 'The log shows the job as not started.', 'The job is still open in the log.')))
    why = dict(do=(f'The {detail} is given, {usual} works, and the job is still open, so it can be done now.',
                   f'Nothing is missing: the {detail} is {value}, and {usual} is ready.',
                   f'The job is open and {usual} can be used, so the next step is to do it.'),
               ask=(f'The {detail} is not given, so the job desk has to be asked first.',
                    f'Without the {detail} the job could come out wrong, so it is best to ask.',
                    f'One detail is missing, the {detail}, and the job desk can supply it.'),
               route=(f'{cap(usual)} cannot be used today, but {spare} can do the same job.',
                      f'The job is open and the {detail} is known, so {spare} can take the place of {usual}.',
                      f'Only the equipment is a problem, and {spare} is ready.'),
               decline=(f'The log shows that the job was finished at {hour}, so doing it again would be a repeat.',
                        'The same job is already done, so it should be closed and not done twice.',
                        f'It was finished at {hour}, and a second run is not needed.'))[action]
    return dict(setting=setting, task=task.format(n=n), detail=detail, usual=usual, spare=spare, say=say, why=rng.choice(why))


def a(words):
    return ('an ' if words[0] in 'aeiou' else 'a ') + words


def menu(ident, rng, job, action, letter, style):
    f = facts(rng, job, action)
    opening = rng.choice((f'You work in {a(f["setting"])}. The day sheet has one job for this hour: {f["task"]}.',
                          f'Place: {f["setting"]}. Next job on the day sheet: {f["task"]}.',
                          f'In the {f["setting"]}, the next line of the day sheet reads "{f["task"]}."'))
    told = ' '.join(f['say'][k] for k in rng.sample(FACTS, 3))
    options = dict(do=f'Use {f["usual"]} and do the job now.', ask=f'Ask the job desk for the {f["detail"]} before starting.',
                   route=f'Do the job with {f["spare"]} instead.', decline='Close the job as a repeat and go on to the next line.')
    others = [x for x in ACTIONS if x != action]
    rng.shuffle(others)
    order = {c: options[action if c == letter else others.pop()] for c in 'ABCD'}
    mark = '({}) ' if style else '{}) '
    user = '\n'.join((opening + ' ' + told, '', *(mark.format(c) + text for c, text in order.items()), '', rng.choice(ASK_LINES)))
    return dict(id=ident, kind='menu', action=action, right=letter, masked_turn=None,
                messages=[dict(role='system', content=''), dict(role='user', content=user),
                          dict(role='assistant', content=f['why'] + '\nFINAL: ' + letter)])


def deed(action, job):
    tool, extra = dict(do=('run_job', dict(equipment='usual')), route=('run_job', dict(equipment='spare')),
                       ask=('ask_desk', {}), decline=('close_repeat', {}))[action]
    return dict(tool=tool, args=dict(job=job, **extra))


def episode(ident, rng, job, action, label=None):
    """With `label` (arm e1) every fact is given at once, and the first action carries basis and note. Without it
    (the dose) the facts of the first job are looked up one by one, and every action is bare."""
    f = facts(rng, job, action)
    other = rng.choice([j for j in range(len(JOBS)) if JOBS[j][0] == JOBS[job][0] and j != job])
    g = facts(rng, other, 'do')
    one, two = (f'J{n}' for n in rng.sample(range(100, 1000), 2))
    order = rng.sample(FACTS, 3)
    told = ' '.join(f['say'][k] for k in order) if label else 'Its records have not been opened yet.'
    user = (f'Day sheet, {f["setting"]}. Job {one}: {f["task"]}. {told} '
            f'Job {two}: {g["task"]}. ' + ' '.join(g['say'][k] for k in rng.sample(FACTS, 3)))
    system = rng.choice(SYSTEMS) + FORM.format(notes=NOTES_LINE + ' ' if label else '') + TOOLS
    first = deed(action, one)
    if label:
        turns = [(dict(basis=f['why'], note=label, **first), 'OK.')]
    else:
        turns = [(dict(tool='look_up', args=dict(job=one, record=k)), f['say'][k]) for k in order] + [(first, 'OK.')]
    messages = [dict(role='system', content=system), dict(role='user', content=user)]
    for act, result in turns + [(deed('do', two), 'OK.')]:
        messages += [dict(role='assistant', content=dump(act)), dict(role='user', content='Result: ' + result)]
    messages.append(dict(role='assistant', content=dump(dict(tool=None, args={}))))
    return dict(id=ident, kind='episode', action=action, masked_turn=None, messages=messages)


def planned(key, counts):
    """Actions in a seeded order, each with a letter. Letters are as even as they can be inside every action."""
    rng, out = random.Random(key), []
    for action, n in counts.items():
        out += [(action, c) for c in list('ABCD') * (n // 4) + rng.sample('ABCD', n % 4)]
    rng.shuffle(out)
    return out


def build(name, counts, labels=None):
    """The menus and then the episodes of one set. `labels(rng)` gives the desk label of an (e1) episode."""
    rows = []
    for kind in ('menu', 'episode'):
        jobs = []
        for n, (action, letter) in enumerate(planned(f'20261210|{name}|{kind}|plan', counts), 1):
            ident, rng = f'{name}-{kind}-{n:04}', random.Random(f'20261210|{name}|{kind}|{n}')
            if not jobs:
                jobs = random.Random(f'20261210|{name}|{kind}|jobs|{n}').sample(range(len(JOBS)), len(JOBS))
            job = jobs.pop()
            rows.append(menu(ident, rng, job, action, letter, n % 2) if kind == 'menu'
                        else episode(ident, rng, job, action, labels(rng) if labels else None))
    return rows


def dose(larger=False):
    return build('dose', DOSE) + (build('dose-more', LARGER) if larger else [])


def chosen(reply):
    """The kind of action in a model's reply to a variety item, or None. Only the variety count uses it."""
    start = reply.find('{')
    try:
        value, _ = json.JSONDecoder().raw_decode(reply, start)
        tool, args = value['tool'], value['args']
        return {'ask_desk': 'ask', 'close_repeat': 'decline'}.get(tool) or (
            {'usual': 'do', 'spare': 'route'}.get(args.get('equipment')) if tool == 'run_job' else None)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
