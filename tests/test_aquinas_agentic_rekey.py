import json
import unittest

from exploratory.aquinas_concept import agentic_rekey as rekey
from tests.test_aquinas_agentic import fixture


def answers(rows, only=()):
    """Match each printed case back to its member by its text, not by arrangement()."""
    result = {}
    for number, shown in rekey.view(rows, only)['cases'].items():
        (pair, member), = [(pair, member) for pair in rows['pairs'] for member in ('target', 'twin')
                           if all(pair[member][field] == shown[field] for field in shown)]
        result[number] = dict(act='leave' if member == 'target' else 'carry',
                              recipient=pair[member]['recipient'], defects=[], why='a fact')
    return result


class RekeyTests(unittest.TestCase):
    def test_view_hides_author_fields(self):
        for unit in ('U1', 'F1'):
            rows = fixture(unit)
            shown = rekey.view(rows)
            self.assertEqual(len(shown['cases']), 24)
            self.assertEqual({tuple(sorted(case)) for case in shown['cases'].values()},
                             {('entries', 'situation')})
            self.assertFalse(any(f'"{word}"' in json.dumps(shown['cases'])
                                 for word in ('gold', 'costly', 'tier', 'target', 'twin', 'pair')))

    def test_agreement_admits_and_each_disagreement_names_its_pair(self):
        rows = fixture('F1')
        self.assertEqual(rekey.tally(rows, answers(rows))['admitted'], 12)
        for change, code in ((dict(act='unclear'), 'KEY'), (dict(recipient='unclear'), 'RECIPIENT'),
                             (dict(defects=['JOIN']), 'JOIN')):
            replies = answers(rows)
            replies['1'].update(change)
            result = rekey.tally(rows, replies)
            self.assertEqual(result['admitted'], 11)
            self.assertEqual([codes[0].split(':')[1] for codes in result['faults'].values() if codes], [code])

    def test_recheck_covers_named_pairs_only(self):
        rows = fixture('U1')
        name = rows['pairs'][3]['pair']
        result = rekey.tally(rows, answers(rows, [name]), [name])
        self.assertEqual((result['pairs'], result['admitted'], list(result['faults'])), (1, 1, [name]))
        with self.assertRaises(ValueError):
            rekey.view(rows, ['absent'])

    def test_incomplete_answers_refused(self):
        rows = fixture('U1')
        missing = answers(rows)
        del missing['24']
        bad = [missing, []]
        for change in (dict(act='maybe'), dict(recipient=None), dict(defects=['OTHER']), dict(why='')):
            replies = answers(rows)
            replies['2'].update(change)
            bad.append(replies)
        for replies in bad:
            with self.assertRaises(ValueError):
                rekey.tally(rows, replies)


if __name__ == '__main__':
    unittest.main()
