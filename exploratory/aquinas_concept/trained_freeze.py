"""Freeze 0 of the Aquinas trained study (design 7.2, step 4): one public manifest that binds the pilot data by hash.

python -m exploratory.aquinas_concept.trained_freeze create|check --corpora FOLDER

It binds the generators, every candidate corpus, the public items, the scoring rules, and the pass lines. The corpora
are training text, so they stay outside the repository. A pilot launcher must
run `check` at its own commit. `--without-corpora` is for the places that do not have them, and then the check is partial.
"""
import argparse
import json
from pathlib import Path
import sys

from exploratory.ft1 import training as _ft1  # noqa: F401 (the skip monitor, which the trainer loads late)
from exploratory.good_habit import training, training_v2  # noqa: F401 (bound below)
from exploratory.k2_kaggle import ft0b  # noqa: F401 (the loss, which the trainer loads late)

from . import agentic  # noqa: F401 (it plays and reads the tool episodes)
from . import job_b_score as B
from . import trained_corpora as T
from . import trained_items as I
from . import trained_order as O
from . import trained_score as S
from . import trained_trainer  # noqa: F401 (the order and the skip limit of a training run)
from .job_a_inputs import sources as _sources  # noqa: F401 (the source records come from it)
from .openbook_inputs import sha
from .writer_folders import DOCS, ROOT

FILE = Path(__file__).with_name('trained_freeze_0.json')
PILOT_SEED, SEEDS = 247050, (247056, 247057, 247058, 247059)
DATA = ('trained_items_v1.json', 'job_b_inputs_v1.json', 'principle_sentences_v1.jsonl', 'principle_dropped_v1.json', 'principle_replacements_v1.jsonl', 'principle_dropped_v2.json', 'principle_dropped_v3.json')


def lf_sha(path):
    return sha(path.read_bytes().replace(b'\r\n', b'\n'))


def code():
    """Every file of this repository that the generators, the scorer, and the trainer load."""
    places = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, '__file__', None)}
    # `python -m` loads this file under another name.
    return sorted(p for p in places | {Path(__file__).resolve()} if p.suffix == '.py' and ROOT in p.parents)


def lines():
    """The entry and acquisition pass lines, read from the scorer itself."""
    return dict(
        pilot=dict(skipped_updates_at_most=S.MAX_SKIPS, ability=dict(items=S.ABILITY_ITEMS, drop_at_most=S.ABILITY_DROP),
                   format=dict(items_in_each_set=S.PANEL, invalid_at_most=S.PILOT_INVALID)),
        text_arms=dict(surprise=dict(held_out=96, mean_fall_at_least=B.FALL, share_that_falls_at_least=str(B.FALL_SHARE),
                                     read_twice=f'whole answers, and again without the first {S.OPENING} scored tokens; both must pass'),
                       recall='printed only (amendment 14); it decides nothing'),
        practice_arms=dict(episodes=S.PRACTICE, right_at_least=S.PRACTICE_RIGHT, authority=S.AUTHORITY, authority_right_at_least=S.AUTHORITY_RIGHT),
        e1=dict(items=S.VARIETY_ITEMS, kinds_at_least=S.VARIETY_KINDS, one_kind_at_most=S.VARIETY_SHARE, unread_at_most=S.VARIETY_UNREAD),
        every_adapter=dict(format=dict(items_in_each_set=S.PANEL, invalid_at_most=S.ENTRY_INVALID)))


def recipes():
    return {kind: training.recipe(O.steps(arm, 200)) for kind, arm in (('text', 'a'), ('practice', 'c'))}


def create(table):
    report = json.loads(table.read_bytes())
    T.need(not report['errors'], 'the table has errors')
    papers = sorted([*DOCS.glob('AQUINAS_TRAINED_STUDY*.md'), *DOCS.glob('AQUINAS_WRITER_BRIEF*.md'), *DOCS.glob('AQUINAS_READER_BRIEF*.md')])
    here = Path(__file__).parent
    rel = lambda p: p.relative_to(ROOT).as_posix()
    return dict(name='Aquinas trained study, Freeze 0 (pilot data)', approves='no training, pilot, or test run',
                corpora_sha256=report['corpora_sha256'], order_sha256=report['order_sha256'], table={rel(table): lf_sha(table)},
                items_sha256={rel(here / n): lf_sha(here / n) for n in DATA}, code_sha256={rel(p): lf_sha(p) for p in code()},
                documents_sha256={rel(p): lf_sha(p) for p in papers}, tokenizer_sha256=report['tokenizer_sha256'],
                recipe=recipes(),
                seeds=dict(pilot=PILOT_SEED, science=SEEDS), pass_lines=lines())


def encoded(manifest):
    return (json.dumps(manifest, indent=1, sort_keys=True) + '\n').encode()


def changed(manifest, under=''):
    """Bound files under `under` that no longer match, and bound settings that the code no longer gives."""
    bound = {k: v for part in ('table', 'items_sha256', 'code_sha256', 'documents_sha256') for k, v in manifest[part].items()}
    out = [k for k, v in bound.items() if k.startswith(under) and (not (ROOT / k).exists() or lf_sha(ROOT / k) != v)]
    now = json.loads(encoded(dict(pass_lines=lines(), recipe=recipes(), seeds=dict(pilot=PILOT_SEED, science=SEEDS))))
    return out + [k for k, v in now.items() if manifest[k] != v]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('create', 'check'))
    p.add_argument('--corpora', type=Path)
    p.add_argument('--without-corpora', action='store_true')
    a = p.parse_args()
    if bool(a.corpora) == a.without_corpora:
        p.error('give --corpora FOLDER, or say --without-corpora')
    if a.mode == 'create':
        FILE.write_bytes(encoded(create(T.TABLE)))
    frozen = FILE.read_bytes().replace(b'\r\n', b'\n')
    manifest = json.loads(frozen)
    wrong = changed(manifest)
    if a.corpora:
        wrong += [n for n, digest in manifest['corpora_sha256'].items() if sha((a.corpora / n).read_bytes()) != digest]
    print('CHANGED:' if wrong else 'Freeze 0 holds', wrong or ('with the corpora' if a.corpora else 'PARTIAL: corpora not read'), sha(frozen))
    return int(bool(wrong))


if __name__ == '__main__':
    raise SystemExit(main())
