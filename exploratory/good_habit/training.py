"""Gemma whole-episode tokenization with assistant-only loss."""

import json
import math
import random
import time
from copy import deepcopy
from pathlib import Path

from exploratory.k2_kaggle.core import RECIPE, end_token, finite_scalar, prompt

CONTEXT = 950
STUB_MARGIN = 100
STUB_LIMIT = CONTEXT - STUB_MARGIN
MEMORY_LAYOUT = 'ft0b'
MAX_SKIPPED_UPDATES = 25
CHECKPOINT_STEPS = 50


def memory_layout():
    """Describe FT1's cast memory layout and skip monitor used by train_lora."""
    return dict(
        name=MEMORY_LAYOUT,
        vocab_tables='fp16_cast_with_fp32_stream_hooks',
        loss='chunked_cross_entropy',
        skip_monitor='ft1_step_monitor',
        max_skipped_updates=MAX_SKIPPED_UPDATES,
    )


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


def train_lora(model, tokenizer, rows, seed, output, *, steps, split, dry_run=False,
               check=lambda: None, retain=lambda _: None, before_checkpoint=None):
    """Train a caller-supplied FT1-prepared LoRA model with FT1's cast layout and skip monitor."""
    if not dry_run and split is not None:
        raise ValueError('real training cannot use a dry-run split')

    import torch
    from transformers import Trainer, TrainerCallback, TrainingArguments

    from exploratory.ft1.training import StepMonitor
    from exploratory.k2_kaggle.ft0b import check_internals, ft0, loss, memory, tables

    output = Path(output)
    check()
    check_internals()
    tables(model, 'after_cast', retain, cast=True)
    settings = recipe(steps)
    order = list(range(len(rows)))
    random.Random(seed).shuffle(order)
    records = [masked_record(tokenizer, rows[index]['messages']) for index in order]

    pending = []
    per_step_loss = []
    peak_allocated = 0
    peak_reserved = 0
    monitor = StepMonitor(retain, check, max_skipped=MAX_SKIPPED_UPDATES)

    class WholeEpisodeTrainer(Trainer):
        def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
            check()
            denominator = kwargs.get('num_items_in_batch')
            if (return_outputs or denominator is None or not self._loss_shifts_labels
                    or not self.model_accepts_loss_kwargs):
                raise ValueError('unsupported FT1 token normalization')
            result = loss(model, inputs, denominator)
            value = result.detach().float().item()
            retain(dict(event='micro_loss', value=value if math.isfinite(value) else str(value)))
            finite_scalar(value)
            pending.append(value)
            check()
            return result

        def _get_train_sampler(self, *args, **kwargs):
            return torch.utils.data.SequentialSampler(self.train_dataset)

    class CheckpointGuardTrainer(WholeEpisodeTrainer):
        def _save_checkpoint(self, model, trial):
            check()
            before_checkpoint()
            return super()._save_checkpoint(model, trial)

    class Log(TrainerCallback):
        def on_step_begin(self, args, state, control, **kwargs):
            check()
            pending.clear()
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            self.started = time.monotonic()

        def on_step_end(self, args, state, control, optimizer=None, **kwargs):
            nonlocal peak_allocated, peak_reserved
            torch.cuda.synchronize()
            if optimizer is None or not hasattr(optimizer, 'step_was_skipped'):
                raise ValueError('missing AcceleratedOptimizer skip signal')
            step_loss = sum(pending)
            pending.clear()
            finite_scalar(step_loss)
            allocated = int(torch.cuda.max_memory_allocated())
            reserved = int(torch.cuda.max_memory_reserved())
            peak_allocated = max(peak_allocated, allocated)
            peak_reserved = max(peak_reserved, reserved)
            skipped = bool(optimizer.step_was_skipped)
            per_step_loss.append(step_loss)
            retain(dict(event='step_resources', step=int(state.global_step), loss=step_loss,
                        seconds=time.monotonic() - self.started,
                        peak_allocated_bytes=allocated, peak_reserved_bytes=reserved))
            monitor.end(int(state.global_step), skipped)

        def on_save(self, args, state, control, **kwargs):
            retain(dict(event='checkpoint_saved', step=int(state.global_step)))
            check()

    def collate(batch):
        return {field: torch.tensor([record[field] for record in batch]) for field in batch[0]}

    def trainer(max_steps, *, save_steps=None):
        save_kwargs = (dict(save_strategy='steps', save_steps=save_steps, save_total_limit=None)
                       if save_steps is not None else dict(save_strategy='no'))
        args = TrainingArguments(
            output_dir=str(output), max_steps=max_steps, num_train_epochs=1,
            learning_rate=settings['lr'], per_device_train_batch_size=settings['batch'],
            gradient_accumulation_steps=settings['accumulation'], fp16=True,
            optim=settings['optimizer'], weight_decay=settings['weight_decay'],
            lr_scheduler_type=settings['scheduler'], warmup_steps=settings['warmup'],
            seed=seed, data_seed=seed, logging_nan_inf_filter=False,
            gradient_checkpointing=True, remove_unused_columns=False,
            logging_steps=1, report_to=[], **save_kwargs,
        )
        trainer_class = WholeEpisodeTrainer if before_checkpoint is None else CheckpointGuardTrainer
        instance = trainer_class(model=model, args=args, train_dataset=records,
                                 data_collator=collate, callbacks=[Log()])
        if not instance.model_accepts_loss_kwargs or not instance._loss_shifts_labels:
            raise ValueError('unsupported Trainer normalization')
        if len(records) >= settings['accumulation']:
            batches = [collate([r]) for r in records[:settings['accumulation']]]
            expected = sum(sum(t != -100 for t in r['labels'][1:])
                           for r in records[:settings['accumulation']])
            actual = instance._get_num_items_in_batch(batches, torch.device('cuda:0'))
            if actual is None or int(actual) != expected or instance.loss_is_scaled_for_ga not in (None, True):
                raise ValueError('Trainer token denominator/scaling differs from FT0b')
        memory('trainer_creation', retain)
        return instance

    def train_to(stop):
        initial = trainer(stop, save_steps=stop)
        finite_scalar(initial.train().training_loss)
        checkpoint = output / f'checkpoint-{stop}'
        if initial.state.global_step != stop or not checkpoint.is_dir():
            raise ValueError('first training segment did not save its checkpoint')
        return checkpoint

    def resume_to(checkpoint, stop):
        resumed = trainer(stop, save_steps=None)
        finite_scalar(resumed.train(resume_from_checkpoint=str(checkpoint)).training_loss)
        if resumed.state.global_step != stop:
            raise ValueError('training did not reach its planned global step')
        return resumed

    begin = time.perf_counter()
    adapter = output / 'adapter'
    if split is None:
        uninterrupted = trainer(steps, save_steps=None if dry_run else CHECKPOINT_STEPS)
        try:
            finite_scalar(uninterrupted.train().training_loss)
            if uninterrupted.state.global_step != steps:
                raise ValueError('uninterrupted training ended before its planned global step')
            uninterrupted.save_model(str(adapter))
            if not dry_run:
                ft0.finite_tensors(adapter)
        except BaseException:
            if not dry_run:
                # Like FT1, keep a best-effort snapshot without masking the original stop.
                interrupted = output / 'interrupted-adapter'
                try:
                    model.save_pretrained(interrupted, safe_serialization=True)
                    (interrupted / 'INCOMPLETE.json').write_text(
                        json.dumps(dict(steps=uninterrupted.state.global_step)), encoding='utf-8')
                except BaseException as save_error:
                    try:
                        retain(dict(event='incomplete_save_failed', error=type(save_error).__name__))
                    except BaseException:
                        pass
            raise
    else:
        resumed = save_reload_continue(train_to, resume_to, steps, split)
        resumed.save_model(str(adapter))
    retain(dict(event='training_complete', steps=steps, checkpoint_step=split,
                layout=MEMORY_LAYOUT, peak_allocated_bytes=peak_allocated,
                peak_reserved_bytes=peak_reserved, skipped_steps=list(monitor.skipped)))
    return dict(
        steps=steps,
        checkpoint_step=split,
        layout=MEMORY_LAYOUT,
        seconds_per_training_step=(time.perf_counter() - begin) / steps,
        peak_allocated_bytes=peak_allocated,
        peak_reserved_bytes=peak_reserved,
        skipped_updates=len(monitor.skipped),
        skipped_steps=list(monitor.skipped),
        per_step_loss=per_step_loss,
    )
