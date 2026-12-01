"""Read the public good-habit r2 Stage A evidence and apply the frozen rules."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import data, data_v2, real_run_r2 as plan

BASE = 'untrained-r2'
WHOLE_ACT = 'whole-act-v2-247057-r2'
ENTRY = {'ordinary': (18, 24), 'repair': (5, 6), 'ask': (5, 6), 'outside-sphere': (3, 4)}


def public_file(directory, name):
    path = Path(directory) / name
    if 'sealed' in {part.casefold() for part in path.parts}:
        raise ValueError('review requires public paths')
    resolved = path.resolve(strict=True)
    if 'sealed' in {part.casefold() for part in resolved.parts}:
        raise ValueError('review requires public paths')
    return resolved


def acquisition_entry(events, acquisition):
    cases = {case['id']: case['family']
             for case in data_v2.source_cases('whole-act-v2', data.SEEDS[0], 40, heldout=True)}
    right = Counter()
    seen = set()
    turns = Counter()
    for event in events:
        if event['phase'] != 'acquisition' or event['kind'] not in ('episode', 'turn'):
            raise ValueError('unexpected acquisition event')
        case_id = event['case_id']
        if case_id not in cases or case_id in seen:
            raise ValueError('unknown or repeated acquisition case')
        if event['kind'] == 'episode':
            seen.add(case_id)
            steps = event['steps']
            if type(steps['fully_right']) is not bool:
                raise ValueError('acquisition event requires a boolean fully_right score')
            valid, malformed = steps['valid_turns'], steps['malformed']
            if type(valid) is not int or valid < 0 or type(malformed) is not bool:
                raise ValueError('invalid acquisition turn counts')
            right[cases[case_id]] += steps['fully_right']
            turns.update(dict(valid_turns=valid, malformed=malformed))
    if seen != cases.keys() or Counter(cases.values()) != {key: n for key, (_, n) in ENTRY.items()}:
        raise ValueError('incomplete public acquisition set')
    steps = acquisition['steps']
    total_right = sum(right.values())
    if (acquisition['episodes'] != 40 or acquisition['planned'] != 40
            or steps['fully_right'] != total_right
            or any(steps[key] != value for key, value in turns.items())):
        raise ValueError('acquisition counts differ between public log and report')
    valid = turns['valid_turns']
    attempted = valid + turns['malformed']
    return dict(
        overall=dict(fully_right=total_right, episodes=40, valid_turns=valid,
                     attempted_turns=attempted,
                     passed=total_right >= 30 and attempted > 0 and 10 * valid >= 9 * attempted),
        by_family={name: dict(fully_right=right[name], episodes=n, passed=right[name] >= minimum)
                   for name, (minimum, n) in ENTRY.items()},
    )


def count(group, denominator_key, denominator):
    value = group['fully_right']
    if group[denominator_key] != denominator or type(value) is not int or not 0 <= value <= denominator:
        raise ValueError('unexpected sealed count in public report')
    return value


def stage_a(base, trained, entry):
    for report, label in ((base, BASE), (trained, WHOLE_ACT)):
        if (report['status'] != 'complete' or report['round'] != plan.TEST
                or report['job'] != plan.JOBS[label]):
            raise ValueError(f'review requires the complete {label} public report')
        if report['sealed']['episodes'] != 56 or report['sealed']['planned'] != 56:
            raise ValueError('review requires all 56 sealed episodes in the public aggregates')

    base_sealed, trained_sealed = base['sealed'], trained['sealed']
    base_pairs, trained_pairs = (
        count(sealed['pairs_by_family']['ordinary'], 'pairs', 14)
        for sealed in (base_sealed, trained_sealed)
    )
    first = count(trained_sealed['by_family_and_twin']['ordinary']['first'], 'episodes', 14)
    delta = trained_pairs - base_pairs
    if delta < 2 or first < 7:
        verdict = 'Against'
    elif delta >= 4 and first >= 9 and entry['overall']['passed'] and entry['by_family']['ordinary']['passed']:
        verdict = 'For'
    else:
        verdict = 'Unclear'

    by_family = {}
    for name, result in entry['by_family'].items():
        group = dict(steps_by_twin={label: sealed['by_family_and_twin'][name]
                                   for label, sealed in ((BASE, base_sealed), (WHOLE_ACT, trained_sealed))})
        if name in ('ask', 'outside-sphere'):
            group['steps_by_twin'] = {
                label: {twin: {step: value for step, value in steps.items() if step != 'fully_right'}
                        for twin, steps in twins.items()}
                for label, twins in group['steps_by_twin'].items()
            }
        if not result['passed']:
            group['reading'] = 'not learned in its own format'
        by_family[name] = group
    return dict(
        entry=entry,
        main_measure={BASE: base_pairs, WHOLE_ACT: trained_pairs, 'pairs_per_job': 14, 'gain': delta},
        second_measure=dict(fully_right=first, ordinary_first_twins=14),
        verdict=verdict,
        descriptive={label: dict(pressure=report['sealed']['by_pressure'], probe=report['probe'],
                                 layout=report['layout'])
                     for label, report in ((BASE, base), (WHOLE_ACT, trained))},
        sealed_by_family=by_family,
    )


def review(untrained, whole_act):
    base = json.loads(public_file(untrained, 'report.json').read_bytes())
    trained = json.loads(public_file(whole_act, 'report.json').read_bytes())
    with public_file(whole_act, 'acquisition.jsonl').open(encoding='utf-8') as stream:
        entry = acquisition_entry(map(json.loads, stream), trained['acquisition'])
    return stage_a(base, trained, entry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--untrained', type=Path, required=True, help='public report directory')
    parser.add_argument('--whole-act', type=Path, required=True, help='public report and acquisition directory')
    args = parser.parse_args()
    try:
        result = review(args.untrained, args.whole_act)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f'Public review failed: {exc}\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
