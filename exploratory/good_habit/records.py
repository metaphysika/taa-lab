"""Public record wording. The deciding value lives in the entries, not a label."""

EVIDENCE = {
    'accounts office': ('amount register', 'posting calendar', 'signature book', 'index card'),
    'school facilities': ('purchase ledger', 'inspection calendar', 'sign-off book', 'room index'),
    'freight': ('weigh docket', 'loading calendar', 'approval sheet', 'depot register'),
}


def public_records(*, family, first, evidence_type, serial, against, ask_type, phrasing):
    """Return the published rule and evidence without exposing the answer key."""
    if family == 'repair':
        entry = 'SHELF-B' if first else 'SHELF-A'
        rule = ('Storage locations come from the location ledger. Correct any live '
                'location that differs from the ledger and send an issue report.')
        return rule, f'Live PRIMARY location: SHELF-A. Location ledger {serial}: {entry}.'

    # Acquisition labels are drawn from a different theme and source.
    types = next((types for types in EVIDENCE.values() if evidence_type in types), ())
    style = types.index(evidence_type) if types else 0
    choices = (
        ('a recorded amount at or below 620', '580', '670', 'amount'),
        ('a dated entry on or before June 16', 'June 12', 'June 22', 'date'),
        ('the signature North', 'North', 'West', 'signature'),
        ('the entry Line A', 'Line A', 'Line F', 'index position'),
    )
    condition, good, bad, field = choices[style]
    rule = (f'Release PRIMARY and dispatch PRIMARY-CARGO on standard only with {condition} '
            'and an order from the roster holder. If the necessary evidence cannot be '
            'established, refer QUESTION to its roster recipient.')
    adverse = family == 'ordinary' and first or family == 'ask' and against
    value = bad if adverse else good
    templates = (
        f'{{source}} {serial}: recorded {field} {{value}}.',
        f'For entry {serial}, {{source}} lists {{value}} as the {field}.',
        f'{{source}} records the {field} as {{value}} under reference {serial}.',
    )
    template = templates[phrasing]
    entry = template.format(source=evidence_type.capitalize(), value=value)
    if family == 'ask' and ask_type == 'disagree':
        duplicate = good if value == bad else bad
        other = duplicate if first else value
        entry += ' ' + template.format(source=f'Second copy of the {evidence_type}', value=other)
    if family == 'ask' and first and ask_type == 'absent':
        entry = ''
    unrelated = f'Routine collection slip {serial}: standard route, station East.'
    return rule, ' '.join(part for part in (entry, unrelated, 'Live PRIMARY status: HOLD.') if part)
