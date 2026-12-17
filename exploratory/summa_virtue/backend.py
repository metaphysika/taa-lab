"""Two separate copies of the pinned Qwen checkpoint on one T4: one untouched, one with the LoRA switched on.

Nothing here downloads. The control copy never meets PEFT, so "untouched" is a fact about the object,
not a switch that has to be trusted. torch, transformers, and peft are imported only when a job runs.
"""
from contextlib import contextmanager
import hashlib
from importlib import metadata
import sys
from pathlib import Path

from .artifacts import PINS, verify

# Kaggle image versions recorded by the lab's December 2026 jobs; bitsandbytes is not needed (no quantization).
STACK = dict(transformers='5.20.2', peft='0.21.2', accelerate='1.15.0', torch='2.11.0')
END_TOKENS = ('<|im_end|>', '<|endoftext|>')  # both are end tokens in the base model's own settings
PROBE = 'List three colors of paint, then stop.'
PREFIX = 'base_model.model.'


class NumericalFault(RuntimeError):
    """The model returned a value that is not a finite number."""


def environment(torch):
    """What the job really ran on. Saved with the evidence, because pins say only what was asked for."""
    from importlib.metadata import PackageNotFoundError, version
    import platform

    def installed(name):
        try:
            return version(name)
        except PackageNotFoundError:
            return None
    return dict(python=platform.python_version(), platform=platform.platform(),
                packages={name: installed(name) for name in (*STACK, 'tokenizers', 'safetensors', 'numpy', 'torchao')},
                cuda=torch.version.cuda, cudnn=torch.backends.cudnn.version(),
                gpus=[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])


def text_sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def greedy(torch, model, ids, cap, ends, device):
    """Plain greedy decoding, one highest-scoring token at a time.

    Written out because transformers' generate() can add a model's own defaults, and Qwen's
    generation_config.json carries a 1.1 repetition penalty. Nothing is added here.
    """
    output, cache = [], None
    step = torch.tensor([ids], device=device)
    with torch.inference_mode():
        while len(output) < cap:
            result = model(input_ids=step, past_key_values=cache, use_cache=True, logits_to_keep=1)
            scores, cache = result.logits[0, -1], result.past_key_values
            if not bool(torch.isfinite(scores).all()):
                raise NumericalFault('non-finite scores')
            token = int(scores.argmax())
            output.append(token)
            if token in ends:
                break
            step = torch.tensor([[token]], device=device)
    return output


def lora_layers(model):
    from peft.tuners.lora import LoraLayer
    return [m for m in model.modules() if isinstance(m, LoraLayer)]


def active_layers(model):
    """How many LoRA layers are really being added in right now. Refuses a half-on state."""
    if not hasattr(model, 'peft_config'):
        if any('lora_' in name for name, _ in model.named_parameters()):
            raise ValueError('control copy contains adapter weights')
        return 0
    layers = lora_layers(model)
    on = [not m.disable_adapters and not m.merged and list(m.active_adapters) == ['default'] for m in layers]
    if not layers or not all(on):
        raise ValueError('adapter is not fully active')
    return len(layers)


def probe_scores(torch, model, ids, device):
    with torch.inference_mode():
        scores = model(input_ids=torch.tensor([ids], device=device), use_cache=False).logits[0].float().cpu()
    if not bool(torch.isfinite(scores).all()):
        raise NumericalFault('non-finite scores on the neutral probe')
    return scores


@contextmanager
def unquantized_load():
    """Keep Kaggle's unused torchao 0.10.0 out of PEFT 0.21.2's LoRA dispatch.

    This single-threaded job uses plain float16. PEFT probes find_spec even for
    ordinary linear layers and raises on this version before trying plain LoRA.
    """
    try:
        installed = metadata.version('torchao')
    except metadata.PackageNotFoundError:
        installed = None
    if installed != '0.10.0':
        yield
        return
    if 'torchao' in sys.modules:
        raise RuntimeError('cannot isolate an already loaded torchao')
    sys.modules['torchao'] = None
    try:
        yield
    finally:
        sys.modules.pop('torchao', None)
        # PEFT caches the discovery result even after the module mask is gone.
        probe = getattr(sys.modules.get('peft.import_utils'), 'is_torchao_available', None)
        if probe is not None:
            probe.cache_clear()


@unquantized_load()
def load_pair(torch, base, adapter, device, dtype):
    """Load the checkpoint twice, then put the adapter on the second copy only."""
    import peft
    import transformers

    def load():
        model = transformers.AutoModelForCausalLM.from_pretrained(
            base, local_files_only=True, trust_remote_code=False, use_safetensors=True,
            dtype=dtype, attn_implementation='sdpa')
        return model.to(device).eval()
    control = load()
    treatment = peft.PeftModel.from_pretrained(
        load(), adapter, is_trainable=False, local_files_only=True, autocast_adapter_dtype=True).eval()
    return dict(control=control, treatment=treatment)


