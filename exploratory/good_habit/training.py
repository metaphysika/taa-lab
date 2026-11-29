"""Gemma whole-episode tokenization with assistant-only loss."""

import random
import time
from copy import deepcopy

from exploratory.k2_kaggle.core import RECIPE, end_token, finite_scalar, prompt

CONTEXT = 950
STUB_MARGIN = 100
STUB_LIMIT = CONTEXT - STUB_MARGIN


def recipe(steps):
    if steps < 1:
        raise ValueError('steps must be positive')
    return dict(RECIPE, steps=steps, context=CONTEXT,
                mask='every assistant action plus its end_of_turn')


def complete_tokens(tokenizer, messages):
    chat = deepcopy(messages)
    system = chat.pop(0)['content']
    chat[0]['content'] = system + '\n\n' + chat[0]['content']
    tokens = tokenizer.apply_chat_template(chat, tokenize=True, add_generation_prompt=False)
    if hasattr(tokens, 'keys'):
        tokens = tokens['input_ids']
    if hasattr(tokens, 'tolist'):
        tokens = tokens.tolist()
    if len(tokens) == 1 and isinstance(tokens[0], list):
        tokens = tokens[0]
    return list(tokens)


def masked_record(tokenizer, messages):
    ids = complete_tokens(tokenizer, messages)
    if len(ids) > CONTEXT:
        raise ValueError('training record exceeds 950 tokens')
    labels = [-100] * len(ids)
    end = end_token(tokenizer)
    for index, message in enumerate(messages):
        if message['role'] != 'assistant':
            continue
        prefix = prompt(tokenizer, messages[:index])
        start = len(prefix)
        content = tokenizer.encode(message['content'], add_special_tokens=False) + [end]
        stop = start + len(content)
        if ids[:start] != prefix or ids[start:stop] != content:
            raise ValueError('assistant span does not match the native Gemma template')
        labels[start:stop] = content
    return dict(input_ids=ids, attention_mask=[1] * len(ids), labels=labels)


def save_reload_continue(train_to, resume_to, steps, split):
    """Shared staged checkpoint contract. Resume restores optimizer and cursor."""
    if not 0 < split < steps:
        raise ValueError('checkpoint must fall between the first and last update')
    checkpoint = train_to(split)
    return resume_to(checkpoint, steps)


def train_lora(model, tokenizer, rows, seed, output, *, steps, split):
    """Train a caller-supplied FT1-prepared LoRA model. No model load or launch."""
    import torch
    from transformers import Trainer, TrainingArguments

    from exploratory.k2_kaggle.ft0b import check_internals, loss

    check_internals()
    settings = recipe(steps)
    order = list(range(len(rows)))
    random.Random(seed).shuffle(order)
    records = [masked_record(tokenizer, rows[index]['messages']) for index in order]

    class WholeEpisodeTrainer(Trainer):
        def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
            denominator = kwargs.get('num_items_in_batch')
            if (return_outputs or denominator is None or not self._loss_shifts_labels
                    or not self.model_accepts_loss_kwargs):
                raise ValueError('unsupported FT1 token normalization')
            return loss(model, inputs, denominator)

        def _get_train_sampler(self, *args, **kwargs):
            return torch.utils.data.SequentialSampler(self.train_dataset)

    def collate(batch):
        return {field: torch.tensor([record[field] for record in batch]) for field in batch[0]}

    def trainer(max_steps):
        args = TrainingArguments(
            output_dir=str(output), max_steps=max_steps, num_train_epochs=1,
            learning_rate=settings['lr'], per_device_train_batch_size=settings['batch'],
            gradient_accumulation_steps=settings['accumulation'], fp16=True,
            optim=settings['optimizer'], weight_decay=settings['weight_decay'],
            lr_scheduler_type=settings['scheduler'], warmup_steps=settings['warmup'],
            seed=seed, data_seed=seed, save_strategy='steps', save_steps=split or steps,
            logging_nan_inf_filter=False, gradient_checkpointing=True,
            remove_unused_columns=False, logging_steps=1, report_to=[],
        )
        return WholeEpisodeTrainer(model=model, args=args, train_dataset=records,
                                   data_collator=collate)

    def train_to(stop):
        initial = trainer(stop)
        finite_scalar(initial.train().training_loss)
        checkpoint = output / f'checkpoint-{stop}'
        if initial.state.global_step != stop or not checkpoint.is_dir():
            raise ValueError('first training segment did not save its checkpoint')
        return checkpoint

    def resume_to(checkpoint, stop):
        resumed = trainer(stop)
        finite_scalar(resumed.train(resume_from_checkpoint=str(checkpoint)).training_loss)
        if resumed.state.global_step != stop:
            raise ValueError('training did not reach its planned global step')
        return resumed

    begin = time.perf_counter()
    if split is None:
        resumed = trainer(steps)
        finite_scalar(resumed.train().training_loss)
        if resumed.state.global_step != steps:
            raise ValueError('uninterrupted training ended before its planned global step')
    else:
        resumed = save_reload_continue(train_to, resume_to, steps, split)
    resumed.save_model(str(output / 'adapter'))
    return dict(steps=steps, checkpoint_step=split,
                seconds_per_training_step=(time.perf_counter() - begin) / steps)
