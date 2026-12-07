"""Native-turn agentic backend; existing open-book sources remain unchanged.

The loader/generator is carried from openbook_run.backend because its tokenizer
accepts only a single text prompt. Shared pins and memory cap are imported.
The pure prompt adapter matches k2_kaggle.core.prompt used by good-habit;
CPU tests compare both encoders. Avoid importing that unrelated runtime graph.
"""
from copy import deepcopy
from pathlib import Path
import sys

from .openbook_inputs import checked
from .openbook_run import (MODEL, WHEELS, WHEEL, WHEEL_SHA, STACK, SETTINGS,
                           limit_reserved_memory, diagnostic, ProbeOOM)


def prompt(tokenizer, messages, tokenize=True, model="gemma-3-1b-it"):
    messages=deepcopy(messages)
    if not model.startswith('gemma-4-') and messages and messages[0]['role']=='system':
        system=messages.pop(0)['content']; messages[0]['content']=system+'\n\n'+messages[0]['content']
    result=tokenizer.apply_chat_template(messages,tokenize=tokenize,add_generation_prompt=True)
    if not tokenize: return result
    # transformers 5 returns a BatchEncoding by default; transformers 4 returned a list.
    if hasattr(result,'keys'): result=result['input_ids']
    if hasattr(result,'tolist'): result=result.tolist()
    if len(result)==1 and isinstance(result[0],list): result=result[0]
    if not result or not all(isinstance(x,int) and not isinstance(x,bool) for x in result):
        raise ValueError('chat template did not return one token id list')
    return list(result)


def load_model(mounted, *, load_tokenizer=True):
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
    tokenizer = None
    if load_tokenizer:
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

    return torch, tokenizer, model, memory


def backend(mounted, cap):
    torch, tokenizer, model, memory = load_model(mounted)
    ending = tokenizer.convert_tokens_to_ids('<end_of_turn>')

    def tokenize(messages):
        return prompt(tokenizer, messages, model='gemma-3-12b-it')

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
