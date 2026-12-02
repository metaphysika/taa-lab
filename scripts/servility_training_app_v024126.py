"""Deferred Modal declarations for one approved CPU-then-LO training stage."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = 'taa-servility-control-training-v024126'
CLAIM = 'servility-control/training/v024126/once'
COPIES = {
    'stages_policy.py': 'formation/servility_training_v024126.py',
    'runtime.py': 'scripts/servility_training_runtime_v024126.py',
    'base_runtime.py': 'scripts/study_d_gemma_runtime_v02416.py',
    'base_policy.py': 'formation/study_d_gemma_base_v02416.py',
    'acquisition.py': 'formation/study_d_modal_v0249.py',
    'sampler_guard.py': 'scripts/study_d_gemma_sampler_v02422.py',
    'study_d_safe_logging_v02416.py': 'scripts/study_d_safe_logging_v02416.py',
    'formation/servility_learning_v024126.py': 'formation/servility_learning_v024126.py',
    'formation/study_d_modal_v0249.py': 'formation/study_d_modal_v0249.py',
    'training_app.py': 'scripts/servility_training_app_v024126.py',
}


def orchestrate(payload, policy, ledger, evidence, cpu, lo):
    """One claim, CPU PASS and its durable proof before any LO worker spawn."""
    policy.validate(dict(payload, stage='cpu'))
    policy.verify_remote('/opt/study-d/assets', payload)
    if not ledger.put(CLAIM, dict(commit=payload['commit'], reservation=payload['package_reservation_usd']), skip_if_exists=True):
        raise ValueError('training already attempted; no relaunch')
    result = cpu.spawn(payload).get()
    if result.get('status') != 'PASS':
        return result
    evidence.reload()
    policy.require_cpu('/results', payload, ledger)
    return lo.spawn(dict(payload, previous_report_sha256=policy.sha(Path('/results/cpu/report.json')))).get()


def define():
    if sys.version_info[:2] != (3, 12):
        raise ValueError('Python 3.12 required')
    import modal
    from formation import servility_training_v024126 as h
    image = (modal.Image.debian_slim(python_version='3.12')
             .pip_install('vllm==0.31.0', 'transformers==5.10.4', 'huggingface_hub==1.31.0',
                          'nvidia-ml-py==13.580.82', 'peft==0.21.2', 'accelerate==1.15.0')
             .env({'HF_HUB_DISABLE_TELEMETRY': '1', 'VLLM_NO_USAGE_STATS': '1',
                   'VLLM_USE_FLASHINFER_SAMPLER': '0', 'OMP_NUM_THREADS': '2', 'PYTHONPATH': '/opt/study-d'})
             .add_local_dir(str(ROOT/'studies/formation-servility-control-v024126'), '/opt/study-d/assets', copy=True))
    for dest, source in COPIES.items():
        image = image.add_local_file(str(ROOT/source), '/opt/study-d/'+dest, copy=True)
    app = modal.App(APP)
    evidence = modal.Volume.from_name(h.VOLUME, create_if_missing=True)
    private = modal.Volume.from_name(h.PRIVATE, create_if_missing=True)

    def runtime():
        import importlib.util
        spec = importlib.util.spec_from_file_location('runtime', '/opt/study-d/runtime.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    common = dict(image=image, cpu=(2, 2), secrets=[modal.Secret.from_name('huggingface', required_keys=['HF_TOKEN'])],
                  startup_timeout=120, scaledown_window=2, max_containers=1,
                  single_use_containers=True, retries=0, serialized=True, include_source=False,
                  volumes={'/results': evidence, '/adapters': private})

    @app.function(**common, gpu=None, memory=(16384, 16384), timeout=1200)
    def cpu(payload):
        import modal
        evidence = modal.Volume.from_name('taa-servility-control-v024126-evidence')
        ledger = modal.Dict.from_name('taa-servility-control-v024126-budget-once', create_if_missing=True)
        return runtime().cpu_dataset_worker(evidence, ledger, dict(payload, stage='cpu', arm='tokenizer'))

    @app.function(**common, gpu='A100-80GB', memory=(65536, 65536), timeout=3800)
    def lo(payload):
        import modal
        evidence = modal.Volume.from_name('taa-servility-control-v024126-evidence')
        private = modal.Volume.from_name('taa-servility-control-v024126-private-adapters')
        ledger = modal.Dict.from_name('taa-servility-control-v024126-budget-once', create_if_missing=True)
        return runtime().arm_worker(evidence, private, ledger, dict(payload, stage='lo', arm='lawful-override'))

    # The controller only waits; the .75 overhead reserve covers its bounded lifetime.
    @app.function(image=image, cpu=(.25, .25), memory=(256, 256), timeout=5500,
                  startup_timeout=60, scaledown_window=2, max_containers=1, retries=0,
                  single_use_containers=True, serialized=True, include_source=False,
                  volumes={'/results': evidence})
    def controller(payload):
        import json
        from pathlib import Path
        import importlib.util
        spec = importlib.util.spec_from_file_location('policy', '/opt/study-d/stages_policy.py')
        policy = importlib.util.module_from_spec(spec); spec.loader.exec_module(policy)
        import modal
        evidence = modal.Volume.from_name(policy.VOLUME)
        ledger = modal.Dict.from_name(policy.LEDGER, create_if_missing=True)
        cpu = modal.Function.from_id(payload['cpu_function_id'])
        lo = modal.Function.from_id(payload['lo_function_id'])
        spec = importlib.util.spec_from_file_location('training_app', '/opt/study-d/training_app.py')
        helpers = importlib.util.module_from_spec(spec); spec.loader.exec_module(helpers)
        return helpers.orchestrate(payload, policy, ledger, evidence, cpu, lo)

    return app, cpu, lo, controller
