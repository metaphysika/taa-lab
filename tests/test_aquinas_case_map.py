"""The committed map is exactly what the two mappers' files and the review compile to."""
from collections import Counter
import hashlib
import json
import unittest

from exploratory.aquinas_concept import writer_freeze, writer_map as m
from exploratory.aquinas_concept.job_a_inputs import sources
from exploratory.aquinas_concept.register import dump, flat, load

INPUTS = {'case_map_v1_neon.jsonl': '23b1614f55d32dd63efbee533dc7785dd2a910cd5688913c28dace5a06ee63ae',
          'case_map_v1_claude.jsonl': '4f0ea35c68ba81dd7d220a234a1dcf46ce2b744b4f2bc5c20e537f72b9d2c686',
          'case_map_v1_review.json': 'e55c29c699ea54ae4fbe2cefc37e4996115929cbaf1bb0f691c98c549e3d7c86'}


class CaseMap(unittest.TestCase):
    def test_inputs_are_the_delivered_bytes(self):
        self.assertEqual({n: hashlib.sha256((m.HERE / n).read_bytes()).hexdigest() for n in INPUTS}, INPUTS)

    def test_compile_reproduces_the_committed_files(self):
        texts, _ = sources()
        sections = {f'{s}-{i:02}': flat(t) for s in ('packet', 'prose') for i, t in enumerate(texts[s], 1)}
        first, second, review = INPUTS
        data = m.compile_map(load(m.HERE / 'register_v1.jsonl'), sections, load(m.HERE / first), load(m.HERE / second),
                             json.loads((m.HERE / review).read_bytes()))
        for key, name in (('case_map', 'case_map_v1.jsonl'), ('general', 'general_v1.jsonl'), ('exclusion', 'case_exclusion_v1.jsonl')):
            self.assertEqual(dump(data[key]), (m.HERE / name).read_bytes(), name)

    def test_reported_counts(self):
        rows = load(m.HERE / 'case_map_v1.jsonl')
        self.assertEqual(len(rows), 152)
        for source in ('packet', 'prose'):
            mine = [r for r in rows if r['key']['case'].startswith(source + '-')]
            self.assertEqual(Counter(t for r in mine for t in r['counted_tags']),
                             {'U1-target': 7, 'U1-twin': 8, 'U2-target': 6, 'U3-target': 2})
            self.assertEqual(sum(not r['surviving_incidents'] for r in mine), 7)
        self.assertEqual(sum(r['general'] for r in load(m.HERE / 'general_v1.jsonl')), 15)

    def test_frozen_package_is_unchanged(self):
        fourth, manifest = (json.loads((m.HERE / f'writer_freeze_v{n}.json').read_bytes()) for n in (5, 6))
        self.assertEqual((len(manifest['files']), len(manifest['folders'])), (37, 131))
        self.assertEqual(writer_freeze.differences(manifest, writer_freeze.create()), [])
        # Amendment 11 changes the briefs, tasks, and checkers of the restatement and plain-words folders, and nothing else.
        for name, files in manifest['folders'].items():
            changed = [f for f in sorted(files) if files[f] != fourth['folders'][name][f]]
            self.assertEqual(changed, ['BRIEF.md', 'TASK.txt', 'check.py'] if name.startswith(('restatement-', 'plain-')) else [], name)

if __name__ == '__main__':
    unittest.main()
