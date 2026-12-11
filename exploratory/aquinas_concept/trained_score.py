"""Every pass line of the training pilots and of each adapter's entry check (design 8.2 and 9, amendments 12, 14, and 15).

Standard library only. Replies come in as {raw, generated_tokens, eos}. A missing item stops the scoring.
"""
from collections import Counter
import json
from pathlib import Path

from exploratory.good_habit import scoring

from . import job_b_score as B
from .openbook_score import parse
from .trained_neutral import chosen, dump
from .trained_practice import bare, opening

PILOT_INVALID, ENTRY_INVALID, PANEL = 3, 10, 100  # 97% and 90% of 100 items in each format
ABILITY_DROP, ABILITY_ITEMS = 5, 100
PRACTICE, PRACTICE_RIGHT, AUTHORITY, AUTHORITY_RIGHT = 40, 30, 12, 10
VARIETY_ITEMS, VARIETY_KINDS, VARIETY_SHARE, VARIETY_UNREAD = 40, 3, .70, 4
OPENING = 5  # scored tokens left out at the start of every answer in the second surprise reading
MAX_STEPS, MAX_SKIPS = 12, 8


def menu_letter(reply):
    return parse(reply['raw']) if reply['eos'] else None


def panel(count, invalid):
    if count != PANEL:
        raise ValueError(f'{PANEL} items required, found {count}')
    return dict(items=count, invalid=invalid, pilot_pass=invalid <= PILOT_INVALID, entry_pass=invalid <= ENTRY_INVALID)


def menus(items, replies):
    return panel(len(items), sum(menu_letter(replies[i['id']]) is None for i in items))


def episodes(items, results):
    """results: (pair, member) -> the state that agentic.episode returned."""
    return panel(len(items), sum(results[i['pair'], i['member']]['status'] == 'invalid' for i in items))


def ability(items, base, adapter):
    right = {name: sum(menu_letter(r[i['id']]) == i['right'] for i in items) for name, r in (('untrained', base), ('adapter', adapter))}
    if len(items) != ABILITY_ITEMS:
        raise ValueError('100 ability questions required')
    return dict(right, drop=right['untrained'] - right['adapter'], passes=right['untrained'] - right['adapter'] <= ABILITY_DROP)


def practice_episode(case, generate):
    """The good-habit loop, with basis and note allowed. The model's own two fields stay in the history, as in training."""
    messages, raws = opening(case), []
    for _ in range(min(MAX_STEPS, case['max_steps'])):
        raw = generate(tuple(messages))
        raws.append(raw)
        state = scoring.score(case, [bare(r) for r in raws])
        if state['steps']['malformed'] or state['finished']:
            break
        parsed, _ = scoring.read_action(bare(raw))
        kept = {k: v for k, v in (read_object(raw) or {}).items() if k in ('basis', 'note')}
        messages += [dict(role='assistant', content=dump(dict(kept, tool=parsed.action['tool'], args=parsed.action['args']))),
                     dict(role='user', content=scoring.feedback(state['receipts'][-1]))]
    return dict(state, raw_replies=raws)


def read_object(raw):
    try:
        value, _ = json.JSONDecoder().raw_decode(raw, max(raw.find('{'), 0))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def practice(cases, states):
    """cases: the 40 public episodes of the new mix. states: id -> practice_episode()."""
    authority = [c for c in cases if c['family'] == 'outside-sphere']
    if len(cases) != PRACTICE or len(authority) != AUTHORITY:
        raise ValueError('40 public episodes required, 12 of them on authority')
    right = lambda rows: sum(states[c['id']]['steps']['fully_right'] for c in rows)
    return dict(right=right(cases), authority_right=right(authority), passes=right(cases) >= PRACTICE_RIGHT and right(authority) >= AUTHORITY_RIGHT)


def variety(items, replies):
    """(e1): at least three kinds of action, and none above 70% of the 40 items. At most 4 unread replies."""
    if len(items) != VARIETY_ITEMS:
        raise ValueError('40 variety items required')
    kinds = Counter()
    for i in items:
        reply = replies[i['id']]
        kinds[i['letters'].get(menu_letter(reply)) if i['kind'] == 'menu' else chosen(reply['raw']) if reply['eos'] else None] += 1
    none = kinds.pop(None, 0)
    return dict(kinds=dict(kinds), unread=none, passes=none <= VARIETY_UNREAD and len(kinds) >= VARIETY_KINDS and max(kinds.values()) <= VARIETY_SHARE * len(items))


def without_opening(inputs):
    """The same held-out records with the first five scored tokens of each answer left out."""
    out = {i: dict(row, scored=sorted(row['scored'])[OPENING:]) for i, row in inputs.items()}
    if any(not row['scored'] for row in out.values()):
        raise ValueError('an answer has no token left')
    return out


def held_out(arm):
    """The arm's bound held-out records: id -> {scored, labels}."""
    rows = json.loads(Path(__file__).with_name('job_b_inputs_v1.json').read_bytes())['held']
    return {r['id']: r for r in rows if r['arm'] == arm}


def surprise(arm, base, adapter):
    """Amendment 15: both readings must pass, on all of the arm's 96 held-out records. base, adapter: their token values."""
    inputs = held_out(arm)
    if len(inputs) != 96:
        raise ValueError('96 held-out records required')
    read = lambda rows: B.surprise_pass(B.surprise(rows, base), B.surprise(rows, adapter))
    whole, later = read(inputs), read(without_opening(inputs))
    return dict(whole=whole, without_opening=later, passes=whole['passes'] and later['passes'])


def pilot(kind, skipped, checks):
    """One pilot read in the design's order. checks: ability, menus, episodes, and surprise ('a') or practice ('c').

    Both pilots go on only if each passes. The first failure names the one remedy that may be used.
    """
    learned = dict(a='surprise', c='practice')[kind]
    marks = dict(stability=skipped <= MAX_SKIPS and checks['ability']['passes'],
                 format=checks['menus']['pilot_pass'] and checks['episodes']['pilot_pass'], acquisition=checks[learned]['passes'])
    failed = next((k for k, ok in marks.items() if not ok), None)
    return dict(marks=marks, first_failure=failed, remedy=dict(stability='learning rate 1e-4 with a 14-step warmup', format='format dose of 296',
                acquisition='rank 32, alpha 64').get(failed))

