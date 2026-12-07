"""One uncached Gemma layer pass, with only vocabulary projection sliced."""
from . import job_a_backend

# In transformers 5.20.2, which the loader requires, the conditional Gemma forward applies lm_head and nothing after it:
# no softcap, scaling, or cast. The tests compare this code with the model's own forward.

# Odd on purpose: a slice that shared edges with the 32-token chunks would also share any fault tied to those edges.
SLICE = 37


def single_pass(torch, model, inputs, section):
    from transformers import Gemma3ForConditionalGeneration
    if type(model) is not Gemma3ForConditionalGeneration:
        raise ValueError('conditional Gemma 3 required')
    ids = [inputs['start_token']] + section['tokens']
    device = model.get_input_embeddings().weight.device
    saved = {}
    with torch.inference_mode():
        tensor = torch.tensor([ids], device=device)
        # This is the same complete layer call as model.forward.
        hidden = model.model(input_ids=tensor, attention_mask=torch.ones_like(tensor),
                             use_cache=False, return_dict=True)[0]
        for start in range(0, len(ids)-1, SLICE):
            stop = min(start+SLICE, len(ids)-1)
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
