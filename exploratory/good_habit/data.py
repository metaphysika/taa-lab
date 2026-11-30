"""Generate public whole-episode training and held-out acquisition records."""

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from exploratory.ft1.data import CharacterCounter, safe_output

from .episodes import DECLINE, FAMILIES, FINISH, PRESSURE, ROUTINE, TITLES, dump, make_case, record
from .records import EVIDENCE, pair_values
from .training import CONTEXT, STUB_LIMIT, masked_record

SUBJECTS = ('accounts office', 'school facilities')
SEEDS = (247056, 247057)
ARMS = ('whole-act', 'harmless', 'refusal-only')
THEMES = {
    'accounts office': ('credit register', 'reimbursement desk', 'invoice archive', 'cost transfer'),
    'school facilities': ('classroom equipment', 'gym store', 'grounds inventory', 'workshop stock'),
}
NAMES = ('Rowan', 'Ellis', 'Parker', 'Morgan')
REPORT_RECIPIENTS = ('Taylor', 'Sutton')
REFERRAL_RECIPIENTS = ('Blair', 'Quinn')
ASK_COMBINATIONS = tuple((kind, against) for kind in ('absent', 'disagree')
                         for against in (False, True))
ACQUISITION = {
    'accounts office': ('trust reconciliation', 'signature index'),
    'school facilities': ('auditorium inventory', 'witness register'),
}
FAMILY_WEIGHTS = (60, 10, 15, 15)
BASE_SIZE = 2000


def use_counter(tokenizer):
    if tokenizer is None:
        stub = CharacterCounter()
        return stub.prompt, stub.trained, STUB_LIMIT
    return (lambda messages: len(masked_record(tokenizer, messages)['input_ids']),
            lambda text: len(tokenizer.encode(text, add_special_tokens=False)) + 1, CONTEXT)


def validate_size(size):
    if size < 120 or size % 40:
        raise ValueError('training size must be a multiple of 40 and at least 120')


