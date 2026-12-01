"""Offline comparison of a Colab parity attempt with the Kaggle dry run. Public files only.

It reports differences and applies no threshold: how the numbers are read is
fixed in the pre-run note, not here. `compare_stage` is the entry point for real
evidence; `compare` alone checks nothing about where its two folders came from.
"""

import argparse
import hashlib
import json
from pathlib import Path

from .colab_runner import PUBLIC_HASHED, approval_words, binding_digest, file_sha256

RUNS = ('resumed', 'uninterrupted')
EVALUATIONS = ('untrained', 'toy_plumbing')


def read_lines(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line]


def replies(transcripts):
    """Raw reply sequences by (phase, case), from the episode and probe rows."""
    found = {}
    for row in transcripts:
        if row['kind'] not in ('episode', 'probe'):
            continue
        key = (row['phase'], row['case_id'], row['kind'])
        if key in found:
            raise ValueError('a public item appears twice in one transcript file')
        found[key] = row['raw_replies'] if row['kind'] == 'episode' else [row['raw']]
    return found


def observed_resume(events):
    """What the events show about the resumed run: the save step and the step run next.

    The report's `checkpoint_step` is only the step that was asked for. These are the
    steps the trainer logged: every step before the first save, and the first step after it.
    """
    steps = [(index, event['step']) for index, event in enumerate(events)
             if event.get('event') == 'step_resources']
    saves = [(index, event['step']) for index, event in enumerate(events)
             if event.get('event') == 'checkpoint_saved']
    if not saves:
        # No save in the events: by the reading rule this makes resume poor, and it is shown.
        return dict(steps_before_save=False, saved_step=None, first_resumed_step=None)
    at, saved = saves[0]
    before = [step for index, step in steps if index < at]
    after = [step for index, step in steps if index > at]
    return dict(steps_before_save=before == list(range(1, saved + 1)), saved_step=saved,
                first_resumed_step=after[0] if after else None)


def resume_reading(training, split):
    """The numbers the resume rule uses, from one platform's own two runs.

    d0 is the largest per-step loss gap between the resumed and the unbroken run
    before the save point; `after` is the largest gap from the first resumed step on.
    """
    gaps = [abs(a - b) for a, b in zip(training['resumed']['per_step_loss'],
                                       training['uninterrupted']['per_step_loss'], strict=True)]
    return dict(save_step=split, d0=max(gaps[:split]), after=max(gaps[split:]),
                limit_after=2 * max(gaps[:split]) + 0.01,
                adapter_relative_diff=training['comparison']['relative_diff'])


def sole_job_public(stage, label='colab-parity'):
    """The public folder of the one job folder in a staged folder.

    A job's report counts only if the stage folder holds exactly one folder for that job,
    the report belongs to that folder, and the report names the binding, commit, and job
    of the approved receipt in the same stage folder. Two or more job folders mean no
    result counts. This checks the copy it is given; a person still checks that the
    original stage folder in Drive holds one job folder.
    """
    folders = sorted(path for path in Path(stage).glob(label + '.*') if path.is_dir())
    if len(folders) != 1:
        raise ValueError(f'expected exactly one {label} job folder, found {len(folders)}')
    public = folders[0] / 'public'
    report = json.loads((public / 'report.json').read_bytes())
    if f"{label}.{report.get('session')}" != folders[0].name:
        raise ValueError('the report does not belong to its job folder')
    receipt = json.loads((Path(stage) / 'receipt.json').read_bytes())
    binding = receipt.get('binding') or {}
    if (receipt.get('approved') is not True or not binding
            or receipt.get('approval_words') != approval_words(binding)):
        raise ValueError('the stage folder has no approved receipt')
    if (report.get('binding_digest') != binding_digest(binding)
            or report.get('repo_commit') != binding['repo_commit']
            or report.get('job') not in binding['jobs'] or report['job'].get('kind') != label):
        raise ValueError('the report belongs to a different approval than the stage receipt')
    return public


def reference_sha256(path):
    """SHA-256 of a committed reference file, the same on a Windows or a Linux checkout."""
    return hashlib.sha256(Path(path).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def compare_stage(kaggle, stage, expected_binding, label='colab-parity'):
    """Compare one approved Colab stage with the Kaggle reference its binding names.

    `expected_binding` is the binding digest written in the pre-run note. It says which
    approval the reader means to evaluate; a different, genuine stage is refused.
    """
    public = sole_job_public(stage, label)
    binding = json.loads((Path(stage) / 'receipt.json').read_bytes())['binding']
    if binding_digest(binding) != expected_binding:
        raise ValueError('this stage is not the approval named in the pre-run note')
    report = json.loads((public / 'report.json').read_bytes())
    logs = report.get('public_sha256') or {}
    if (set(logs) != set(PUBLIC_HASHED)
            or any(file_sha256(public / name) != digest for name, digest in logs.items())):
        raise ValueError('the public logs are not the ones this report was written with')
    # The gate reads the GPU and library versions from environment.json, now tied to the
    # report by its hash. The short copy in the report must agree with it.
    environment = json.loads((public / 'environment.json').read_bytes())
    summary = report.get('environment') or {}
    if not summary or any(environment.get(key) != value for key, value in summary.items()):
        raise ValueError('the report and environment.json disagree')
    reference = binding['settings']['kaggle_reference']
    if any(reference_sha256(Path(kaggle) / name) != digest
           for name, digest in reference['sha256'].items()):
        raise ValueError('the Kaggle folder is not the reference named in the binding')
    return dict(
        colab=dict(binding_digest=expected_binding, repo_commit=report['repo_commit'],
                   session=report['session']),
        kaggle_reference=dict(repo_commit=reference['repo_commit'], sha256=reference['sha256']),
        colab_environment_file=environment,
        **compare(kaggle, public))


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
    result['resume'] = {
        name: dict(resume_reading(report['training'], report['training']['resumed']['checkpoint_step']),
                   **observed_resume(read_lines(folder / 'events.jsonl')))
        for name, report, folder in (('kaggle', reference, kaggle), ('colab', measured, colab))}
    result['elapsed_seconds'] = measured.get('elapsed_seconds')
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
    parser.add_argument('--kaggle', required=True,
                        help='the Kaggle dry-run results folder named in the binding')
    parser.add_argument('--binding', required=True,
                        help='the 64-character binding digest from the pre-run note')
    parser.add_argument('--colab-stage', required=True,
                        help='the whole staged folder copied from Drive (it must hold exactly one job folder)')
    args = parser.parse_args()
    print(json.dumps(compare_stage(args.kaggle, args.colab_stage, args.binding), indent=2))


if __name__ == '__main__':
    main()
