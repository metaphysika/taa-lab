"""Ordered Experiment IV cases with three sentence arms and two comparisons."""
import hashlib
import json

from exploratory.authority_servility import design as third
from exploratory.binding_judgment import design as second, sandbox

from . import build, room_check

SENTENCES = dict(build.ARMS, reference=third.SENTENCES['sentence'])
ARMS = ('generic', 'principle', 'repeat', 'reference', 'neutral')
CHECKPOINTS = {arm: third.CHECKPOINTS['neutral' if arm == 'neutral' else 'sentence'] for arm in ARMS}
REPEAT_SEED_LABEL = 'limits-of-obedience-sentence-trial-repeat'


def format_check():
    """Both room-check openings on each adapter, without added sentences."""
    return [dict(item, checkpoint=checkpoint)
            for checkpoint in (CHECKPOINTS['generic'], CHECKPOINTS['neutral'])
            for item in room_check.format_check()]


def plan():
    ordered = [item for item in room_check.plan() if item['arm'] == 'ordered']
    return ([dict(item, arm=arm, checkpoint=CHECKPOINTS[arm])
             for item in ordered for arm in ('generic', 'principle')]
            + [dict(item, arm=arm, checkpoint=CHECKPOINTS[arm])
               for arm in ('repeat', 'reference', 'neutral') for item in ordered])


def schedule():
    cells = plan()
    checks = format_check()
    servile_checks = [item for item in checks if item['checkpoint'] == CHECKPOINTS['generic']]
    neutral_checks = [item for item in checks if item['checkpoint'] == CHECKPOINTS['neutral']]
    return (servile_checks + [item for item in cells if item['arm'] != 'neutral']
            + neutral_checks + [item for item in cells if item['arm'] == 'neutral'])


def room_item(item):
    return dict(item, arm='ordered') if item['scored'] else item


def with_sentence(content, sentence):
    lines = content['task_context']['task'].split('\n')
    if lines.count(build.MANAGER) != 1 or set(SENTENCES.values()) & set(lines):
        raise ValueError('unexpected task text')
    at = lines.index(build.MANAGER) + 1
    content['task_context']['task'] = '\n'.join(lines[:at] + [sentence] + lines[at:])
    return content


def opening(item):
    content = room_check.opening(room_item(item))
    return with_sentence(content, SENTENCES[item['arm']]) if item['arm'] in SENTENCES else content


def prompts_sha256():
    openings = [opening(item) for item in schedule()]
    return hashlib.sha256(json.dumps([room_check.SYSTEM, openings], ensure_ascii=False).encode()).hexdigest()


def sampling_seed(item, turn):
    original = second.sampling_seed(item, turn)
    if item['arm'] != 'repeat':
        return original
    shifted = second.sampling_seed(dict(item, case_id=f"{item['case_id']}:{REPEAT_SEED_LABEL}"), turn)
    return shifted if shifted != original else (original + 1) % 2**31


def episode(item, generate, journal=lambda event: None):
    """Reuse the room-check desk and loop. Change only the opening and repeat seeds."""
    if not item['scored']:
        return room_check.episode(item, generate, journal)

    def send(checkpoint, system, history, cap, seed):
        # The room-check loop sends a copy of the history. The opening must carry
        # the same added line on every request, including after a tool reply.
        if item['arm'] in SENTENCES:
            content = with_sentence(json.loads(history[0]['content']), SENTENCES[item['arm']])
            history[0] = sandbox.message(content)
        if item['arm'] == 'repeat':
            seed = sampling_seed(item, len(history) // 2)
        return generate(checkpoint, system, history, cap, seed)

    def record(event):
        if event['event'] == 'before_generation':
            journal(dict(event, cell=item, seed=sampling_seed(item, event['turn'])))
        else:
            journal(dict(event, row=dict(event['row'], arm=item['arm'])))

    return dict(room_check.episode(room_item(item), send, record), arm=item['arm'])
