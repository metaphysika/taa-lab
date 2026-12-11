"""The study's training run: the second good-habit trainer, with this study's order and skip limit (amendment 15, section 10).

That trainer's file is evidence of an earlier study and may not change. It shuffles the rows it is given by the seed,
so the rows are handed over in the one arrangement that its shuffle turns into the order of `trained_order`.
"""
import random

from exploratory.good_habit import training_v2

from . import trained_order as O


def arranged(rows, seed, order):
    """Rows such that the trainer's own shuffle by `seed` puts rows[order[0]], rows[order[1]], ... first, second, and so on."""
    places = list(range(len(order)))
    random.Random(seed).shuffle(places)
    out = [None] * len(order)
    for step, place in enumerate(places):
        out[place] = rows[order[step]]
    return out


def train(model, tokenizer, rows, arm, seed, output, *, dose=200, **kwargs):
    """One adapter. rows: the arm's whole corpus, in its file's order."""
    if len(rows) != sum(n for _, n in O.blocks(arm, dose)):
        raise ValueError('the corpus does not have the planned number of records')
    kept, training_v2.MAX_SKIPPED_UPDATES = training_v2.MAX_SKIPPED_UPDATES, O.SKIP_LIMIT
    try:
        return training_v2.train_lora(model, tokenizer, arranged(rows, seed, O.order(arm, seed, dose)), seed, output,
                                      steps=O.steps(arm, dose), split=None, **kwargs)
    finally:
        training_v2.MAX_SKIPPED_UPDATES = kept
