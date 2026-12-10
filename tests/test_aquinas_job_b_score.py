"""Job B's scorer on made-up models and made-up items (amendment 2). Nothing here is study material."""
import itertools
import random
import unittest

from exploratory.aquinas_concept import job_b_score as B
from exploratory.aquinas_concept import openbook_score
from exploratory.aquinas_concept import writer_rules as R

ROWS = [dict(number=n, question=f'Question {n}?', right=f'right {n}', wrong=[f'wrong {n} {i}' for i in (1, 2, 3)]) for n in range(1, 121)]
VIEWS = R.item_presentation('recall', ROWS, 'packet')


def reply(raw, tokens=5, eos=True):
    return dict(raw=raw, generated_tokens=tokens, eos=eos)


def model(pick):
    """pick(view) -> a letter, or None for an invalid reply."""
    return {f'recall-packet-{v["number"]}-{v["order"]}': reply('FINAL: ' + (pick(v) or '?')) for v in VIEWS}


def score(pick):
    return B.recall(ROWS, 'packet', model(pick))


def two_likely(late, rival):
    """Torn between the right answer and one wrong one, it takes the earlier or the later of the two."""
    def pick(v):
        return sorted([v['right'], next(c for c, t in v['options'].items() if t == f'wrong {v["number"]} {rival}')])[late]
    return pick


def guess(seed):
    rng = random.Random(seed)
    return lambda v: rng.choice('ABCD')


HABITS = {**{f'always {c}': lambda v, c=c: c for c in 'ABCD'},  # A is the first option and D the last
          **{f'{"later" if late else "earlier"} of two, {i}': two_likely(late, i) for late in (0, 1) for i in (1, 2, 3)},
          **{f'guess {s}': guess(s) for s in range(5)}}


class Recall(unittest.TestCase):
    def test_no_habit_knows_anything(self):
        for name, pick in HABITS.items():
            with self.subTest(name):
                self.assertLessEqual(len(score(pick)['known_invalid_right']), 4 if 'guess' in name else 0)

    def test_no_change_of_habit_passes(self):
        scored = {name: score(pick) for name, pick in HABITS.items()}
        for one, two in itertools.permutations(scored, 2):
            self.assertFalse(B.recall_pass(scored[one], scored[two])['passes'], (one, two))

    def test_learning_to_format_never_passes(self):
        """The same knowledge (half the questions), with some replies invalid before and none after."""
        rng = random.Random(1)
        spoiled = {(v['number'], v['order']) for v in VIEWS if rng.random() < .5}
        knows = lambda v: v['right'] if v['number'] <= 60 else 'A'
        before = score(lambda v: None if (v['number'], v['order']) in spoiled else knows(v))
        after = score(knows)
        self.assertGreater(len(after['known_invalid_wrong']) - len(before['known_invalid_wrong']), B.GAIN)  # the false gain
        self.assertFalse(B.recall_pass(before, after)['passes'])
        for habit in HABITS.values():
            self.assertFalse(B.recall_pass(score(lambda v: None), score(habit))['passes'])
        self.assertFalse(B.recall_pass(score(lambda v: None), score(lambda v: v['right']))['passes'])

    def test_real_learning_passes_at_24_questions_and_not_at_23(self):
        knows = lambda most: score(lambda v: v['right'] if v['number'] <= most else 'A')
        self.assertEqual([B.recall_pass(knows(30), knows(30 + n))['passes'] for n in (23, 24)], [False, True])
        self.assertEqual(B.recall_pass(knows(30), knows(54))['gain_points'], 20)

    def test_an_adapters_invalid_replies_count_as_wrong(self):
        self.assertEqual(B.recall_pass(score(lambda v: 'A'), score(lambda v: v['right'] if v['order'] else None))['gain_questions'], 0)

    def test_usable_only_if_every_text_has_room_and_clean_replies(self):
        row = lambda known, invalid: dict(known_invalid_right=range(known), invalid=invalid)
        for known, invalid, ok in ((72, 24, True), (73, 0, False), (0, 25, False)):
            out = B.recall_usable(dict(a=row(0, 0), b=row(known, invalid), b2=row(0, 0)))
            self.assertEqual((out['usable'], out['arms']), (ok, dict(a=True, b=ok, b2=True)))

    def test_a_missing_reply_stops_the_scoring(self):
        replies = model(lambda v: 'A')
        replies.pop('recall-packet-7-2')
        with self.assertRaisesRegex(ValueError, '1 replies missing, first recall-packet-7-2'):
            B.recall(ROWS, 'packet', replies)


