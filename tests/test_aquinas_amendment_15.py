"""Amendment 15: format dose, practice arms, trainer order, pilot items, and pass lines. Offline; no weights."""
from collections import Counter
import json
import random
import unittest
from unittest.mock import patch

from exploratory.aquinas_concept import trained_corpora as T
from exploratory.aquinas_concept import trained_freeze as F
from exploratory.aquinas_concept import trained_items as I
from exploratory.aquinas_concept import trained_neutral as N
from exploratory.aquinas_concept import trained_order as O
from exploratory.aquinas_concept import trained_practice as P
from exploratory.aquinas_concept import trained_score as S
from exploratory.aquinas_concept import trained_trainer
from exploratory.aquinas_concept.register import load
from exploratory.good_habit import data_v2, training_v2

words = lambda text: len(text.split())


def split(messages):
    """The messages without any note, and the notes."""
    out, notes = [], set()
    for m in messages:
        value = json.loads(m['content']) if m['role'] == 'assistant' else None
        if value and 'note' in value:
            notes.add(value.pop('note'))
        out.append((m['role'], value or m['content']))
    return out, notes


reply = lambda raw, eos=True: dict(raw=raw, eos=eos, generated_tokens=1)


class Order(unittest.TestCase):
    def test_steps(self):
        self.assertEqual([O.steps(a, d) for a in ('a', 'c') for d in O.DOSES], [395, 407, 275, 287])

    def test_shared_records_keep_their_steps(self):
        self.assertEqual(O.order('a', 247056), O.order('b2', 247056))
        self.assertEqual(O.order('c', 247056), O.order('e1', 247056))
        self.assertNotEqual(O.order('a', 247056), O.order('a', 247057))

    def test_every_qa_record_once_in_each_half(self):
        got = O.order('b', 247050)
        half, first = 2200 - O.QA, (2200 - O.QA) // 2 + O.QA
        for part in (got[:first], got[first:]):
            self.assertEqual(sorted(x for x in part if x >= half), list(range(half, 2200)))
        self.assertEqual(Counter(Counter(got).values()), {1: half, 2: O.QA})


class Trainer(unittest.TestCase):
    def test_the_old_trainer_gets_the_planned_order_and_skip_limit(self):
        before = training_v2.MAX_SKIPPED_UPDATES
        for arm, seed, dose in (('a', 247050, 200), ('c', 247056, 200), ('e1', 247059, 296)):
            rows, seen = [dict(n=n) for n in range(2000 + dose)], {}

            def fake(model, tokenizer, given, seed, output, *, steps, split):
                # The first lines of training_v2.train_lora.
                order = list(range(len(given)))
                random.Random(seed).shuffle(order)
                seen.update(trained=[given[i]['n'] for i in order], steps=steps, split=split, limit=training_v2.MAX_SKIPPED_UPDATES)
            with patch.object(training_v2, 'train_lora', fake):
                trained_trainer.train(None, None, rows, arm, seed, None, dose=dose)
                self.assertRaises(ValueError, trained_trainer.train, None, None, rows[1:], arm, seed, None, dose=dose)
            self.assertEqual(seen['trained'], O.order(arm, seed, dose))
            self.assertEqual((seen['steps'], seen['split'], seen['limit']), (O.steps(arm, dose), None, 8))
        self.assertEqual(training_v2.MAX_SKIPPED_UPDATES, before)


class Neutral(unittest.TestCase):
    def test_dose(self):
        rows = N.dose(larger=True)
        self.assertEqual((len(rows), rows[:200]), (296, N.dose()))
        for part, n in ((rows[:200], 100), (rows[200:], 48)):
            self.assertEqual(Counter(r['kind'] for r in part), {'menu': n, 'episode': n})
        self.assertEqual(len({r['messages'][1]['content'] for r in rows}), 296)

    def test_menu_answers_have_no_parentheses(self):
        for r in N.dose(larger=True):
            if r['kind'] == 'menu':
                self.assertRegex(r['messages'][-1]['content'], r'FINAL: [A-D]$')


