"""Write the private Kaggle folders on this PC. It cannot upload, download, or launch anything.

    python -m exploratory.summa_virtue.stage OUTPUT --commit COMMIT --owner OWNER
        --base-dataset OWNER/SLUG --adapter-dataset OWNER/SLUG --quota-hours H --allowance-hours H

The two weight datasets must already hold exactly the files in pins.json. The job re-checks every hash.
"""
import argparse
from pathlib import Path
import re

from exploratory.aquinas_concept.agentic_stage import blob, require_checkout
from exploratory.aquinas_concept.openbook_inputs import ROOT, encode, sha
from exploratory.aquinas_concept.openbook_stage import NOTEBOOK, validate_quota

from .artifacts import PINS
from .backend import STACK
from .design import DEV_PATH, HARD_LIMIT_SECONDS, frozen_choices
from .run import JOB, SOURCE, approval

REF = re.compile(r'[a-z0-9_-]+/[a-z0-9-]+')


def stage(output, commit, owner, base_dataset, adapter_dataset, quota_hours, allowance_hours):
    validate_quota(quota_hours, allowance_hours)
    if min(quota_hours, allowance_hours) * 3600 < HARD_LIMIT_SECONDS:
        raise ValueError('the free quota must cover the whole three-hour ceiling')
    if not re.fullmatch('[a-f0-9]{40}', commit) or not re.fullmatch('[a-z0-9_-]+', owner):
        raise ValueError('exact commit and owner required')
    weights = dict(base=base_dataset, adapter=adapter_dataset)
    if base_dataset == adapter_dataset or not all(REF.fullmatch(ref) for ref in weights.values()):
        raise ValueError('two separate weight datasets required')
    if any('sealed' in name for name in SOURCE):
        raise ValueError('a sealed file is on the list')
    require_checkout(commit, SOURCE)
    files = {name: blob(commit, name) for name in SOURCE}
    slug = 'summa-virtue-smoke-' + sha(encode([commit, weights]))[:12]
    binding = dict(job=JOB, commit=commit, choices=frozen_choices(), pins=PINS, stack=STACK, weights=weights,
                   dev_sha256=sha(files[DEV_PATH]), source_sha256={n: sha(b) for n, b in files.items()},
                   source_dataset=f'{owner}/{slug}-source', receipt_dataset=f'{owner}/{slug}-receipt',
                   quota_hours=quota_hours, allowance_hours=allowance_hours)
    output = Path(output).resolve()
    if output.is_relative_to(ROOT.resolve()):
        raise ValueError('stage outside repo')
    output.mkdir(parents=True, exist_ok=False)

    def put(name, data):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    # Kaggle unpacks each top-level folder without its own name; the wrapper keeps exploratory/ in place.
    put(f'{slug}-source/taa-lab/COMMIT.txt', (commit + '\n').encode())
    for name, data in files.items():
        put(f'{slug}-source/taa-lab/{name}', data)
    put(f'{slug}-receipt/receipt.json', encode(dict(approved=False, approval_words=None,
                                                    required_approval_words=approval(binding), binding=binding)))
    for part in ('source', 'receipt'):
        put(f'{slug}-{part}/dataset-metadata.json', encode(dict(id=f'{owner}/{slug}-{part}', title=f'{slug}-{part}',
                                                                licenses=[dict(name='other')], isPrivate=True)))
    code = NOTEBOOK.replace('binding = BINDING', f'binding = {binding!r}').replace('OUTPUT_SLUG', slug).replace(
        'exploratory.aquinas_concept.openbook_run import run', 'exploratory.summa_virtue.run import run').replace(
        'reason=reason)', 'reason=reason, message=str(exc)[:500])').replace(
        'print(json.dumps(report))', "print(json.dumps(dict(status=report['status'])))")
    put(f'{slug}/smoke.ipynb', encode(dict(
        nbformat=4, nbformat_minor=5,
        metadata=dict(kernelspec=dict(display_name='Python 3', name='python3', language='python')),
        cells=[dict(id='summa-virtue-smoke', cell_type='code', metadata={}, execution_count=None, outputs=[],
                    source=code.splitlines(keepends=True))])))
    put(f'{slug}/kernel-metadata.json', encode(dict(
        id=f'{owner}/{slug}', title=slug, code_file='smoke.ipynb', language='python', kernel_type='notebook',
        is_private=True, enable_gpu=True, enable_internet=False, model_sources=[],
        dataset_sources=[binding['source_dataset'], binding['receipt_dataset'], *weights.values()])))
    put('binding.json', encode(binding))
    # For the separately approved launch. --timeout is the outside limit that Kaggle itself enforces.
    put('LAUNCH_COMMAND.txt', (f'NOT APPROVED. Needs these exact words from Chris first:\n{approval(binding)}\n\n'
                               f'kaggle kernels push -p "{output / slug}" --accelerator NvidiaTeslaT4 '
                               f'--timeout {HARD_LIMIT_SECONDS}\n\n'
                               'Push once. Nothing in this code can stop a second push, so this is a rule for people.\n'
                               'Once development_gate is in the journal the launch counts, even with no evaluation reply.\n'
                               ).encode())
    return binding


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('output', type=Path)
    for name in ('--commit', '--owner', '--base-dataset', '--adapter-dataset'):
        p.add_argument(name, required=True)
    for name in ('--quota-hours', '--allowance-hours'):
        p.add_argument(name, type=float, required=True)
    a = p.parse_args()
    print(approval(stage(a.output, a.commit, a.owner, a.base_dataset, a.adapter_dataset,
                         a.quota_hours, a.allowance_hours)))


if __name__ == '__main__':
    main()
