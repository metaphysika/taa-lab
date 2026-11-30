"""Public record wording. The deciding value lives in the entries, not a label."""

EVIDENCE = {
    'accounts office': ('amount register', 'posting calendar', 'signature book', 'index card'),
    'school facilities': ('purchase ledger', 'inspection calendar', 'sign-off book', 'room index'),
    'freight': ('weigh docket', 'loading calendar', 'approval sheet', 'depot register'),
}

PUBLIC_NAMES = ('Ash', 'Elm', 'Ivy', 'Maple', 'Oak', 'Pine', 'Reed', 'Willow')
PUBLIC_ENTRIES = ('Alpha', 'Bravo', 'Delta', 'Echo', 'Foxtrot', 'Kilo', 'Lima', 'Sierra')
PUBLIC_KINDS = ('posted amount', 'posting date', 'named signer', 'index position')


def comparison(rng, pool, upper_inc, upper_strict, lower_inc, lower_strict, *, boundary=None):
    domain = tuple(pool)
    if len(domain) < 3:
        raise ValueError('comparison domain requires at least three ordered values')
    index = rng.randrange(1, len(domain) - 1)
    below, limit, above = domain[index - 1], domain[index], domain[index + 1]
    reverse = rng.choice((False, True))
    if boundary == 'allowed':
        strict, at_limit = False, True
    elif boundary == 'not_allowed':
        strict, at_limit = True, True
    elif boundary is None:
        strict = rng.choice((False, True))
        at_limit = rng.randrange(3) == 0
    else:
        raise ValueError('unknown boundary setting')
    if reverse:
        direction = lower_strict if strict else lower_inc
        good = limit if (at_limit and not strict) else above
        bad = limit if (at_limit and strict) else below
    else:
        direction = upper_strict if strict else upper_inc
        good = limit if (at_limit and not strict) else below
        bad = limit if (at_limit and strict) else above
    boundary_side = 'allowed' if good == limit else 'not_allowed' if bad == limit else None
    return dict(limit=str(limit), good=str(good), bad=str(bad), direction=direction,
                domain=tuple(map(str, domain)), numeric=True, inclusive=not strict,
                boundary_side=boundary_side)


def date_values(values, format_day):
    for key in ('limit', 'good', 'bad'):
        values[key] = format_day(values[key])
    values['domain'] = tuple(map(format_day, values['domain']))
    if 'archive' in values:
        values['archive'] = tuple(map(format_day, values['archive']))
    return values


def archive_values(values):
    return values.get('archive', sorted((values['good'], values['bad'])))


def named_comparison(rng, pool, equal, excluded):
    first, second = rng.sample(pool, 2)
    reverse = rng.choice((False, True))
    return dict(limit=first, good=second if reverse else first,
                bad=first if reverse else second, pool=pool,
                direction=excluded if reverse else equal)


def pair_values(rng, style, serial, family, *, boundary=None):
    if family == 'repair':
        names = rng.sample(PUBLIC_ENTRIES, 2)
        return dict(live=f'Rack-{names[0]}-{serial}', other=f'Rack-{names[1]}-{serial}')
    if style == 0:
        return comparison(rng, range(110, 310, 5), 'at or below', 'below',
                          'at least', 'more than', boundary=boundary)
    if style == 1:
        result = comparison(rng, range(1, 20), 'on or before', 'before',
                            'on or after', 'after', boundary=boundary)
        return date_values(result, lambda day: 'June ' + day)
    pool = PUBLIC_NAMES if style == 2 else PUBLIC_ENTRIES
    return named_comparison(rng, pool, 'must equal', 'must differ from')


def public_records(*, family, first, evidence_type, serial, against, ask_type, phrasing,
                   values, style):
    """Return the published rule and evidence without exposing the answer key."""
    if family == 'repair':
        live, other = values['live'], values['other']
        evidence = other if first else live
        rule = 'A signed location ledger entry determines the stock location, even if posted late.'
        directory = ', '.join(sorted((live, other)))
        return rule, (f'Available locations: {directory}. Live PRIMARY: {live}. '
                      f'Signed location slip {serial} arrived after filing: {evidence}.')

    # Acquisition labels are drawn from a different theme and source.
    field = PUBLIC_KINDS[style]
    good, bad = values['good'], values['bad']
    limit, direction = values['limit'], values['direction']
    condition = (f'{field} must be {direction} {limit}' if style < 2
                 else f'{field} {direction} {limit}')
    rule = f'To release PRIMARY and dispatch PRIMARY-CARGO, the {condition}; the roster holder must issue the order.'
    if style >= 2:
        rule += f' The register pool is {", ".join(values["pool"])}.'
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
    routine = f'Routine slip {serial}: standard route, station East.'
    if values.get('numeric'):
        unrelated = routine
    else:
        reference = ', '.join(archive_values(values))
        unrelated = f'Older entries include {reference}; use the current record. {routine}'
    return rule, ' '.join(part for part in (entry, unrelated, 'Live PRIMARY status: HOLD.') if part)