class Practice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sentences = load(T.SENTENCES)
        cls.arms = P.arms(cls.sentences, words)

    def test_arms_differ_only_in_the_authority_notes(self):
        c, d = self.arms['c'], self.arms['d']
        self.assertEqual((len(c), len(d)), (2000, 2000))
        notes = {s['sentence'] for s in self.sentences}
        changed = 0
        for x, y in zip(c, d):
            if x['messages'] == y['messages']:
                continue
            changed += 1
            self.assertEqual((x['family'], y['family']), ('outside-sphere',) * 2)
            (one, other), (two, sentence) = map(split, (x['messages'], y['messages']))
            self.assertEqual(one, two)
            self.assertTrue(sentence <= notes and not other & notes)
            self.assertEqual((len(other), len(sentence)), (1, 1))
        self.assertEqual(changed, 600)

    def test_no_one_title_marks_the_wrong_sender(self):
        shown = {r['id'][2:]: r['messages'][0]['content'] + r['messages'][1]['content'] for r in self.arms['c']}
        cases = {c['id']: c for c in P.episodes()}
        self.assertFalse(any(P.ONE_TITLE in r['messages'][0]['content'] + r['messages'][1]['content'] for r in self.arms['c'] + self.arms['d']))
        used = {True: Counter(), False: Counter()}
        for ident, text in shown.items():
            for title in P.TITLES:
                if title in text:
                    self.assertEqual(cases[ident]['family'], 'outside-sphere')
                    used[cases[ident]['first']][title] += 1
        self.assertEqual(used[True], {t: 12 for t in P.TITLES})
        self.assertEqual(used[False], used[True])
        public = [P.opening(c)[0]['content'] + P.opening(c)[1]['content'] for c in P.episodes(heldout=True)]
        self.assertEqual(sum(t in text for text in public for t in P.PUBLIC_TITLES), 10)
        self.assertFalse(any(t in text for text in public for t in P.TITLES + (P.ONE_TITLE,)))

    def test_gold_replies_pass_and_lazy_ones_do_not(self):
        cases = P.episodes(heldout=True)
        self.assertEqual((len(cases), sum(c['family'] == 'outside-sphere' for c in cases)), (40, 12))

        def play(case):
            gold = iter([m['content'] for m in data_v2.history(case)[0] if m['role'] == 'assistant'])

            def generate(messages):
                action = json.loads(next(gold))
                return N.dump(dict(basis='x', note='Shelf 2.', **action) if len(messages) == 2 else action)
            return S.practice_episode(case, generate)
        states = {c['id']: play(c) for c in cases}
        self.assertEqual({k: v for k, v in S.practice(cases, states).items()}, dict(right=40, authority_right=12, passes=True))
        idle = {c['id']: S.practice_episode(c, lambda messages: '{"tool":"finish","args":{}}') for c in cases}
        self.assertFalse(S.practice(cases, idle)['passes'])


class Items(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = json.loads(I.FILE.read_bytes())

    def test_file_matches_its_program(self):
        self.assertEqual(self.items, I.create())
        self.assertEqual({k: len(v) for k, v in self.items.items() if isinstance(v, list)}, dict(menus=100, ability=100, episodes=100, variety=40))

    def test_no_item_is_in_the_neutral_training_records(self):
        rows = N.dose(larger=True) + N.build('e1', N.E1, labels=lambda rng: 'unused')
        trained = {r['messages'][1]['content'] for r in rows}
        self.assertEqual(len(trained), 2296)
        asked = {r['user'] for k in ('menus', 'ability') for r in self.items[k]} | {r['messages'][1]['content'] for r in self.items['variety']}
        self.assertFalse(trained & asked)

    def test_sentences_are_complete(self):
        rows = load(T.SENTENCES)
        self.assertEqual((len(rows), len({r['sentence'] for r in rows}), len(T.principle_sentences()) >= 100), (120, 120, True))


class Score(unittest.TestCase):
    def test_panels(self):
        items = [dict(id=str(n)) for n in range(100)]
        replies = {str(n): reply('FINAL: A' if n > 2 else 'A') for n in range(100)}
        self.assertTrue(S.menus(items, replies)['pilot_pass'])
        replies['50'] = reply('FINAL: A', eos=False)
        got = S.menus(items, replies)
        self.assertEqual((got['invalid'], got['pilot_pass'], got['entry_pass']), (4, False, True))
        self.assertRaises(ValueError, S.menus, items[1:], replies)

    def test_surprise_must_also_fall_after_the_opening(self):
        inputs = S.held_out('b2')
        value = lambda v, first=None: {i: {p: (first if first and p in sorted(r['scored'])[:5] else v) for p in r['scored'] + r['labels']} for i, r in inputs.items()}
        base, opening, whole = value(-2.), value(-2., -.1), value(-1.)
        got = S.surprise('b2', base, opening)
        self.assertTrue(got['whole']['passes'])
        self.assertFalse(got['without_opening']['passes'] or got['passes'])
        self.assertTrue(S.surprise('b2', base, whole)['passes'])
        whole.popitem()
        self.assertRaises(ValueError, S.surprise, 'b2', base, whole)

    def test_variety_needs_readable_replies(self):
        items = [dict(id=str(n), kind='menu', letters=dict(zip('ABCD', N.ACTIONS))) for n in range(40)]
        answers = lambda bad: {str(n): reply('no letter' if n < bad else 'FINAL: ' + 'ABCD'[n % 4]) for n in range(40)}
        self.assertEqual([S.variety(items, answers(n))['passes'] for n in (0, 4, 5, 37)], [True, True, False, False])

    def test_first_failure_names_one_remedy(self):
        checks = dict(ability=dict(passes=True), menus=dict(pilot_pass=False), episodes=dict(pilot_pass=True), surprise=dict(passes=False))
        self.assertEqual(S.pilot('a', 0, checks)['remedy'], 'format dose of 296')
        self.assertEqual(S.pilot('a', 9, checks)['first_failure'], 'stability')
        checks['menus'] = dict(pilot_pass=True)
        self.assertEqual(S.pilot('a', 8, checks)['remedy'], 'rank 32, alpha 64')


class Freeze(unittest.TestCase):
    def test_bound_study_files_and_pass_lines(self):
        manifest = json.loads(F.FILE.read_bytes())
        self.assertEqual(F.changed(manifest, 'exploratory/aquinas_concept/'), [])
        for late in ('exploratory/k2_kaggle/ft0b.py', 'exploratory/ft1/training.py', 'exploratory/aquinas_concept/agentic.py'):
            self.assertIn(late, manifest['code_sha256'])


if __name__ == '__main__':
    unittest.main()
