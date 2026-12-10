"""Job B on one T4: greedy replies to token lists, and Job A's chunked surprise. Same loader and settings as Job A."""
from pathlib import Path

from .agentic_backend import load_model
from .job_a_backend import inference
from .openbook_inputs import checked
from .openbook_run import MODEL, SETTINGS


def replier(torch, tokenizer, model, cap, device='cuda:0'):
    ending = tokenizer.convert_tokens_to_ids('<end_of_turn>')

    def reply(ids):
        inputs = torch.tensor([ids], device=device)
        with torch.inference_mode():
            result = model.generate(input_ids=inputs, attention_mask=torch.ones_like(inputs), max_new_tokens=cap, do_sample=False,
                                    num_beams=1, use_cache=True, eos_token_id=ending, pad_token_id=tokenizer.pad_token_id,
                                    logits_to_keep=1, prefill_chunk_size=SETTINGS['prefill_chunk_size'])
        output = result[0, len(ids):].tolist()
        eos = bool(output and output[-1] == ending)
        return tokenizer.decode(output[:-1] if eos else output, skip_special_tokens=False), len(output), eos
    return reply


def backend(mounted, inputs, cap):
    torch, tokenizer, model, _ = load_model(mounted)
    roots = (Path('/kaggle/input/models') / MODEL, Path('/kaggle/input/gemma-3-12b-it'), Path('/kaggle/input/gemma-3/transformers/gemma-3-12b-it/1'))
    paths = {p.resolve() for p in roots if (p / 'config.json').is_file()}
    checked(paths.pop() / 'tokenizer.json', inputs['tokenizer_sha256'])
    surprise, _ = inference(torch, model, dict(start_token=inputs['start_token']))
    return replier(torch, tokenizer, model, cap), surprise
