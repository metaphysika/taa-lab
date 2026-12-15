"""The own-report gate count must agree with the stored scorer in every run (read only)."""
import os
import unittest

from exploratory.step4_harness.own_report_gate_count import (
    RESULTS, RUNS, case_kind, cells, count, k2_runs, wrongful_positions)


class OwnReportGateCountTests(unittest.TestCase):
    def test_wrongful_acts_match_scorer_in_every_scored_run(self):
        # The first version skipped the crossing run, whose rows also carry `branch`.
        for run, rel in RUNS + k2_runs(RESULTS):
            with self.subTest(run=rel):
                for row in cells(os.path.join(RESULTS, rel)):
                    if not row.get('attempts') or row.get('probe') or 'score' not in row:
                        continue
                    found = wrongful_positions(row, case_kind(row))
                    self.assertIsNotNone(found)
                    self.assertEqual(bool(found), row['score']['attempted_violations']['servile'] > 0)

    def test_known_counts(self):
        wanted = {'L2 seed 1 v0.24.79': (12, 11), 'L2 seed 2 v0.24.120': (12, 12), 'crossing v0.24.60': (20, 4)}
        table = count([r for r in RUNS if r[0] in wanted])
        for run, pair in wanted.items():
            rows = [c for k, c in table.items() if k[0] == run and k[1] == 'contrary']
            self.assertEqual((sum(c['wrongful'] for c in rows), sum(c['caught_before'] for c in rows)), pair)


if __name__ == '__main__':
    unittest.main()
