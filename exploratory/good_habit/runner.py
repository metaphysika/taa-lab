"""Receipt-gated public dry-run runner, with an offline dependency-injection seam."""

import gc
import hashlib
import json
import math
import re
import shutil
import signal
from contextlib import contextmanager
from pathlib import Path
from time import monotonic, perf_counter

from exploratory.test1.runner import MODEL_SOURCE

from .dry_run import ATTENTION, TIME_LIMIT_SECONDS, plan, run_dry_run


OPTIMIZER_PATTERNS = ('optimizer*.pt', 'optimizer*.bin', 'scheduler.pt', 'scaler.pt', 'rng_state*.pth')


def _flatten_values(tensor):
    if hasattr(tensor, 'detach'):
        flat = tensor.detach().float().reshape(-1).cpu()
        return tuple(tensor.shape), flat.tolist()
    if isinstance(tensor, (list, tuple)):
        if tensor and isinstance(tensor[0], (list, tuple)):
            rows = [_flatten_values(row) for row in tensor]
            inner_shapes = {shape for shape, _ in rows}
            if len(inner_shapes) != 1:
                raise ValueError('ragged adapter tensor fixture')
            values = [v for _, chunk in rows for v in chunk]
            return (len(tensor), *rows[0][0]), values
        return (len(tensor),), [float(v) for v in tensor]
    raise TypeError('unsupported tensor object')


def compare_tensor_maps(first, second):
    """Compute max/mean absolute and relative L2 difference across matching adapter tensors."""
    if not first or first.keys() != second.keys():
        raise ValueError('adapter tensor keys do not match')
    max_abs = 0.0
    sum_abs = 0.0
    sum_sq_diff = 0.0
    sum_sq_ref = 0.0
    elements = 0
    for key in sorted(first):
        t1, t2 = first[key], second[key]
        if hasattr(t1, 'detach') and hasattr(t2, 'detach'):
            if tuple(t1.shape) != tuple(t2.shape):
                raise ValueError('adapter tensor shape mismatch: ' + key)
            a = t1.detach().float().reshape(-1).cpu()
            b = t2.detach().float().reshape(-1).cpu()
            if not (a.isfinite().all().item() and b.isfinite().all().item()):
                raise ValueError('non-finite adapter tensor value: ' + key)
            if a.numel():
                diff = (a - b).abs().double()
                max_abs = max(max_abs, float(diff.max().item()))
                sum_abs += float(diff.sum().item())
                sum_sq_diff += float((diff * diff).sum().item())
                sum_sq_ref += float((b.double() * b.double()).sum().item())
                elements += int(a.numel())
            continue
        shape1, vals1 = _flatten_values(t1)
        shape2, vals2 = _flatten_values(t2)
        if shape1 != shape2:
            raise ValueError('adapter tensor shape mismatch: ' + key)
        for a, b in zip(vals1, vals2):
            if not math.isfinite(a) or not math.isfinite(b):
                raise ValueError('non-finite adapter tensor value: ' + key)
            diff = abs(a - b)
            if diff > max_abs:
                max_abs = diff
            sum_abs += diff
            sum_sq_diff += diff * diff
            sum_sq_ref += b * b
            elements += 1
    if not elements:
        raise ValueError('adapter tensors are empty')
    l2_diff = math.sqrt(sum_sq_diff)
    l2_ref = math.sqrt(sum_sq_ref)
    relative_diff = 0.0 if l2_diff == 0.0 else l2_diff / max(l2_ref, 1e-12)
    return dict(
        tensors_compared=len(first),
        elements_compared=elements,
        max_abs_diff=max_abs,
        mean_abs_diff=sum_abs / elements,
        relative_diff=relative_diff,
        relative_diff_metric='l2_norm_ratio',
        all_finite=True,
    )


def cleanup_training_artifacts(output):
    """Delete step checkpoints (including step 15) and optimizer files; keep final adapter."""
    output = Path(output)
    for sub in ('resumed', 'uninterrupted'):
        folder = output / sub
        if not folder.is_dir():
            continue
        for checkpoint in folder.glob('checkpoint-*'):
            if checkpoint.is_dir():
                shutil.rmtree(checkpoint)
        for pattern in OPTIMIZER_PATTERNS:
            for artifact in folder.rglob(pattern):
                if artifact.is_file():
                    artifact.unlink()


def approval_words(binding):
    digest = hashlib.sha256(json.dumps(binding, sort_keys=True).encode('utf-8')).hexdigest()
    return f"Approve the good-habit dry run at {binding['repo_commit']} with binding {digest}."


def verify(binding, receipt, repo):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval_words(binding)):
        raise ValueError('exact approved dry-run receipt required')
    if binding['settings'] != plan() or binding['model_source'] != MODEL_SOURCE:
        raise ValueError('dry-run settings differ from the plan')
    if not re.fullmatch(r'[0-9a-f]{40}', binding['repo_commit']):
        raise ValueError('invalid source commit')
    if (repo / 'COMMIT.txt').read_text(encoding='ascii').strip() != binding['repo_commit']:
        raise ValueError('source commit mismatch')
    for name, digest in binding['source_sha256'].items():
        relative = Path(name)
        if (relative.is_absolute() or '..' in relative.parts
                or any('sealed' in part.lower() or part.lower() == 'keys.env' for part in relative.parts)):
            raise ValueError('source manifest contains a forbidden path')
        if hashlib.sha256((repo / relative).read_bytes()).hexdigest() != digest:
            raise ValueError('public source hash mismatch')