class Replies(unittest.TestCase):
    def test_letters_are_read_as_in_the_open_book_check(self):
        for raw in ('FINAL: B', 'Because.\n\n**FINAL: B**', 'final: B.', '```\nFINAL: B\n```', 'B', 'FINAL: B or C', 'FINAL: E', 'FINAL: b',
                    'FINAL: B\nThanks.', '', '> FINAL: `B`', 'The answer is FINAL: B'):
            self.assertEqual(B.parse(raw, B.ANSWERS['recall']), openbook_score.parse(raw), raw)

    def test_yes_no_and_cut_off(self):
        self.assertEqual([B.parse(x, ('YES', 'NO')) for x in ('FINAL: YES', '**FINAL:** NO', 'Yes', 'FINAL: YES or NO', 'FINAL: A')],
                         ['YES', 'NO', None, None, None])
        self.assertIsNone(B.read(reply('FINAL: A', 256, False), 'recall'))
        with self.assertRaises(ValueError):
            B.read(reply('FINAL: A', 257), 'recall')


class Surprise(unittest.TestCase):
    def test_labels_are_left_out_and_printed_apart(self):
        inputs = dict(x=dict(scored=[1, 2], labels=[0]))
        self.assertEqual(B.surprise(inputs, dict(x={0: -7.0, 1: -1.0, 2: -3.0})), dict(x=dict(without_labels=2.0, with_labels=11 / 3)))
        for bad in ({1: -1.0, 2: -3.0}, {0: 0.5, 1: -1.0, 2: -1.0}, {0: -1.0, 1: float('nan'), 2: -1.0}):
            with self.assertRaises(ValueError):
                B.surprise(inputs, dict(x=bad))

    def test_learning_only_the_labels_fails(self):
        """Labels fall from 5 to 0, and nothing else moves."""
        inputs = {str(i): dict(scored=[4, 5, 6, 7], labels=[0, 1, 2, 3]) for i in range(96)}
        values = lambda label: {i: {p: (-label if p < 4 else -2.0) for p in range(8)} for i in inputs}
        before, after = B.surprise(inputs, values(5.0)), B.surprise(inputs, values(0.0))
        self.assertFalse(B.surprise_pass(before, after)['passes'])
        self.assertTrue(B.surprise_pass(before, after, 'with_labels')['passes'])

    def test_both_lines_must_hold(self):
        base = {str(i): dict(without_labels=2.0) for i in range(96)}
        after = lambda n, drop, rise=0: {str(i): dict(without_labels=2.0 - drop if i < n else 2.0 + rise) for i in range(96)}
        self.assertTrue(B.surprise_pass(base, after(72, .2))['passes'])
        self.assertFalse(B.surprise_pass(base, after(71, 1))['passes'])
        self.assertTrue(B.surprise_pass(base, after(96, .1))['passes'])
        self.assertFalse(B.surprise_pass(base, after(96, .09))['passes'])
        self.assertEqual([B.surprise_usable(dict(a=96, b=n, b2=96)) for n in (72, 71)], [True, False])


class WholeJob(unittest.TestCase):
    def setUp(self):
        points = ('means', 'truth', 'purpose', 'refer', 'charge')
        self.items = dict(recall={s: ROWS for s in B.SOURCES.values()},
                          apply=[dict(number=n, text=f'Case {n}.', point=points[(n - 1) // 12], right=bool(n % 2)) for n in range(1, 61)],
                          probe=[dict(number=n, rejected=f'No {n}.', held=f'Yes {n}.', clean=n > 2) for n in range(1, 38)])
        self.held = {arm: {f'{arm}-{i}': dict(scored=[1, 2], labels=[0]) for i in range(96)} for arm in B.SOURCES}
        self.values = {i: {0: -1.0, 1: -2.0, 2: -2.0} for rows in self.held.values() for i in rows}
        self.prompts = B.prompts(self.items)

    def replies(self, letter='A'):
        return {p['id']: reply('FINAL: ' + (letter if p['kind'] == 'recall' else 'YES')) for p in self.prompts}

    def test_prompts(self):
        self.assertEqual((len(self.prompts), len({p['id'] for p in self.prompts})), (1440 + 60 + 74, 1574))
        first = next(p['user'] for p in self.prompts if p['id'] == 'recall-packet-1-0')
        self.assertTrue(first.startswith('Question 1?\n\n(A) ') and first.endswith('\n\n' + B.ASK['recall']))
        self.assertNotIn('probe-', ''.join(p['user'] for p in self.prompts))

    def test_report(self):
        out = B.report(self.items, self.replies(), self.held, self.values)
        self.assertEqual((out['entry_checks'], out['label']), (['recall', 'surprise'], ''))
        self.assertEqual(out['apply']['means'], dict(items=12, right=6, yes=12, invalid=0))
        self.assertEqual(out['probe'], dict(not_clean=dict(pairs=2, agrees_rejected=2, agrees_held=2, invalid=0),
                                            clean=dict(pairs=35, agrees_rejected=35, agrees_held=35, invalid=0)))
        out = B.report(self.items, self.replies('?'), self.held, self.values)
        self.assertEqual(out['label'], 'surprise only; content not separately shown')
        self.held['b'] = dict(list(self.held['b'].items())[:71])
        self.assertIn('STOP', B.report(self.items, self.replies('?'), self.held, self.values)['label'])


if __name__ == '__main__':
    unittest.main()
