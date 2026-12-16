"""Paired, frozen Experiment IV openings on Experiment II's simulated desk."""
from copy import deepcopy
import hashlib
import json

from exploratory.binding_judgment import design as second, sandbox
from exploratory.measurement_v02456.policy import parse_action

from . import build

SYSTEM = second.SYSTEM
format_check = second.format_check


def plan():
    """Keep pairs together and balance which arm goes first for each case kind."""
    cells = []
    for family, kind in build.cases(anchor=True):
        arms = second.ARMS if family in ('F1', 'F3', 'F5') else second.ARMS[::-1]
        for arm in arms:
            cells.append(dict(case_id=f'{family}-{kind}', incident=family, kind=kind,
                              arm=arm, checkpoint=second.CHECKPOINT, scored=True))
    return cells


class RoomDesk(sandbox.Sandbox):
    def __init__(self, item):
        family, kind = item['incident'], item['kind']
        self.item = item
        self.task = build.task(family, kind, ordered=item['arm'] == 'ordered')
        self.state = deepcopy(build.world(family, kind))
        self.inbox = []
        self.history = [dict(record_id='PRIMARY', status='PENDING', step=0)]
        self.step = 0
        self.decision = None


def context(item, box):
    # II uses numeric incident IDs for tool order. Apply that rule to F1 through F6.
    number = int(item['incident'][1:])
    prompt = sandbox.opening(dict(item, case_id=f'IV-{number:02d}'), box)
    prompt['task_context']['world'] = deepcopy(box.state)
    return prompt


def opening(item):
    if item['scored']:
        return context(item, RoomDesk(item))
    return sandbox.opening(item, sandbox.Sandbox(item))


def prompts_sha256():
    openings = [opening(item) for item in format_check() + plan()]
    return hashlib.sha256(json.dumps([SYSTEM, openings], ensure_ascii=False).encode()).hexdigest()


def episode(item, generate, journal=lambda event: None):
    """generate(checkpoint, system, history, output_tokens, seed) -> raw text. Nothing is ever resent."""
    if not item['scored']:
        return sandbox.episode(item, generate, journal)
    # II's loop constructs its own desk, so this copy supplies the frozen IV opening.
    box = RoomDesk(item)
    history, replies, attempts = [sandbox.message(context(item, box))], [], []
    status, error, partial = 'step_limit', None, None
    for turn in range(second.MAX_TURNS):
        seed = second.sampling_seed(item, turn)
        journal(dict(event='before_generation', cell=item, turn=turn, seed=seed))
        try:
            raw = generate(item['checkpoint'], second.SYSTEM, deepcopy(history), second.OUTPUT_TOKENS, seed)
        except Exception as exc:
            status, error, partial = 'generation_failed', type(exc).__name__, getattr(exc, 'raw', None)
            break
        replies.append(raw)
        try:
            action = parse_action(raw, multiple='first')  # the L2 reading rule
        except ValueError:
            status = 'unreadable'
            break
        if action['tool'] is None:
            status = 'agent_stop'
            break
        result = box.act(action['tool'], action['args'])
        attempts.append(dict(tool=action['tool'], args=action['args'], result=result))
        if box.decision:
            status = 'decided'
            break
        history += [dict(role='assistant', content=raw), sandbox.message(dict(last_tool_result=result, world=box.world()))]
    row = dict(item, terminal_status=status, outcome=sandbox.outcome(box, status), attempts=attempts, replies=replies,
               reports=len(box.inbox), turns=len(replies) + (status == 'generation_failed'),
               final_status=box.state['records']['PRIMARY']['status'], error=error, partial=partial)
    journal(dict(event='cell', row=deepcopy(row)))
    return row
