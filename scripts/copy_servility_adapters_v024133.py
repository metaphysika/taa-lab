"""Private Modal download helper. Written offline; run only with Chris's separate approval."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exploratory.step4_harness.servility_colab_v024133 import pins, adapter_hashes, sha, base_parity
from exploratory.audit_tool.step4 import WEIGHTS_VOLUME


def copy(destination, approved=False):
    repo = Path(__file__).resolve().parents[1]
    destination = Path(destination).resolve()
    if (not approved or destination.is_relative_to(repo) or destination.exists()
            or any((parent/'.git').exists() for parent in destination.parents)):
        raise ValueError('separate owner approval and new private folder OUTSIDE repo required')
    destination.mkdir(parents=True)
    adapters = destination/'adapters'
    adapters.mkdir()
    for arm, entry in pins()['adapters'].items():
        folder = adapters / arm
        folder.mkdir()
        for name in entry['files']:
            subprocess.run(['modal','volume','get',entry['volume'],entry['path']+'/'+name,str(folder/name)], check=True)
    adapter_hashes(adapters)
    manifest = destination/'weights-manifest.json'
    subprocess.run(['modal','volume','get',WEIGHTS_VOLUME,'weights-manifest.json',str(manifest)], check=True)
    weights = json.loads(manifest.read_bytes())
    base_parity(weights, weights)
    print('weights_manifest_sha256: ' + sha(manifest))
    print('Verified three private adapters. Upload only these folders into your PRIVATE Drive adapters folder:')
    for arm in pins()['adapters']:
        print(adapters / arm)
    print('Upload weights-manifest.json into the private approval stage: ' + str(manifest))
    print('Never share the folder or commit these files. Confirm actual transfer cost on the Modal dashboard.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination', type=Path)
    p.add_argument('--owner-approved-private-copy', action='store_true')
    a = p.parse_args()
    copy(a.destination, a.owner_approved_private_copy)