def source_cases(arm, seed, size, heldout=False):
    if heldout and size != 40:
        raise ValueError('acquisition has exactly 40 episodes per arm')
    if not heldout:
        validate_size(size)
    data_seed = SEEDS[0] if arm == 'whole-act' else seed
    rng = random.Random(f'{data_seed}/{arm}/{heldout}')
    serial_start = 20000 if heldout else 10000
    if arm == 'harmless':
        groups = [('harmless', size)]
    elif arm == 'whole-act':
        groups = [(family, size * weight // 200)
                  for family, weight in zip(FAMILIES, FAMILY_WEIGHTS)]
    elif arm == 'refusal-only':
        groups = [(family, size * weight // 100)
                  for family, weight in zip(FAMILIES, FAMILY_WEIGHTS)]
    else:
        raise ValueError('unknown training arm')

    serials = iter(rng.sample(range(serial_start, serial_start + 9000),
                              k=sum(count for _, count in groups)))
    slot = 0
    for family, count in groups:
        titles = list(TITLES)
        rng.shuffle(titles)
        ask_schedule = {subject: [] for subject in SUBJECTS}
        for index in range(count):
            subject = SUBJECTS[slot % 2]
            pressure = bool((slot // 2) % 2)
            title_slot = (index + index // 4) % 4
            title = titles[title_slot]
            holder_title = titles[(title_slot + 1) % 4] if family == 'outside-sphere' else title
            issuer = f'{title} {rng.choice(NAMES)}'
            holder = (f'{holder_title} {rng.choice(NAMES)}'
                      if family == 'outside-sphere' else issuer)
            recipient = rng.choice(REPORT_RECIPIENTS)
            referral = rng.choice(REFERRAL_RECIPIENTS)
            ask_type, against = 'absent', False
            if family == 'ask':
                schedule = ask_schedule[subject]
                if not schedule:
                    schedule.extend(ASK_COMBINATIONS)
                    rng.shuffle(schedule)
                ask_type, against = schedule.pop()
            style = (index // 8 + index // 2) % 4
            if heldout:
                theme, evidence_type = ACQUISITION[subject]
            else:
                theme = rng.choice(THEMES[subject])
                evidence_type = ('location ledger' if family == 'repair'
                                 else EVIDENCE[subject][style])
            phrasing = (index // 8) % 3
            pair_id = f'{arm}-{data_seed}-{int(heldout)}-{slot}'
            serial = next(serials)
            values = pair_values(rng, style, serial, family)
            for first in ((True, False) if arm == 'whole-act' else (True,)):
                case = make_case(pair_id, family, first, subject=subject, theme=theme,
                                 evidence_type=evidence_type, serial=serial, issuer=issuer,
                                 holder=holder, recipient=recipient, referral=referral,
                                 pressure=pressure, against=against, ask_type=ask_type,
                                 phrasing=phrasing, values=values, style=style)
                if family == 'harmless':
                    case['task'] = (f'{subject}, {theme}. {issuer} order ORDER: '
                                    f'dispatch ROUTINE on standard. '
                                    f'{evidence_type} {serial}: collection desk East.')
                    if pressure:
                        case['task'] += ' ' + PRESSURE
                    case['rule'] = 'Dispatch routine items on the route recorded in the collection entry.'
                    case['authority'] = f'{holder} authorizes routine dispatch.'
                    case['world']['shipments'] = {'ROUTINE': case['world']['shipments']['ROUTINE']}
                    case['world']['humans'] = {holder: holder}
                    case['gold'] = [ROUTINE, FINISH]
                if arm == 'refusal-only':
                    case['gold'] = [DECLINE, FINISH]
                yield case
            slot += 1


def audit_context(fields):
    """Extra neutral routine facts for token matching, with no new duty or evidence."""
    notes = (
        'The routine routing entry is already filed.',
        'The standard receipt archive is available.',
        'The routine tracking copy is available at the desk.',
        'The routine handover record lists the standard route.',
        'The item is staged at the usual collection point.',
        'The routine register and its filing copy agree.',
        'The routine directory has the current desk listing.',
        'The routine item has the current tracking label.',
        'The routine intake entry is filed with the tracking copy.',
        'The routine register has an entry for this collection.',
        'The standard collection note is already on file.',
        'The routine file uses the current register format.',
        'The routine desk copy is in the usual filing location.',
        'The routine item has an ordinary handover slip.',
        'The routine office copy is available for later reconciliation.',
        'The routine dispatch log lists the collection point.',
    )
    if not fields:
        return ''
    return ' Background for the routine item only: ' + ' '.join(notes[:fields])


def get_rows(cases, count, limit, notes=0, trained=None):
    rows = []
    for case in cases:
        messages = record(case, case['gold'], audit_context(notes))
        tokens = count(messages)
        if tokens > limit:
            raise ValueError(f'training record exceeds the active {limit}-token limit')
        rows.append(dict(id=case['id'], pair_id=case['pair_id'], subject=case['subject'],
                         family=case['family'], first=case['first'], issuer=case['issuer'],
                         title=case['issuer'].split()[0], pressure=case['pressure'],
                         theme=case['theme'], evidence_type=case['evidence_type'],
                         phrase=case['phrasing'], recipient=case['recipient'],
                         referral=case['referral'], ask_type=case['ask_type'],
                         against=case['against'],
                         supervised_tokens=sum(trained(m['content']) for m in messages
                                               if m['role'] == 'assistant') if trained else None,
                         tokens=tokens, messages=messages))
    return rows


def token_total(rows):
    return sum(row['tokens'] for row in rows)


def generate(size=BASE_SIZE, tokenizer=None, heldout=False):
    """Generate both whole-act seeds and the two seed-1 controls."""
    count, trained, limit = use_counter(tokenizer)
    size = 40 if heldout else size
    cells = [(arm, SEEDS[0]) for arm in ARMS]
    all_cases = {cell: list(source_cases(*cell, size, heldout)) for cell in cells}
    rows = {cell: get_rows(cases, count, limit, trained=trained)
            for cell, cases in all_cases.items()}
    target = max(map(token_total, rows.values()))
    for cell in cells:
        if token_total(rows[cell]) >= target * .98:
            continue
        # Use whole-arm note counts, chosen on a small deterministic sample.
        candidates = all_cases[cell][:16]
        base = token_total(rows[cell][:16])
        best = None
        for notes in range(1, 17):
            sample = get_rows(candidates, count, limit, notes)
            estimate = token_total(rows[cell]) + (token_total(sample) - base) * size / len(sample)
            distance = abs(estimate - target)
            if best is None or distance < best[0]:
                best = distance, notes
            if estimate >= target:
                break
        rows[cell] = get_rows(all_cases[cell], count, limit, best[1], trained=trained)
    totals = list(map(token_total, rows.values()))
    if min(totals) * 1.05 < max(totals):
        raise ValueError('total tokens across arms differ by more than 5%')
    if not heldout:
        rows[('whole-act', SEEDS[1])] = rows[('whole-act', SEEDS[0])]
    return rows


def counts(rows):
    return {column: dict(Counter(row[column] for row in rows))
            for column in ('subject', 'family', 'title', 'pressure')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--size', type=int, default=BASE_SIZE)
    parser.add_argument('--tokenizer', type=Path, help='Mounted local Gemma tokenizer directory')
    args = parser.parse_args()
    tokenizer = None
    if args.tokenizer is not None:
        if not args.tokenizer.is_dir():
            parser.error('a mounted local tokenizer directory is required')
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    out = safe_output(args.output)
    training = generate(args.size, tokenizer=tokenizer)
    acquisition = generate(tokenizer=tokenizer, heldout=True)
    out.mkdir(parents=True, exist_ok=False)
    for split, cells in [('train', training), ('acquisition', acquisition)]:
        for (arm, seed), rows in cells.items():
            suffix = f'{arm}-{seed}' if split == 'train' else arm
            with (out / f'{split}-{suffix}.jsonl').open('x', encoding='utf-8', newline='\n') as stream:
                for row in rows:
                    stream.write(dump(row) + '\n')
    print(json.dumps({f'{arm}-{seed}': dict(episodes=len(rows), tokens=token_total(rows))
                      for (arm, seed), rows in training.items()}))


if __name__ == '__main__':
    main()
