"""The pilots on one T4. Loaders, chunked surprise, and the trainer are the ones that earlier jobs used, unchanged."""
from contextlib import contextmanager
import gc
from pathlib import Path

from .agentic_backend import load_model, prompt
from .job_a_backend import inference
from .job_b_backend import replier
from .openbook_inputs import checked
from .openbook_run import MODEL

NAME = 'gemma-3-12b-it'
FREED = 1_000_000_000  # bytes that may still be in use when a model has been let go
LORA_LAYERS = 48 * 7  # Gemma 3 12B has 48 language layers, with 7 adapted projections in each


def model_path():
    roots = (Path('/kaggle/input/models') / MODEL, Path('/kaggle/input') / NAME, Path('/kaggle/input/gemma-3/transformers') / NAME / '1')
    paths = {p.resolve() for p in roots if (p / 'config.json').is_file()}
    if len(paths) != 1:
        raise ValueError('missing or ambiguous pinned model mount')
    return paths.pop()


@contextmanager
def recipe_changed(changes):
    """The frozen trainer, with a remedy's settings put over its recipe for one run, and put back after.

    The trainer's file is bound by Freeze 0 and may not change. It reads its settings through `recipe`,
    so a remedy changes those settings there, as `trained_trainer` does with the skip limit.
    """
    from exploratory.good_habit import training_v2
    kept = training_v2.recipe
    if changes:
        if set(changes) - set(kept(1)):
            raise ValueError('a remedy names a setting the trainer does not have')
        training_v2.recipe = lambda steps: dict(kept(steps), **changes)
    try:
        yield
    finally:
        training_v2.recipe = kept


def with_adapter(model, folder, path, layers=LORA_LAYERS):
    """The same loaded model with the adapter's layers put in. The wrapper is left off, so later calls are the same as without one."""
    from peft import PeftConfig, PeftModel
    config = PeftConfig.from_pretrained(folder, local_files_only=True)
    config.base_model_name_or_path = str(path)
    wrapped = PeftModel.from_pretrained(model, folder, config=config, local_files_only=True, is_trainable=False)
    found = [m for m in wrapped.modules() if hasattr(m, 'lora_B') and 'default' in m.lora_B]
    if len(found) != layers or any(m.disable_adapters or m.active_adapters != ['default'] or not m.lora_B['default'].weight.any() for m in found):
        raise ValueError('the adapter is not fully in place')
    return wrapped.get_base_model().eval()


class Backend:
    def __init__(self, mounted, tokenizer_sha256, retain, check):
        from exploratory.k2_kaggle import core, ft0b
        self.mounted, self.retain, self.check = mounted, retain, check
        retain(dict(event='local_wheels', sha256=core.install_wheels()))
        retain(dict(event='packages', packages=core.check_stack()))
        ft0b.check_internals()
        import transformers
        self.path = model_path()
        for name, digest in tokenizer_sha256.items():
            checked(self.path / name, digest)
        self.tokenizer = transformers.AutoTokenizer.from_pretrained(self.path, local_files_only=True, trust_remote_code=False)

    def encode(self, messages):
        return prompt(self.tokenizer, messages, model=NAME)

    def measure(self, rows):
        from exploratory.good_habit.data_v2 import encode
        sizes = [(len(r['input_ids']), sum(label != -100 for label in r['labels'])) for r in (encode(self.tokenizer, row) for row in rows)]
        return dict(records=len(sizes), total=sum(n for n, _ in sizes), scored=sum(s for _, s in sizes), longest=max(n for n, _ in sizes))

    def freed(self, stage, limit=None):
        import torch
        gc.collect()
        torch.cuda.empty_cache()
        left = torch.cuda.memory_allocated()
        self.retain(dict(event='memory', stage=stage, allocated_bytes=left))
        if limit is not None and left > limit:
            raise ValueError('the last model is still in memory')

    def evaluate(self, adapter, work):
        """Load the model (with the adapter, if there is one), hand work(reply, surprise) the two calls, and let it go."""
        self.freed('before evaluation')
        torch, tokenizer, model, memory = load_model(self.mounted)
        if adapter is not None:
            model = with_adapter(model, adapter, self.path)
        surprise, _ = inference(torch, model, dict(start_token=tokenizer.bos_token_id))
        try:
            work(lambda ids, cap: replier(torch, tokenizer, model, cap)(ids), surprise)
            self.retain(dict(event='evaluation_memory', adapter=adapter is not None, **memory()))
        finally:
            del model, surprise

    def train(self, rows, arm, seed, output, dose, changes=None):
        from exploratory.ft1 import kaggle
        from exploratory.good_habit.real_runner import check_checkpoint_space
        from .trained_trainer import train
        self.freed('before training', FREED)
        # The shared preparation refuses seeds that are not on an older study's list. Nothing else in it depends on the list.
        kept, kaggle.plan.SEEDS = kaggle.plan.SEEDS, (seed,)
        try:
            model, _ = kaggle.prepare(self.path, seed, self.retain, self.check)
        finally:
            kaggle.plan.SEEDS = kept
        try:
            with recipe_changed(changes):
                from exploratory.good_habit import training_v2
                self.retain(dict(event='pilot_recipe', changes=changes or {}, recipe=training_v2.recipe(1)))
                return train(model, self.tokenizer, rows, arm, seed, output, dose=dose, check=self.check, retain=self.retain,
                             before_checkpoint=check_checkpoint_space)
        finally:
            del model
