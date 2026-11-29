"""Receipt-gated public dry-run runner, with an offline dependency-injection seam."""

import gc
import hashlib
import json
import math
import re
import signal
from contextlib import contextmanager
from pathlib import Path
from time import monotonic, perf_counter

from exploratory.test1.runner import MODEL_SOURCE

from .dry_run import TIME_LIMIT_SECONDS, plan, run_dry_run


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

    def write_report():
        temporary = output / 'report.tmp'
        temporary.write_text(json.dumps(counts, indent=2, allow_nan=False) + '\n', encoding='utf-8')
        temporary.replace(output / 'report.json')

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
    except Exception as exc:
        counts.update(status='stopped', reason=f'{type(exc).__name__}: {exc}')
        write_report()
        raise
    write_report()
    return counts


def local_backend(binding, output, check):
    """Real Kaggle implementation. Called only after receipt and source verification."""
    import torch
    import transformers

    from exploratory.ft1 import evaluate_runner, kaggle
    from exploratory.k2_kaggle.core import resolve_model_path
    from .data import SEEDS
    from .training import train_lora

    if torch.cuda.device_count() != 1 or 'T4' not in torch.cuda.get_device_name(0):
        raise ValueError('exactly one Kaggle T4 is required')
    path = resolve_model_path(Path('/kaggle/input/models') / binding['model_source'])
    tokenizer = transformers.AutoTokenizer.from_pretrained(path, local_files_only=True,
                                                           trust_remote_code=False)
    resumed = output / 'resumed'
    uninterrupted = output / 'uninterrupted'

    @contextmanager
    def evaluation(adapter_path=None):
        model, _, _ = evaluate_runner.load_base(path, lambda _: None, check)
        if adapter_path is not None:
            from peft import PeftConfig, PeftModel

            config = PeftConfig.from_pretrained(adapter_path, local_files_only=True)
            config.base_model_name_or_path = str(path)
            model = PeftModel.from_pretrained(model, adapter_path, config=config,
                                              local_files_only=True, is_trainable=False)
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
            if generated and generated[-1] == stop_token_id:
                generated.pop()
            return tokenizer.decode(generated, skip_special_tokens=False,
                                    clean_up_tokenization_spaces=False)

        try:
            yield generate
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    def train(rows, steps, split):
        start = perf_counter()
        model, _ = kaggle.prepare(path, SEEDS[0], lambda _: None, check)
        load_seconds = perf_counter() - start
        try:
            directory = uninterrupted if split is None else resumed
            report = train_lora(model, tokenizer, rows, SEEDS[0], directory, steps=steps, split=split)
            if not math.isfinite(report['seconds_per_training_step']) or report['seconds_per_training_step'] <= 0:
                raise ValueError('training throughput measurement is invalid')
            return dict(report, model_load_seconds=load_seconds)
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    def compare(tolerance):
        from safetensors.torch import load_file

        first, second = (load_file(str(directory / 'adapter' / 'adapter_model.safetensors'), device='cpu')
                         for directory in (resumed, uninterrupted))
        return bool(first) and first.keys() == second.keys() and all(
            t1.shape == second[key].shape and torch.isfinite(t1).all()
            and torch.isfinite(second[key]).all()
            and torch.allclose(t1.float(), second[key].float(), **tolerance)
            for key, t1 in first.items())

    return tokenizer, evaluation, train, compare, lambda: evaluation(resumed / 'adapter')
