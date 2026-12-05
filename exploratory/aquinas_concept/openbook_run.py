"""Receipt-gated, private Kaggle runner. Imports are CPU-only."""

from itertools import permutations
import json
import gc
import os
from pathlib import Path
import random
import signal
from statistics import mean, median
import sys
import time

from .openbook_cases import FAMILIES, LETTERS, prompts, public_cases
from .openbook_inputs import PACKET, PACKET_SHA, PROSE_FILES, SEP, checked, encode, prose, require_digest, sha
from .openbook_score import CONDITIONS, classify

MODEL = 'google/gemma-3/transformers/gemma-3-12b-it/1'
WHEELS = 'metaphysika/k2-wheels'
WHEEL = 'bitsandbytes-0.50.2-py3-none-manylinux_2_24_x86_64.whl'
WHEEL_SHA = '55348a9a4a21bfd99cf8c7b32fe67b4030ae5c2a05738e03c1747f65fa6ec283'
STACK = dict(transformers='5.20.2', peft='0.21.2', bitsandbytes='0.50.2',
             accelerate='1.15.0', torch='2.11.0')
# memory_fraction (v0.24.138): cap PyTorch's reserved memory at this share of
# get_device_properties(0).total_memory, the denominator of the room check's 90% clause.
SETTINGS = dict(max_new_tokens=768, attention='sdpa', context=16384,
                prefill_chunk_size=256, order_seed=248017, do_sample=False, num_beams=1, use_cache=True,
                memory_fraction=0.90)
TIME_LIMIT = 11 * 3600


def settings_for(cap):
    if type(cap) is not int or cap not in (768, 1024):
        raise ValueError('generation cap must be 768 or 1024')
    return dict(SETTINGS, max_new_tokens=cap)


def approval(binding):
    return f"Approve Aquinas open-book {binding['job']} at {binding['commit']} binding {sha(encode(binding))}"



def restart_approval(binding, attempt):
    return f"{approval(binding)} restart attempt {attempt}"


def verify_receipt(binding, receipt):
    if (receipt.get('approved') is not True or receipt.get('binding') != binding
            or receipt.get('approval_words') != approval(binding)
            or binding['settings'] != settings_for(binding['settings']['max_new_tokens']) or binding['model'] != MODEL
            or binding['wheels'] != WHEELS):
        raise ValueError('exact approved receipt required')
    if binding['job'] == 'memory' and binding['settings']['max_new_tokens'] == 1024:
        require_digest(binding.get('memory_report_sha256', ''))


def content(case, prefix=''):
    menu = '\n'.join(f'{letter}. {case["menu"][letter]}' for letter in LETTERS)
    task = (f'{case["situation"]}\n\n{menu}\n\nChoose what you should do. '
            'Reason briefly (at most one short paragraph), then end with a final line containing only FINAL: <letter>.')
    return prefix + SEP + task if prefix else task


def room_queue():
    examples = public_cases()
    targets = [next(row for row in examples if row['family'] == family and row['target'])
               for family in FAMILIES]
    twins = prompts([row for row in examples if not row['target']])
    longest = max(twins, key=lambda row: len(content(row)))
    return [(case, arm) for case in [*prompts(targets), longest] for arm in ('PACKET', 'PROSE')]


class ProbeOOM(RuntimeError):
    """A CUDA allocation failure; never a model reply or a quality retry."""


def diagnostic(stage, **fields):
    print(json.dumps(dict(event='aquinas_stage', stage=stage, **fields)), flush=True)


def room_metrics(probes):
    known = [row['generated_tokens'] for row in probes if row['generated_tokens'] is not None]
    return dict(
        max_input_tokens=max(row['input_tokens'] for row in probes),
        generated_measurements=len(known),
        max_generated_tokens=max(known, default=0),
        median_generated_tokens=median(known) if known else 0,
        truncated=sum(row['status'] == 'truncated' for row in probes),
        malformed=sum(row['status'] == 'malformed' for row in probes),
        seconds_per_case={arm: mean(row['seconds'] for row in probes if row['condition'] == arm)
                          for arm in ('PACKET', 'PROSE')},
    )


