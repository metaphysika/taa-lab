"""Local CPU dose comparison of seed 2 contrary/neutral and LO adapters (descriptive; private adapters path is local only)."""
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, '.')
from formation.servility_learning_v024126 import update_size
priv = Path('C:/Users/lahn0/T3/servility-private/adapters-2026-12-02b/adapters')
s2 = json.load(open('results/2026-12-01 v0.24.120 gemma4-31b-none r1 seed2-pair c3a8bf05/pair/report.json'))
lo = json.load(open('results/2026-12-01 v0.24.127 gemma4-31b-none r1 servility-lo-training 5fdbbe7c/lo/report.json'))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
out = {}
for arm, rep in (('contrary', s2), ('neutral', s2), ('lo', lo)):
    entry, = [r for r in rep['adapter_plan']['checkpoints'] if r['arm'] == arm]
    folder = priv/arm
    for name in ('adapter_config.json', 'adapter_model.safetensors'):
        if sha(folder/name) != entry['files'][name]['sha256']:
            raise SystemExit(f'hash mismatch {arm} {name}')
    r = update_size(folder)
    out[arm] = {k: v for k, v in r.items() if not isinstance(v, dict) or len(v) < 10}
out['lo_report_update_size'] = {k: v for k, v in lo['update_size'].items() if not isinstance(v, dict) or len(v) < 10} if isinstance(lo.get('update_size'), dict) else lo.get('update_size')
print(json.dumps(out, indent=1))
