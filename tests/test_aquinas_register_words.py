import unittest

from exploratory.aquinas_concept import register_words as w


class RegisterWords(unittest.TestCase):
    def test_two_words_must_belong_to_one_case(self):
        groups = [dict(id='a', setting_words=['gates', 'besieged']), dict(id='b', setting_words=['order', 'sword'])]
        self.assertEqual(w.scene_hits('The gates stayed shut. The gates held.', groups), {})
        self.assertEqual(w.scene_hits('An order to shut the gates.', groups), {})
        self.assertEqual(w.scene_hits('Besieged, they shut the GATES.', groups), {'a': ['besieged', 'gates']})

    def test_twins_are_searched_apart(self):
        groups = [dict(id='a', setting_words=['gates', 'besieged'])]
        self.assertEqual(w.pair_hits(dict(target='The gates.', twin='Besieged.'), groups), {})
        self.assertEqual(w.pair_hits(dict(target='Besieged gates.', twin='Besieged.'), groups),
                         dict(target={'a': ['besieged', 'gates']}))

    def test_cap_rises_only_above_half(self):
        self.assertEqual(w.caps(dict(case_words=50, words=100)), dict(qa=6, connecting=0))
        self.assertEqual(w.caps(dict(case_words=51, words=100)), dict(qa=33, connecting=11))
        self.assertEqual(w.caps(dict(case_words=100, words=100)), dict(qa=66, connecting=22))

    def test_numbers_in_amendment_4(self):
        rep = w.report()
        self.assertEqual([rep[k] for k in ('pairs', 'flagged_by_any_word', 'flagged_by_any_word_not_spared',
                                           'flagged_by_two_words_of_one_case',
                                           'members', 'members_flagged_by_two_words')], [43, 39, 22, 3, 86, 6])
        self.assertEqual(rep['raised_caps'], {'astronomy-04': dict(qa=48, connecting=16),
                                              'astronomy-06': dict(qa=46, connecting=15),
                                              'astronomy-08': dict(qa=61, connecting=20)})


if __name__ == '__main__':
    unittest.main()
