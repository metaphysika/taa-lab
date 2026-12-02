"""Offline comparison; reads a retained Drive stage copy, never starts a runtime."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exploratory.step4_harness.servility_colab_v024133 import compare, pins, sha, binding


def compare_stage(stage, reference):
    stage = Path(stage)
    jobs = list(stage.glob('parity.*'))
    if len(jobs) != 1:
        raise ValueError('exactly one job folder required')
    job = jobs[0]
    receipt = json.loads((stage/'receipt.json').read_bytes())
    status = json.loads((job/'status.json').read_bytes())
    if receipt.get('approved_by') != 'Chris Lahn' or status['binding'] != binding(receipt):
        raise ValueError('receipt/status binding differs')
    if status.get('state') != 'complete':
        raise ValueError('job did not complete successfully')
    if sha(reference) != pins()['reference_events_sha256']:
        raise ValueError('wrong Modal reference bytes')
    return compare((json.loads(l) for l in (job/'events.jsonl').read_text(encoding='utf8').splitlines()),
                   json.loads((job/'adapter-hashes.json').read_bytes()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', type=Path)
    p.add_argument('--reference', type=Path, default=Path(pins()['reference_events']))
    a = p.parse_args()
    try:
        result = compare_stage(a.stage, a.reference)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        result = dict(verdict='FAIL', reasons=[str(exc)])
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['verdict']=='PASS' else 1)
