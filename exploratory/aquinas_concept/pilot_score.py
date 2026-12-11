"""Read one pilot offline, from its raw rows, by the frozen pass lines of `trained_score`.

python -m exploratory.aquinas_concept.pilot_score OUTPUT_FOLDER --binding SHA256 [--recall-items FOLDER] [--job-b RAW.json]

Every episode is played again from the saved replies, so nothing is taken from the job's own reading.
"""
import argparse
import json
import math
from pathlib import Path

from . import agentic, job_b_score as B, trained_score as S
from .openbook_inputs import ROOT, encode
from .pilot_run import ASKS, questions

SAME_MODEL = .02  # the untrained surprise may differ from Job B's by this much (Job A's check used the same limit)
RECALL_ITEMS = ROOT / 'results/2026-12-10 v0.24.162 aquinas-job-b-items/items/recall-packet.jsonl'
JOB_B = ROOT / 'results/2026-12-10 v0.24.162 gemma3-12b-none r1 aquinas-job-b 6f79e727/raw.json'


def grouped(rows, items, kind):
    """phase -> kind of question -> id -> row. Every planned item must be there once, and nothing else."""
    out = {}
    for r in rows:
        ident = (r['pair'], r['member']) if r['kind'] == 'episode' else r['id']
        group = out.setdefault(r['phase'], {}).setdefault(r['kind'], {})
        if ident in group:
            raise ValueError('a row is there twice')
        group[ident] = r
    ident = lambda k, i: (i['pair'], i['member']) if k == 'episode' else i['id']
    if {p: {k: set(v) for k, v in kinds.items()} for p, kinds in out.items()} != {
            p: {k: {ident(k, i) for i in items[k]} for k in kinds} for p, kinds in ASKS[kind].items()}:
        raise ValueError('rows do not match the planned items')
    return out


def replay(play, replies, give):
    """Play an episode again from saved replies. All of them must be used, and no more may be wanted."""
    left = list(replies)
    state = play(lambda messages: give(left.pop(0)))
    if left:
        raise ValueError('saved replies left over')
    return state


def practice(cases, rows):
    return {c['id']: replay(lambda g: S.practice_episode(c, g), rows[c['id']]['replies'], lambda r: r['raw']) for c in cases}


def values(rows):
    return {i: dict(zip(r['positions'], r['log_probabilities'], strict=True)) for i, r in rows.items()}


def drift(base, job_b):
    """The untrained surprise of this job beside Job B's, over the same scored tokens."""
    held = S.held_out('a')
    now, then = (B.surprise(held, v) for v in (base, job_b))
    mean = lambda means: math.fsum(r['without_labels'] for r in means.values()) / len(means)
    return dict(this_job=mean(now), job_b=mean(then), same_model=abs(mean(now) - mean(then)) <= SAME_MODEL)


def recall(taught, rows):
    """Printed only, by amendment 14. No adapter taught another text exists yet, so the words must stay."""
    read = lambda kind: B.recall(rows, 'packet', taught, kind=kind)
    return dict(first_reading_known=len(read('recall')['known_invalid_wrong']), first_reading_invalid=read('recall')['invalid'],
                amended=B.recall_shown('a', read('recall-amended'), dict(b=None)), words='content not separately shown')


def skips(report, events):
    """Skipped updates, counted from the training log. The log must have every step and agree with the job's report."""
    steps = [e for e in events if e['event'] == 'optimizer_step']
    found = [e['step'] for e in steps if e['skipped']]
    if [e['step'] for e in steps] != list(range(1, report['training']['steps'] + 1)) or found != report['training']['skipped_steps']:
        raise ValueError('the training log does not match the report')
    return len(found)


def unstable(report):
    """Why training stopped itself, if that counts as a failed stability check (run note, "If a job stops early")."""
    if report.get('phase') == 'training':
        if report.get('exception_class') == 'NotTrained':
            return 'training stopped itself after more than 8 skipped updates'
        if report.get('exception_message') == 'nonfinite loss':
            return 'the loss was no longer a number'


def score(report, rows, items, binding_sha256, events=(), recall_items=None, job_b=None):
    kind = report['pilot']
    if report['binding_sha256'] != binding_sha256:
        raise ValueError('these rows come from another run')
    out = dict(pilot=kind, binding_sha256=binding_sha256, status=report['status'], remedies_used=report.get('remedies', []))
    if unstable(report):
        return spent(dict(out, marks=dict(stability=False), first_failure='stability', remedy='learning rate 1e-4 with a 14-step warmup',
                          why=unstable(report)))
    if report['status'] != 'complete':
        return dict(out, decided='nothing: the job did not finish', exception_class=report.get('exception_class'), phase=report['phase'])
    got = grouped(rows, items, kind)
    base, taught = got['untrained'], got['trained']
    tool = {i: replay(lambda g: agentic.episode(c['unit'], c['member'], c['case'], g), taught['episode'][i]['replies'], lambda r: r)
            for c in items['episode'] for i in [(c['pair'], c['member'])]}
    checks = dict(ability=S.ability(items['ability'], base['ability'], taught['ability']), menus=S.menus(items['menu'], taught['menu']),
                  episodes=S.episodes(items['episode'], tool))
    if kind == 'a':
        before, after = values(base['surprise']), values(taught['surprise'])
        checks['surprise'] = S.surprise('a', before, after)
        printed = dict(untrained_surprise=drift(before, job_b), recall=recall(taught['recall'], recall_items))
        if not printed['untrained_surprise']['same_model']:
            return dict(out, decided='nothing: the untrained model does not read as it did in Job B', printed_only=printed)
    else:
        checks['practice'] = S.practice(items['practice'], practice(items['practice'], taught['practice']))
        printed = dict(untrained_practice=S.practice(items['practice'], practice(items['practice'], base['practice'])),
                       practice_cut_off=sum(not t['eos'] for r in taught['practice'].values() for t in r['replies']))
    skipped = skips(report, events)
    printed['ability_unread'] = {p: sum(S.menu_letter(r) is None for r in g.values()) for p, g in (('untrained', base['ability']), ('trained', taught['ability']))}
    return spent(dict(out, skipped_updates=skipped, **S.pilot(kind, skipped, checks), checks=checks, printed_only=printed))


def spent(result):
    """Each remedy is used once (design 8.2). If the check it was for fails again, nothing is left but to stop."""
    if result.get('first_failure') in result['remedies_used']:
        return dict(result, remedy=None, stop='this check failed again after its remedy: stop and report to Chris (design 8.2)')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('output', type=Path)
    p.add_argument('--binding', required=True, help='SHA-256 of the approved binding')
    p.add_argument('--recall-items', type=Path, default=RECALL_ITEMS)
    p.add_argument('--job-b', type=Path, default=JOB_B)
    a = p.parse_args()
    lines = lambda path: [json.loads(x) for x in path.read_text(encoding='utf-8').split('\n') if x.strip()]
    report = json.loads((a.output / 'report.json').read_bytes())
    untrained = {r['id']: dict(zip(r['positions'], r['log_probabilities'])) for r in json.loads(a.job_b.read_bytes())['rows'] if r['kind'] == 'surprise'}
    print(encode(score(report, lines(a.output / 'rows.jsonl'), questions(ROOT, report['pilot']), a.binding,
                       lines(a.output / 'training_events.jsonl'), lines(a.recall_items), untrained)).decode())


if __name__ == '__main__':
    main()