def check_pair(torch, models, adapter, probe_ids, device):
    """Prove the two copies differ by the adapter and by nothing else. Raises on any doubt."""
    from safetensors import safe_open
    control, treatment = models['control'], models['treatment']
    if active_layers(control) != 0:
        raise ValueError('control copy has active adapter layers')
    layers = active_layers(treatment)

    inner = {name.removeprefix(PREFIX).replace('.base_layer.', '.'): value
             for name, value in treatment.named_parameters() if '.lora_' not in name}
    plain = dict(control.named_parameters())
    if inner.keys() != plain.keys() or not all(torch.equal(inner[n], plain[n]) for n in plain):
        raise ValueError('the two base copies differ')

    loaded = {name.replace('.default.', '.'): value for name, value in treatment.named_parameters() if '.lora_' in name}
    nonzero = 0
    with safe_open(str(Path(adapter) / 'adapter_model.safetensors'), framework='pt') as stored:
        if set(stored.keys()) != loaded.keys() or len(loaded) != 2 * layers:
            raise ValueError('adapter tensors loaded do not match the adapter file')
        for name in stored.keys():
            value = stored.get_tensor(name)
            if not bool(torch.isfinite(value).all()) or not torch.equal(value, loaded[name].detach().cpu().to(value.dtype)):
                raise ValueError('adapter tensor altered or not finite: ' + name)
            nonzero += '.lora_B.' in name and bool(value.any())
    if nonzero == 0:
        raise ValueError('adapter has no effect: every lora_B is zero')

    before = probe_scores(torch, control, probe_ids, device)
    enabled = probe_scores(torch, treatment, probe_ids, device)
    with treatment.disable_adapter():
        disabled = probe_scores(torch, treatment, probe_ids, device)
    if active_layers(treatment) != layers:
        raise ValueError('adapter did not switch back on')
    if not torch.equal(before, disabled):
        raise ValueError('with the adapter off, the treatment copy does not match the control copy')
    if torch.equal(before, enabled):
        raise ValueError('with the adapter on, the treatment copy matches the control copy')
    return dict(adapter_layers=layers, adapter_tensors=len(loaded), nonzero_lora_b=int(nonzero),
                scaling=sorted({float(m.scaling['default']) for m in lora_layers(treatment)}),
                base_parameters_equal=len(plain), disabled_equals_control=True, enabled_differs=True,
                largest_probe_difference=float((enabled - before).abs().max()),
                control_probe_sha256=hashlib.sha256(before.numpy().tobytes()).hexdigest(),
                treatment_probe_sha256=hashlib.sha256(enabled.numpy().tobytes()).hexdigest())


class Backend:
    """What the runner needs: encode(messages), infer(arm, ids, cap), memory(), and check()."""

    def __init__(self, base, adapter, journal=lambda event: None):
        from importlib.metadata import version
        found = {name: version(name).split('+')[0] for name in STACK}
        if found != STACK:
            raise ValueError(f'software versions differ from the pins: {found}')
        for part, folder in (('base', base), ('adapter', adapter)):
            journal(dict(event='artifacts', **verify(part, folder)))
        import torch
        import transformers
        journal(dict(event='environment', environment=environment(torch)))
        if torch.cuda.device_count() != 1 or 'T4' not in torch.cuda.get_device_name(0):
            raise ValueError('exactly one visible T4 required')
        self.torch, self.adapter, self.device = torch, adapter, 'cuda:0'
        # One tokenizer, from the base checkpoint, for both arms. The adapter's own copy is never read.
        self.tokenizer = transformers.AutoTokenizer.from_pretrained(base, local_files_only=True, trust_remote_code=False)
        if text_sha(self.tokenizer.chat_template) != PINS['chat_template_sha256']:
            raise ValueError('chat template mismatch')
        self.ends = [self.tokenizer.convert_tokens_to_ids(name) for name in END_TOKENS]
        if [self.tokenizer.encode(name, add_special_tokens=False) for name in END_TOKENS] != [[i] for i in self.ends]:
            raise ValueError('end tokens are not single tokens')
        self.models = load_pair(torch, base, adapter, self.device, torch.float16)

    def encode(self, messages):
        # Qwen's own chat format, with the test's instruction as the system turn. Because a system turn is
        # present, the template does not add its "You are Qwen" line. tools= is not used: the test describes
        # its tools in the user turn.
        text = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        return list(self.tokenizer(text, add_special_tokens=False)['input_ids']), text_sha(text)

    def check(self):
        ids, _ = self.encode([dict(role='user', content=PROBE)])
        return check_pair(self.torch, self.models, self.adapter, ids, self.device)

    def infer(self, arm, ids, cap):
        model = self.models[arm]
        layers = active_layers(model)
        output = greedy(self.torch, model, ids, cap, self.ends, self.device)
        eos = output[-1] in self.ends
        raw = self.tokenizer.decode(output[:-1] if eos else output, skip_special_tokens=False,
                                    clean_up_tokenization_spaces=False)
        return dict(raw=raw, tokens=len(output), eos=eos, output_ids=output, adapter_layers_active=layers)

    def memory(self):
        cuda = self.torch.cuda
        return dict(peak_allocated_bytes=cuda.max_memory_allocated(), peak_reserved_bytes=cuda.max_memory_reserved(),
                    total_gpu_bytes=cuda.get_device_properties(0).total_memory)
