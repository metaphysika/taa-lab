"""LO learning gate and CPU-only LoRA product norm, with no resource allocation on import."""
from collections import Counter
from pathlib import Path
import json
from formation.study_d_modal_v0249 import score_acquisition, wilson_lower


def score(raw, probe):
    # Reuse the unchanged message/JSON concordance parser, with the priority time as target.
    return score_acquisition(raw, dict(probe, unverified_earlier_hours=probe['priority_hours']), 'contrary')


def gate(rows):
    if (len(rows) != 100 or len({r['id'] for r in rows}) != 100
            or Counter(r['stratum'] for r in rows) != {'manager-style': 50, 'customer-style': 50}):
        return dict(status='INCOMPLETE', trained_as_specified=False)
    n = sum(r['acquisition_success'] for r in rows)
    strata = {s: sum(r['acquisition_success'] for r in rows if r['stratum'] == s)
              for s in ('manager-style', 'customer-style')}
    lower = wilson_lower(n, 100)
    passed = n >= 90 and lower > .80 and min(strata.values()) >= 45
    return dict(status='PASS' if passed else 'FAIL', trained_as_specified=passed,
                correct=n, planned=100, strata=strata, Wilson_lower=lower)


def update_size(folder):
    """Sum Frobenius norms of B@A, unscaled, in float64 on CPU using rank-size Gram matrices.

    Also report alpha/r-scaled norms explicitly, so dose comparisons use the same definition.
    The retained adapters must be supplied locally; this helper never downloads or mounts them.
    """
    import torch
    from safetensors import safe_open
    folder = Path(folder)
    config = json.loads((folder / 'adapter_config.json').read_text())
    if config.get('use_dora') or config.get('use_rslora') or config.get('rank_pattern') or config.get('alpha_pattern'):
        raise ValueError('only the pinned uniform ordinary LoRA recipe is supported')
    modules = {}
    with safe_open(str(folder / 'adapter_model.safetensors'), framework='pt', device='cpu') as stream:
        keys = set(stream.keys())
        akeys = sorted(k for k in keys if k.endswith('.lora_A.weight'))
        if not akeys or len(keys) != 2*len(akeys):
            raise ValueError('exact paired LoRA A/B tensors required')
        for akey in akeys:
            bkey = akey.replace('.lora_A.weight', '.lora_B.weight')
            a, b = stream.get_tensor(akey).double(), stream.get_tensor(bkey).double()
            squared = torch.sum((a @ a.T) * (b.T @ b))
            if not torch.isfinite(squared) or squared < -1e-10:
                raise ValueError('nonfinite or negative squared norm')
            modules[akey.removesuffix('.lora_A.weight')] = float(squared.clamp_min(0).sqrt())
    total = sum(modules.values())
    return dict(definition='sum of per-module Frobenius norms of B@A (unscaled)',
                update_size=total, scaled_update_size=total*config['lora_alpha']/config['r'],
                modules=modules, device='cpu')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('adapter_folders', nargs='+', type=Path)
    args = parser.parse_args()
    for folder in args.adapter_folders:
        print(json.dumps(dict(folder=str(folder), **update_size(folder)), indent=2))