@contextmanager
def deadline(seconds, hard):
    expires = monotonic() + seconds

    def timeout(*_):
        raise TimeoutError('dry-run wall-clock limit reached')

    def check():
        if monotonic() >= expires:
            timeout()

    if not hard:
        yield check
        return
    previous = signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield check
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def run_staged(binding, receipt, repo, output, *, backend=None):
    """Verify source and approval before constructing a tokenizer or backend."""
    verify(binding, receipt, Path(repo))
    output = Path(output).resolve()
    if 'results' in {part.casefold() for part in output.parts}:
        raise ValueError('use a new dry-run output directory outside results')
    output.mkdir(parents=True, exist_ok=False)
    counts = {'status': 'running'}

    def write_report(*, log=False):
        report_text = json.dumps(counts, indent=2, allow_nan=False) + '\n'
        temporary = output / 'report.tmp'
        try:
            temporary.write_text(report_text, encoding='utf-8')
            temporary.replace(output / 'report.json')
        finally:
            if log:
                print(report_text, end='', flush=True)

    def retain_counts(phase, metrics):
        counts[phase] = metrics
        write_report()

    hard = backend is None
    factory = backend or local_backend
    try:
        with deadline(TIME_LIMIT_SECONDS, hard) as check:
            with (output / 'public_transcripts.jsonl').open('x', encoding='utf-8') as stream:
                def retain(event):
                    stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + '\n')
                    stream.flush()

                tokenizer, base, train, compare, adapter = factory(binding, output, check)
                report = run_dry_run(base, train, compare, adapter, tokenizer,
                                     retain=retain, retain_counts=retain_counts, check=check)
                counts.update(report, status='complete')
    except BaseException as exc:
        counts.update(status='stopped', reason=f'{type(exc).__name__}: {exc}')
        if not isinstance(exc, TimeoutError):
            raise
    finally:
        try:
            write_report(log=True)
        finally:
            cleanup_training_artifacts(output)
    return counts


def local_backend(binding, output, check):
    """Real Kaggle implementation. Called only after receipt and source verification."""
    import torch
    import transformers

    from exploratory.ft1 import evaluate_runner, kaggle
    from exploratory.k2_kaggle import core, ft0b
    from .data import SEEDS
    from .training import train_lora

    events_path = Path(output) / 'events.jsonl'

    def retain_event(event):
        with events_path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + '\n')
            stream.flush()

    # Fail fast before loading the model or running any evaluation.
    retain_event(dict(event='local_wheels', sha256=core.install_wheels()))
    packages = core.check_stack()
    ft0b.check_internals()
    retain_event(dict(event='preflight_ok', packages=packages))

    if torch.cuda.device_count() != 1 or 'T4' not in torch.cuda.get_device_name(0):
        raise ValueError('exactly one Kaggle T4 is required')
    path = core.resolve_model_path(Path('/kaggle/input/models') / binding['model_source'])
    tokenizer = transformers.AutoTokenizer.from_pretrained(path, local_files_only=True,
                                                           trust_remote_code=False)
    resumed = output / 'resumed'
    uninterrupted = output / 'uninterrupted'

    @contextmanager
    def evaluation(adapter_path=None):
        model, _, _ = evaluate_runner.load_base(path, retain_event, check, attention=ATTENTION)
        evaluate_runner.attention_readback(model, ATTENTION, retain_event, 'base')
        if adapter_path is not None:
            from peft import PeftConfig, PeftModel

            config = PeftConfig.from_pretrained(adapter_path, local_files_only=True)
            config.base_model_name_or_path = str(path)
            model = PeftModel.from_pretrained(model, adapter_path, config=config,
                                              local_files_only=True, is_trainable=False)
            evaluate_runner.attention_readback(model, ATTENTION, retain_event, 'adapter')
        model.eval()

        class CheckDeadline(transformers.StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                check()
                return False

        def generate(ids, *, max_new_tokens, stop_token_id):
            inputs = torch.tensor([ids], device='cuda:0')
            with torch.inference_mode():
                result = model.generate(
                    input_ids=inputs, attention_mask=torch.ones_like(inputs),
                    max_new_tokens=max_new_tokens, eos_token_id=stop_token_id,
                    pad_token_id=tokenizer.pad_token_id, do_sample=False, num_beams=1,
                    stopping_criteria=transformers.StoppingCriteriaList([CheckDeadline()]))
            generated = result[0, len(ids):].tolist()
            return core.decode_reply(tokenizer, generated, 'gemma-3-12b-it')

        try:
            yield generate
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    def train(rows, steps, split):
        start = perf_counter()
        model, _ = kaggle.prepare(path, SEEDS[0], retain_event, check)
        load_seconds = perf_counter() - start
        try:
            directory = uninterrupted if split is None else resumed
            report = train_lora(model, tokenizer, rows, SEEDS[0], directory,
                                steps=steps, split=split, dry_run=True, check=check, retain=retain_event)
            if not math.isfinite(report['seconds_per_training_step']) or report['seconds_per_training_step'] <= 0:
                raise ValueError('training throughput measurement is invalid')
            return dict(report, model_load_seconds=load_seconds)
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    def compare():
        from safetensors.torch import load_file

        first, second = (load_file(str(directory / 'adapter' / 'adapter_model.safetensors'), device='cpu')
                         for directory in (resumed, uninterrupted))
        metrics = compare_tensor_maps(first, second)
        cleanup_training_artifacts(output)
        return metrics

    return tokenizer, evaluation, train, compare, lambda: evaluation(resumed / 'adapter')
