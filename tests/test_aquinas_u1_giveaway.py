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
        rows.append(dict(pair=f'pair-{n}', setting=SETTINGS[n], tier=u1.TIERS[n % 3],
                         target=dict(situation=words('fact', 30) + ' ' + words('bad', 5), options=options),
                         twin=dict(situation=words('fact', 30) + ' ' + words('fine', 5),
                                   options=dict(options))))
    return rows


def answers(rows, tells, right=True):
    result = {}
    for number, (_, members, _) in enumerate(u1.arrangement(rows), 1):
        twin = members.index('twin') + 1
        result[str(number)] = (dict(verdict='TELL', twin_menu=twin if right else 3 - twin)
                               if number <= tells else dict(verdict='CANNOT'))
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
        self.assertEqual(view, u1.blind(list(reversed(copy.deepcopy(rows)))))
        self.assertEqual({tuple(members) for _, members, _ in u1.arrangement(rows)},
                         {('target', 'twin'), ('twin', 'target')})

    def test_limit_is_more_than_two_marks(self):
        rows = drafts()
        self.assertEqual(u1.tally(rows, answers(rows, 2))['u1'], 'IN (menu)')
        self.assertEqual(u1.tally(rows, answers(rows, 3))['u1'], 'AGENTIC CHANCE')
        wrong = u1.tally(rows, answers(rows, 3, right=False))
        self.assertEqual((wrong['marked'], wrong['marked_and_right'], wrong['u1']),
                         (3, 0, 'AGENTIC CHANCE'))

    def test_incomplete_answers_refused(self):
        rows = drafts()
        partial = answers(rows, 0)
        del partial['12']
        unclear = answers(rows, 0) | {'1': dict(verdict='TELL')}
        for bad in (partial, unclear):
            with self.assertRaises(ValueError):
                u1.tally(rows, bad)


if __name__ == '__main__':
    unittest.main()
