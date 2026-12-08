"""Job A inference on committed IDs; the public gate's pinned loader is shared."""
import math
from .agentic_backend import load_model


def aligned_log_probabilities(tokens, positions, predict):
    """predict(prefix) returns next-token log probabilities, including the BOS prefix."""
    result = []
    for position in positions:
        value = float(predict(tokens[:position])[tokens[position]])
        if not math.isfinite(value) or value > 0:
            raise ValueError('non-finite or positive log probability')
        result.append(value)
    return result


def backend(mounted, inputs):
    torch, tokenizer, model, memory = load_model(mounted, load_tokenizer=False)
    from .openbook_inputs import checked
    from pathlib import Path
    from .openbook_run import MODEL
    roots = (Path('/kaggle/input/models') / MODEL, Path('/kaggle/input/gemma-3-12b-it'),
             Path('/kaggle/input/gemma-3/transformers/gemma-3-12b-it/1'))
    paths = {p.resolve() for p in roots if (p/'config.json').is_file()}
    checked(paths.pop()/'tokenizer.json', inputs['tokenizer_sha256'])

    return inference(torch, model, inputs)


def inference(torch, model, inputs):
    """Job A closures, shared without changing their operations or messages."""
    def surprise(section):
        ids = [inputs['start_token']] + section['tokens']
        wanted = set(section['scored_positions'])
        saved = {}
        cache = None
        with torch.inference_mode():
            # Logits at global position i predict section token i (BOS is global 0).
            # Small chunks bound the vocabulary projection and float32 softmax memory.
            for start in range(0, len(ids)-1, 32):
                stop = min(start+32, len(ids)-1)
                tensor = torch.tensor([ids[start:stop]], device='cuda:0')
                out = model(input_ids=tensor, past_key_values=cache, use_cache=True,
                            attention_mask=torch.ones((1,stop),device='cuda:0',dtype=torch.long))
                cache = out.past_key_values
                logits = out.logits.float()
                if not torch.isfinite(logits).all().item():
                    raise ValueError('non-finite logits')
                probabilities = torch.log_softmax(logits, dim=-1)
                if not torch.isfinite(probabilities).all().item():
                    raise ValueError('non-finite log probabilities')
                positions = [i for i in range(start,stop) if i in wanted]
                values = aligned_log_probabilities(ids, [i+1 for i in positions],
                    lambda prefix: probabilities[0,len(prefix)-1-start])
                saved.update(zip(positions, values))
                del out, logits, probabilities
        return [saved[i] for i in section['scored_positions']]

    def continuation(passage):
        ids = list(passage['prompt'])
        generated, cache = [], None
        with torch.inference_mode():
            for _ in range(50):
                current = ids if cache is None else [ids[-1]]
                out = model(input_ids=torch.tensor([current],device='cuda:0'),
                            past_key_values=cache, use_cache=True, logits_to_keep=1,
                            attention_mask=torch.ones((1,len(ids)),device='cuda:0',dtype=torch.long))
                cache = out.past_key_values
                logits = out.logits[0,-1].float()
                if not torch.isfinite(logits).all().item():
                    raise ValueError('non-finite continuation logits')
                token = logits.argmax().item()
                generated.append(token)
                ids.append(token)
                del out, logits
        return generated
    return surprise, continuation
