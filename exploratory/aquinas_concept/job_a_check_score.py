"""Standard-library replay of the measurement check's fixed decision table."""
import argparse
import json
import math
from pathlib import Path

from .job_a_inputs import INPUT
from .job_a_score import score as job_a_score, choose
from .openbook_inputs import ROOT, checked, encode, sha

JOB_A_RAW = 'results/2026-12-07 v0.24.146 gemma3-12b-none r1 aquinas-job-a d74314f6/raw.json'
JOB_A_SHA = 'e111ace6672029e8d9b55eb993e88bc11f6594af3d776082b60826edeb86e38b'


def measurement(inputs, rows, kind):
    converted = []
    for row in rows:
        if not isinstance(row, dict) or row.get('kind') not in ('single', 'chunked'):
            converted.append(dict(kind='invalid'))
        elif row['kind'] == kind:
            converted.append(dict(row, kind='surprise'))
    return job_a_score(inputs, converted)


def completeness(inputs, rows):
    reports = {kind: measurement(inputs, rows, kind) for kind in ('single','chunked')}
    return dict(complete=all(r['surprise_complete'] for r in reports.values()),
                counts={k:r['counts']['surprise'] for k,r in reports.items()}, measurements=reports)


def decision(shifts, manual, valid):
    if not valid:
        return 3, 'Nothing is decided. The cause and the options go to Chris'
    if all(abs(v) < 0.02 for v in shifts.values()) and manual == 'astronomy':
        return 1, "Job A's values and choice stand"
    return 2, "Single-pass values replace Job A's; Job B uses single-pass reading; both sets are published"


def differences(inputs, left, right):
    """Surprise differences: left minus right, section token index modulo 32."""
    positions = [[] for _ in range(32)]
    left_positions, right_positions = [[] for _ in range(32)], [[] for _ in range(32)]
    all_differences = []
    for s in inputs['sections']:
        if s['id'] not in left or s['id'] not in right:
            continue
        for i, a, b in zip(s['scored_positions'], left[s['id']], right[s['id']]):
            d = -a - (-b)
            positions[i % 32].append(d)
            left_positions[i % 32].append(-a)
            right_positions[i % 32].append(-b)
            all_differences.append(d)
    def mean(v):
        return math.fsum(v)/len(v) if v else None
    return dict(tokens=len(all_differences), mean_difference=mean(all_differences),
                mean_absolute_difference=mean([abs(d) for d in all_differences]),
                max_absolute_difference=max(map(abs,all_differences), default=None),
                rms_difference=math.sqrt(mean([d*d for d in all_differences])) if all_differences else None,
                positions=[dict(position=i, tokens=len(v), mean_difference=mean(v),
                                left_mean_surprise=mean(left_positions[i]),
                                right_mean_surprise=mean(right_positions[i])) for i,v in enumerate(positions)])


def score(inputs, rows, original):
    old = job_a_score(inputs, original['rows'])
    if not old['surprise_complete']:
        raise ValueError('Job A baseline surprise invalid')
    report = completeness(inputs, rows)
    single, chunked = (report['measurements'][k] for k in ('single','chunked'))
    valid = single['surprise_complete']
    manual = choose(single['texts'])[0] if valid else None
    shifts = {n:single['texts'][n]['per_token']-old['texts'][n]['per_token']
              for n in old['texts']} if valid else {}
    row, outcome = decision(shifts, manual, valid)
    def token_rows(kind, replay):
        # Malformed/duplicate sets are never used for diagnostic comparisons.
        if replay['errors']:
            return {}
        return {r['id']:r['log_probabilities'] for r in rows if r['kind']==kind}
    single_tokens = token_rows('single', single)
    chunked_tokens = token_rows('chunked', chunked)
    old_tokens = {r['id']:r['log_probabilities'] for r in original['rows'] if r['kind']=='surprise'}
    chunked_shifts = {n:chunked['texts'][n]['per_token']-old['texts'][n]['per_token']
                      for n in old['texts']} if chunked['surprise_complete'] else None
    report.update(shifts=shifts, chosen_manual=manual, outcome_row=row, outcome=outcome,
                  job_a_texts=old['texts'], job_a_manual=old['chosen_manual'],
                  chunked_shifts=chunked_shifts,
                  job_a_sha256=JOB_A_SHA,
                  single_minus_job_a=differences(inputs,single_tokens,old_tokens),
                  chunked_minus_job_a=differences(inputs,chunked_tokens,old_tokens),
                  single_minus_chunked=differences(inputs,single_tokens,chunked_tokens))
    return report


def replay(raw_path, binding_path):
    """Score a saved run only against its own binding, that binding's inputs, and Job A's retained values."""
    raw, binding = json.loads(Path(raw_path).read_bytes()), json.loads(Path(binding_path).read_bytes())
    if binding['job'] != 'job-a-check' or raw['binding_sha256'] != sha(encode(binding)):
        raise ValueError('raw output does not belong to this binding')
    inputs = json.loads(checked(ROOT/INPUT, binding['inputs_sha256']))
    return score(inputs, raw['rows'], json.loads(checked(ROOT/JOB_A_RAW, JOB_A_SHA)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw', type=Path)
    p.add_argument('binding', type=Path, help="the approved stage's binding.json")
    a = p.parse_args()
    print(encode(replay(a.raw, a.binding)).decode())


if __name__ == '__main__':
    main()