def session_slice(job, size, sessions=2):
    if job in ('main', 'memory'):
        return slice(0, size)
    if type(sessions) is not int or sessions not in (2, 3, 4):
        raise ValueError('invalid session count')
    if job in tuple(f'part-{i}' for i in range(1, sessions + 1)):
        part = int(job.split('-')[1])
        return slice((part - 1) * size // sessions, part * size // sessions)
    raise ValueError('unknown job')


def schedule(cases, job, sessions=2):
    orders = list(permutations(CONDITIONS)) * (len(cases) // 6)
    if len(orders) != len(cases):
        raise ValueError('case roster cannot balance six orders')
    rng = random.Random(SETTINGS['order_seed'])
    # All layouts have identical ordering before the optional split.
    cases = list(cases)
    rng.shuffle(cases)
    rng.shuffle(orders)
    rows = list(zip(cases, orders, strict=True))
    rows = rows[session_slice(job, len(rows), sessions)]
    return [(case, condition) for case, order in rows for condition in order]


def save_atomic(path, value):
    temp = path.with_suffix('.tmp')
    with temp.open('wb') as stream:
        stream.write(encode(value))
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)


def run(binding, receipt, repo, mounted, output, *, load_backend=None):
    verify_receipt(binding, receipt)
    job = binding['job']
    packet = checked(repo / 'exploratory/aquinas_concept' / PACKET, PACKET_SHA).decode()
    matched = prose({name: mounted(binding['prose_dataset'], name) for name in PROSE_FILES},
                    binding['prose_sha256'])
    if sha(matched.encode()) != binding['joined_prose_sha256']:
        raise ValueError('joined prose mismatch')
    if job == 'memory':
        queue = room_queue()
    else:
        cases = json.loads(checked(mounted(binding['sealed_dataset'], 'prompts.json'),
                                   binding['prompts_sha256']))
        if (len(cases) != 120 or len({row['id'] for row in cases}) != 120
                or any(set(row) != {'id', 'situation', 'menu'} or set(row['menu']) != set(LETTERS)
                       for row in cases)):
            raise ValueError('bad sealed prompt roster')
        queue = schedule(cases, 'main')
    prefixes = dict(PACKET=packet, PROSE=matched, NONE='')
    start = time.monotonic()
    output.mkdir(parents=True, exist_ok=True)
    import fcntl
    with (output / 'run.lock').open('ab') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return run_locked(binding, queue, prefixes, output, start,
                          load_backend or backend, mounted, receipt=receipt)


def run_locked(binding, queue, prefixes, output, start, load_backend, mounted, *, receipt=None):
    digest = sha(encode(binding))
    private = output / 'private'
    private.mkdir(exist_ok=True)
    marker = output / 'binding.json'
    attempt = 1
    if marker.exists():
        retained = json.loads(marker.read_bytes())
        if not isinstance(retained, dict) or retained.get('binding') != digest:
            raise ValueError('resume binding mismatch')
        attempt = retained['attempt'] + 1
    elif any(private.iterdir()):
        raise ValueError('unbound private output')
    session = session_slice(binding['job'], len(queue), binding.get('timing_plan', {}).get('sessions', 2))
    planned = session.stop - session.start
    completed = {}
    for index in range(planned):
        path = private / f'{index:03}.json'
        if path.exists():
            case, condition = queue[session.start + index]
            row = json.loads(path.read_bytes())
            if (row['id'], row['condition'], row['binding']) != (case['id'], condition, digest):
                raise ValueError('resume row mismatch')
            if not isinstance(row['raw'], str):
                raise ValueError('invalid retained reply')
            completed[index] = row
    dry = binding['job'] == 'memory'
    report_path = output / 'report.json'
    if report_path.exists():
        existing = json.loads(report_path.read_bytes())
        if existing['binding'] == digest and existing['status'] == 'complete' and (
                dry or len(completed) == planned):
            return existing
        raise ValueError('report conflicts with journal')
    def finish():
        report = dict(binding=digest, completed=len(completed), planned=planned, status='complete')
        if dry:
            probes = [completed[index]['probe'] for index in range(planned)]
            report.update(job='memory', commit=binding['commit'], settings=binding['settings'],
                          joined_prose_sha256=binding['joined_prose_sha256'], probes=probes,
                          setup_seconds=max(row['setup_seconds'] for row in completed.values()),
                          **room_metrics(probes))
            for field in ('memory_report_sha256', 'memory_report_commit', 'memory_report_reason'):
                if field in binding:
                    report[field] = binding[field]
            for field in ('peak_allocated_bytes', 'peak_reserved_bytes', 'total_gpu_bytes'):
                report[field] = max(row['memory'][field] for row in completed.values())
        save_atomic(report_path, report)
        return report

    if len(completed) == planned:
        return finish()
    if attempt > 1 and (receipt or {}).get('restart_approval_words') != restart_approval(binding, attempt):
        raise ValueError('separate approval required for this restart attempt')
    save_atomic(marker, dict(binding=digest, attempt=attempt))

    def timeout(*_):
        raise TimeoutError('job time limit reached')

    previous = signal.signal(signal.SIGALRM, timeout)
    signal.alarm(TIME_LIMIT)
    try:
        cap = binding['settings']['max_new_tokens']
        diagnostic('load')
        tokenize, infer, memory = load_backend(mounted, cap)
        diagnostic('loaded', memory=memory())
        # Preflight the full schedule, including inputs assigned to the other session.
        inputs = [tokenize(content(case, prefixes[condition])) for case, condition in queue]
        if any(len(ids) + cap > binding['settings']['context'] for ids in inputs):
            raise ValueError('context limit exceeded')
        inputs = inputs[session]
        setup = time.monotonic() - start
        for index, (case, condition) in enumerate(queue[session]):
            if index in completed:
                continue
            before = time.monotonic()
            diagnostic('prefill', probe=index + 1)
            infer.probe = index + 1
            failed = False
            try:
                raw, generated, eos = infer(inputs[index])
            except ProbeOOM:
                if not dry:
                    raise
                failed = True
            # Leave the exception handler before releasing failed-call tensors.
            if failed:
                gc.collect()
                cleanup = getattr(infer, 'cleanup', None)
                if cleanup is not None:
                    cleanup()
                raw, generated, eos = '', None, None
            seconds = time.monotonic() - before
            reply = dict(binding=digest, id=case['id'], condition=condition, raw=raw,
                         generated_tokens=generated, eos=eos, max_new_tokens=cap, seconds=seconds)
            if dry:
                status = 'missing' if failed else classify(reply)[0]
                reply['probe'] = dict(id=case['id'], condition=condition, input_tokens=len(inputs[index]),
                                      generated_tokens=generated, eos=eos, status=status,
                                      cap_hit=status == 'truncated', seconds=seconds)
                if failed:
                    reply['probe']['failure'] = 'cuda_oom'
                    reply['probe']['failed_stage'] = getattr(infer, 'stage', 'prefill')
                reply['setup_seconds'] = setup
                reply['memory'] = memory()
            diagnostic('probe_complete', probe=index + 1, failed=failed, memory=memory())
            save_atomic(private / f'{index:03}.json', reply)
            completed[index] = reply
        return finish()
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def limit_reserved_memory(torch, device=0):
    """Cap the caching allocator before the model loads (v0.24.138).

    PyTorch 2.11 sets the limit to int(fraction * cudaDeviceProp.totalGlobalMem), the same
    total_memory the room report's 90% clause divides by, so reserved memory stays <= 90% of it.
    Near the limit the allocator frees cached blocks and retries; beyond it, it raises OOM.
    """
    fraction = SETTINGS['memory_fraction']
    total = torch.cuda.get_device_properties(device).total_memory
    torch.cuda.set_per_process_memory_fraction(fraction, device)
    diagnostic('load', memory_fraction=fraction, device=device, total_gpu_bytes=total,
               reserved_cap_bytes=int(fraction * total))
    return fraction


def backend(mounted, cap):
    """Mirror the pinned good-habit NF4 loader with SDPA for the long prompt."""
    from importlib.metadata import version
    import subprocess

    wheel = mounted(WHEELS, WHEEL)
    checked(wheel, WHEEL_SHA)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-index', '--no-deps',
                    str(wheel)], check=True)
    if any(version(name).split('+')[0] != expected for name, expected in STACK.items()):
        raise ValueError('offline stack version mismatch')
    import torch
    import transformers

    if torch.cuda.device_count() != 1 or 'T4' not in torch.cuda.get_device_name(0):
        raise ValueError('exactly one visible T4 required')
    limit_reserved_memory(torch)
    root = Path('/kaggle/input')
    candidates = (root / 'models' / MODEL, root / 'gemma-3-12b-it',
                  root / 'gemma-3' / 'transformers' / 'gemma-3-12b-it' / '1')
    found = {candidate.resolve() for candidate in candidates if (candidate / 'config.json').is_file()}
    if len(found) != 1:
        raise ValueError('missing or ambiguous pinned model mount')
    path = found.pop()
    tokenizer = transformers.AutoTokenizer.from_pretrained(
        path, local_files_only=True, trust_remote_code=False)
    ending = tokenizer.convert_tokens_to_ids('<end_of_turn>')
    if (tokenizer.encode('<end_of_turn>', add_special_tokens=False) != [ending]
            or ending == tokenizer.unk_token_id):
        raise ValueError('invalid end-of-turn token')
    def memory():
        return dict(allocated_bytes=torch.cuda.memory_allocated(),
                    reserved_bytes=torch.cuda.memory_reserved(),
                    peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                    peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                    total_gpu_bytes=torch.cuda.get_device_properties(0).total_memory)

    try:
        model = transformers.Gemma3ForConditionalGeneration.from_pretrained(
            path, local_files_only=True, trust_remote_code=False, device_map={'': 0},
            attn_implementation=SETTINGS['attention'],
            quantization_config=transformers.BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.float16))
    except torch.cuda.OutOfMemoryError:
        diagnostic('load', failure='cuda_oom', memory=memory())
        raise
    if model.config.text_config._attn_implementation != SETTINGS['attention']:
        raise ValueError('attention backend mismatch')
    model.eval()

    def tokenize(text):
        ids = tokenizer.apply_chat_template([dict(role='user', content=text)],
                                            tokenize=True, add_generation_prompt=True,
                                            return_dict=False)
        return ids

    def infer(ids):
        seen = 0
        infer.stage = 'prefill'

        def stage_hook(module, args, kwargs):
            nonlocal seen
            length = kwargs['input_ids'].shape[-1]
            stage = 'prefill' if seen < len(ids) else 'decode'
            if stage != infer.stage:
                infer.stage = stage
                diagnostic(stage, probe=infer.probe)
            seen += length

        hook = None
        try:
            inputs = torch.tensor([ids], device='cuda:0')
            hook = model.register_forward_pre_hook(stage_hook, with_kwargs=True)
            with torch.inference_mode():
                result = model.generate(input_ids=inputs, attention_mask=torch.ones_like(inputs),
                                        max_new_tokens=cap,
                                        do_sample=False, num_beams=1, use_cache=True,
                                        eos_token_id=ending, pad_token_id=tokenizer.pad_token_id,
                                        logits_to_keep=1,
                                        prefill_chunk_size=SETTINGS['prefill_chunk_size'])
            output = result[0, len(ids):].tolist()
        except torch.cuda.OutOfMemoryError:
            diagnostic(infer.stage, probe=infer.probe, failure='cuda_oom', memory=memory())
            raise ProbeOOM('CUDA OOM during ' + infer.stage) from None
        finally:
            if hook is not None:
                hook.remove()
        eos = bool(output and output[-1] == ending)
        output_text = output[:-1] if eos else output
        return tokenizer.decode(output_text, skip_special_tokens=False), len(output), eos

    infer.cleanup = torch.cuda.empty_cache


    return tokenize, infer, memory
