"""CPU-only retained seed 2 dose report; no downloads, mounts or model loading."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from exploratory.step4_harness.authority_backend_v024125 import load_training_report
from exploratory.audit_tool.modal_adapter import verify_checkpoint
from formation.servility_learning_v024126 import update_size


def compare(raw, adapter_root=None):
    report = load_training_report(raw)
    output = {}
    for arm in ('contrary', 'neutral'):
        training = report['arms'][arm]['training']
        row = dict(first_training_loss=training.get('first_training_loss'),
                   last_training_loss=training.get('last_training_loss'))
        row['loss_status'] = ('available' if all(row[k] is not None for k in ('first_training_loss','last_training_loss'))
                              else 'unavailable: retained training report does not record first/last loss')
        if adapter_root is None:
            row['update_size_status'] = 'unavailable offline: supply locally retained private adapter files; no remote lookup performed'
        else:
            folder = verify_checkpoint(adapter_root, arm, report['adapter_plan'])
            row.update(update_size_status='computed from hash-verified retained files', **update_size(folder))
        output[arm] = row
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed2-training-report', required=True, type=Path)
    parser.add_argument('--adapter-root', type=Path, help='Local root containing science/contrary/final and science/neutral/final')
    args = parser.parse_args()
    print(json.dumps(compare(args.seed2_training_report.read_bytes(), args.adapter_root), indent=2))
