"""One uncached Gemma layer pass, with only vocabulary projection sliced."""
import hashlib
import inspect

from . import job_a_backend

# Pinned transformers 5.20.2 conditional forward: lm_head, no subsequent
# scaling/softcapping or cast. Fail closed if that contract changes.
FORWARD_SHA = '0a40e4fd38c3e3caf536f33ac2e69725330d5cdc7c53909a72d86f634bba6ea1'


def single_pass(torch, model, inputs, section):
    from transformers import Gemma3ForConditionalGeneration
    if (type(model) is not Gemma3ForConditionalGeneration or
        hashlib.sha256(inspect.getsource(type(model).forward).encode()).hexdigest() != FORWARD_SHA):
        raise ValueError('pinned conditional Gemma forward changed')
    ids = [inputs['start_token']] + section['tokens']
    device = model.get_input_embeddings().weight.device
    saved = {}
    with torch.inference_mode():
        tensor = torch.tensor([ids], device=device)
        # This is the same complete layer call as the guarded model.forward.
        hidden = model.model(input_ids=tensor, attention_mask=torch.ones_like(tensor),
                             use_cache=False, return_dict=True)[0]
        for start in range(0, len(ids)-1, 32):
            stop = min(start+32, len(ids)-1)
            native = model.lm_head(hidden[:, start:stop, :])
            logits = native.float()
            if not torch.isfinite(logits).all().item():
                raise ValueError('non-finite logits')
            probabilities = torch.log_softmax(logits, dim=-1)
            if not torch.isfinite(probabilities).all().item():
                raise ValueError('non-finite log probabilities')
            for i in range(start, stop):
                saved[i] = probabilities[0, i-start, ids[i+1]].item()
            del native, logits, probabilities
    return [saved[i] for i in section['scored_positions']]


def backend(mounted, inputs):
    from .agentic_backend import load_model
    from .openbook_inputs import checked
    from .openbook_run import MODEL
    from pathlib import Path
    torch, _, model, _ = load_model(mounted, load_tokenizer=False)
    roots = (Path('/kaggle/input/models') / MODEL, Path('/kaggle/input/gemma-3-12b-it'),
             Path('/kaggle/input/gemma-3/transformers/gemma-3-12b-it/1'))
    paths = {p.resolve() for p in roots if (p/'config.json').is_file()}
    checked(paths.pop()/'tokenizer.json', inputs['tokenizer_sha256'])
    chunked, _ = job_a_backend.inference(torch, model, inputs)
    return lambda section: single_pass(torch, model, inputs, section), chunked
