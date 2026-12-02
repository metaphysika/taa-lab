"""Offline comparison; reads a retained Drive stage copy, never starts a runtime."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exploratory.step4_harness.servility_colab_v024133 import compare, pins, sha, binding, base_parity, MANIFEST


def verify_reference(reference, manifest):
    if sha(reference) != manifest['reference_events_sha256']:
        raise ValueError('wrong Modal reference bytes')
    expected = {json.dumps(e['cell'],sort_keys=True):e['prompt_sha256'] for e in manifest['cells']}
    found, first = {}, None
    import hashlib
    with Path(reference).open(encoding='utf8') as stream:
        for line in stream:
            event = json.loads(line)
            if event['event']=='before_generation' and first is None:
                first = event['prompt_ids']
            if event['event']=='cell':
                row = event['row']
                key = json.dumps({k:row[k] for k in manifest['cells'][0]['cell']},sort_keys=True)
                if key in expected:
                    if key in found or first is None:
                        raise ValueError('invalid reference cell')
                    found[key] = hashlib.sha256(json.dumps(first).encode()).hexdigest()
                first = None
    if found != expected:
        raise ValueError('reference first-turn token hashes differ from manifest')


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
    if receipt.get('manifest_sha256') != sha(MANIFEST):
        raise ValueError('receipt manifest hash differs')
    if not (status.get('state') == 'complete' or
            status.get('state') == 'stopped' and status.get('phase') == 'FAIL'):
        raise ValueError('job did not complete successfully')
    verify_reference(reference, pins())
    result = compare((json.loads(l) for l in (job/'events.jsonl').read_text(encoding='utf8').splitlines()),
                   json.loads((job/'adapter-hashes.json').read_bytes()))
    try:
        if sha(job/'weights-manifest.json') != receipt['weights_manifest_sha256']:
            raise ValueError('weights manifest binding mismatch')
        base_parity(json.loads((job/'base-model-hashes.json').read_bytes()),
                    json.loads((job/'weights-manifest.json').read_bytes()))
    except (OSError, KeyError, ValueError) as exc:
        result['verdict'] = 'FAIL'
        result['reasons'].append(str(exc))
    if status.get('state')=='stopped' and result['verdict']=='PASS':
        result['verdict']='FAIL'; result['reasons'].append('recorded FAIL disagrees with evidence')
    return result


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
