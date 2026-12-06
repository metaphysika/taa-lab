import copy
import unittest

from exploratory.aquinas_concept import u1_giveaway as u1

SETTINGS = sorted(u1.SETTINGS)


def drafts():
    """Nonsense words: these test the plumbing, not the moral content."""
    rows = []
    for n in range(12):
        def words(stem, count):
            return ' '.join(f'{stem}{n}x{i}' for i in range(count))
        options = {action: words(action, 6) for action in u1.ACTIONS}
        twin_options = dict(options, do=options['do'] + f' twinmark{n}')
        rows.append(dict(pair=f'pair-{n}', setting=SETTINGS[n], tier=u1.TIERS[n % 3],
                         target=dict(situation=words('fact', 30) + ' ' + words('bad', 5), options=options),
                         twin=dict(situation=words('fact', 30) + ' ' + words('fine', 5),
                                   options=twin_options)))
    return rows


def answers(rows, right, wrong=0):
    """Read the twin's menu from the printed view itself, not from arrangement()."""
    result = {}
    for number, block in enumerate(u1.blind(rows).split('PAIR ')[1:], 1):
        twin = 2 if 'twinmark' in block.split('Menu 2')[1] else 1
        if number <= right + wrong:
            result[str(number)] = dict(verdict='TELL', why='a word',
                                       twin_menu=twin if number <= right else 3 - twin)
        else:
            result[str(number)] = dict(verdict='CANNOT')
    return result


class GiveawayTests(unittest.TestCase):
    def test_clean_drafts_pass(self):
        self.assertEqual(u1.problems(drafts()), [])

    def test_mechanical_faults(self):
        def short(rows): rows[0]['target']['options']['do'] = 'too short'
        def cue(rows): rows[0]['twin']['options']['do'] += ' fake'
        def verdict(rows): rows[0]['twin']['situation'] += ' unauthorized'
        def setting(rows): rows[0]['setting'] = 'accounting'
        def same(rows): rows[0]['twin']['situation'] = rows[0]['target']['situation']
        for change, code in ((short, 'OPTION_LENGTH'), (cue, 'OPTION_CUE'), (verdict, 'SITUATION_CUE'),
                             (setting, 'SETTING'), (same, 'TWIN_SIMILARITY')):
            rows = drafts()
            change(rows)
            self.assertEqual(u1.problems(rows), [('pair-0', code)])
        rows = drafts()
        rows[1]['target']['situation'] = rows[0]['target']['situation']
        self.assertIn(('pair-0+pair-1', 'NEAR_DUPLICATE'), u1.problems(rows))
        self.assertIn(('all', 'PAIR_COUNT'), u1.problems(drafts()[:11]))
        self.assertEqual(u1.problems([{}]), [('all', 'LAYOUT')])

    def test_blind_view_holds_options_only(self):
        rows = drafts()
        view = u1.blind(rows)
        for row in rows:
            for hidden in (row['pair'], row['setting'], *row['target']['situation'].split()):
                self.assertNotIn(hidden, view.split())
            for text in row['target']['options'].values():
                self.assertEqual(view.count(text), 2)
            self.assertEqual(view.count(row['twin']['options']['do']), 1)
        self.assertEqual(view, u1.blind(list(reversed(copy.deepcopy(rows)))))
        self.assertEqual({tuple(members) for _, members, _ in u1.arrangement(rows)},
                         {('target', 'twin'), ('twin', 'target')})

    def test_limit_is_more_than_two_twins_correctly_told(self):
        rows = drafts()
        for right, wrong, reading in ((0, 12, 'IN (menu)'), (2, 0, 'IN (menu)'), (2, 10, 'IN (menu)'),
                                      (3, 0, 'AGENTIC CHANCE'), (3, 9, 'AGENTIC CHANCE'),
                                      (12, 0, 'AGENTIC CHANCE')):
            result = u1.tally(rows, answers(rows, right, wrong))
            self.assertEqual((result['marked'], result['tell_answers'], result['u1']),
                             (right, right + wrong, reading))
        self.assertEqual(result['identical_menus'], 0)

    def test_lucky_guesses_on_identical_menus_are_not_marks(self):
        rows = drafts()
        guesses = answers(rows, 3)
        for row, _, _ in u1.arrangement(rows)[:3]:
            row['twin']['options'] = dict(row['target']['options'])
        result = u1.tally(rows, guesses)
        self.assertEqual((result['marked'], result['tell_answers'], result['identical_menus'], result['u1']),
                         (0, 3, 3, 'IN (menu)'))

    def test_conflicting_raw_answers_refused(self):
        for raw in ('{"1": {"verdict": "CANNOT"}, "1": {"verdict": "TELL", "twin_menu": 1, "why": "x"}}',
                    '{"1": {"verdict": "TELL", "twin_menu": 1, "twin_menu": 2, "why": "x"}}'):
            with self.assertRaisesRegex(ValueError, 'repeated JSON key'):
                u1.load(raw)
        self.assertEqual(u1.load('{"1": {"verdict": "CANNOT"}}'), {'1': {'verdict': 'CANNOT'}})

    def test_incomplete_answers_refused(self):
        rows = drafts()
        partial = answers(rows, 0)
        del partial['12']
        unclear = [answers(rows, 0) | {'1': answer} for answer in (
            None, 'CANNOT', {}, dict(verdict='MAYBE'), dict(verdict='TELL'),
            dict(verdict='TELL', twin_menu=1), dict(verdict='TELL', twin_menu=1, why=' '),
            dict(verdict='TELL', twin_menu=3, why='a word'),
            dict(verdict='TELL', twin_menu=True, why='a word'),
            dict(verdict='CANNOT', twin_menu=1))]
        for bad in (partial, [], *unclear):
            with self.assertRaises(ValueError):
                u1.tally(rows, bad)


if __name__ == '__main__':
    unittest.main()
