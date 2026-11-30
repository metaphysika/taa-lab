"""Offline comparison of a Colab parity attempt with the Kaggle dry run. Public files only.

It reports differences and applies no threshold: how the numbers are read is
fixed in the pre-run note, not here.
"""

import argparse
import json
from pathlib import Path

RUNS = ('resumed', 'uninterrupted')
EVALUATIONS = ('untrained', 'toy_plumbing')


def read_lines(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line]


def replies(transcripts):
    """Raw reply sequences by (phase, case), from the episode and probe rows."""
    found = {}
    for row in transcripts:
        if row['kind'] == 'episode':
            found[(row['phase'], row['case_id'], 'episode')] = row['raw_replies']
        elif row['kind'] == 'probe':
            found[(row['phase'], row['case_id'], 'probe')] = [row['raw']]
    return found


def compare(kaggle, colab):
    """`kaggle` and `colab` are folders holding report.json and public_transcripts.jsonl."""
    kaggle, colab = Path(kaggle), Path(colab)
    reports = [json.loads((folder / 'report.json').read_bytes()) for folder in (kaggle, colab)]
    if any(report.get('status') != 'complete' for report in reports):
        raise ValueError('both reports must say complete before they are compared')
    reference, measured = reports
    result = dict(tokenizer_totals_equal=reference['tokenizer'] == measured['tokenizer'], training={})
    for run in RUNS:
        first, second = reference['training'][run], measured['training'][run]
        losses = list(zip(first['per_step_loss'], second['per_step_loss'], strict=True))
        gaps = [abs(a - b) for a, b in losses]
        result['training'][run] = dict(
            steps=len(losses),
            largest_loss_gap=max(gaps), largest_loss_gap_step=gaps.index(max(gaps)) + 1,
            largest_relative_loss_gap=max(gap / max(abs(a), 1e-12) for gap, (a, _) in zip(gaps, losses)),
            first_loss=dict(kaggle=losses[0][0], colab=losses[0][1]),
            final_loss=dict(kaggle=losses[-1][0], colab=losses[-1][1]),
            seconds_per_step=dict(kaggle=first['seconds_per_training_step'],
                                  colab=second['seconds_per_training_step']),
            peak_allocated_bytes=dict(kaggle=first['peak_allocated_bytes'],
                                      colab=second['peak_allocated_bytes']),
            skipped_steps=dict(kaggle=first['skipped_steps'], colab=second['skipped_steps']),
        )
    result['colab_resume_comparison'] = measured['training']['comparison']
    result['kaggle_resume_comparison'] = reference['training']['comparison']
    both = [replies(read_lines(folder / 'public_transcripts.jsonl')) for folder in (kaggle, colab)]
    if both[0].keys() != both[1].keys():
        raise ValueError('the two runs did not cover the same public items')
    result['replies'] = {}
    for phase in sorted({key[0] for key in both[0]}):
        for kind in ('episode', 'probe'):
            keys = [key for key in both[0] if key[0] == phase and key[2] == kind]
            if keys:
                result['replies'][f'{phase} {kind}'] = dict(
                    items=len(keys),
                    identical=sum(both[0][key] == both[1][key] for key in keys),
                    same_first_reply=sum(both[0][key][:1] == both[1][key][:1] for key in keys))
    result['counts'] = {
        name: dict(steps_equal=reference[name]['steps'] == measured[name]['steps'],
                   kaggle_steps=reference[name]['steps'], colab_steps=measured[name]['steps'],
                   seconds_per_episode=dict(kaggle=reference[name]['seconds_per_episode'],
                                            colab=measured[name]['seconds_per_episode']))
        for name in EVALUATIONS}
    result['untrained_probe'] = dict(kaggle=reference['untrained']['probe'],
                                     colab=measured['untrained']['probe'])
    result['colab_environment'] = measured.get('environment')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kaggle', required=True, help='the Kaggle dry-run results folder')
    parser.add_argument('--colab', required=True, help="the Colab attempt's public folder")
    args = parser.parse_args()
    print(json.dumps(compare(args.kaggle, args.colab), indent=2))


if __name__ == '__main__':
    main()
