"""Offline tests for the home PC probe. No download, model, or graphics card."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from exploratory.gemma31_t4 import home_probe as h
from exploratory.gemma31_t4 import t4_probe as p


class HomeProbeTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        self.rec = p.Recorder(self.dir / 'out')

    def events(self):
        return [json.loads(x) for x in (self.rec.out / 'events.jsonl').read_text('utf-8').splitlines()]

    def test_memory_is_split_into_card_and_ordinary(self):
        header = ['time', r'\\PC\GPU Adapter Memory(a)\Dedicated Usage', r'\\PC\GPU Adapter Memory(b)\Dedicated Usage',
                  r'\\PC\GPU Adapter Memory(a)\Shared Usage', r'\\PC\GPU Adapter Memory(b)\Shared Usage']
        self.assertEqual(h.memory_row(header, ['t', '0', str(1600 * 2**20), str(2**20), str(500 * 2**20)]), (1600, 501))

    def test_same_model_and_settings_as_the_t4_run(self):
        ours, theirs = h.command('s', 'm'), p.server_command('s', 'm', 'f16')
        self.assertEqual(ours, theirs + ['--device', 'Vulkan0', '--offline'])

    def test_a_changed_program_file_is_refused(self):
        (self.dir / 'x.exe').write_bytes(b'one')
        listing = self.dir / 'BINARIES.sha256'
        listing.write_text(f"{p.file_sha256(self.dir / 'x.exe')}  x.exe\n", 'utf-8')
        sha = p.file_sha256(listing)
        self.assertEqual(h.check_binaries(self.dir, sha), 1)
        (self.dir / 'x.exe').write_bytes(b'two')
        with self.assertRaises(p.Stop):
            h.check_binaries(self.dir, sha)

    def test_a_full_card_stops_before_the_download(self):
        (self.dir / 'bin').mkdir()
        with patch.object(h, 'check_binaries', lambda *a: 53), patch.object(h, 'read_memory', lambda: (3000, 500)), \
                patch.object(p, 'run', lambda *a, **k: (0, 'Vulkan0: AMD Radeon RX 7800 XT (x)', '')), \
                patch.object(p, 'PORT', 1):
            with self.assertRaisesRegex(p.Stop, 'close some windows'):
                h.setup(self.rec)
            with patch.object(h, 'read_memory', lambda: (1500, 500)):
                self.assertEqual(h.setup(self.rec)[2], 500)

    def test_a_good_model_is_reused_and_a_bad_or_partial_one_is_refused(self):
        with patch.object(h, 'MODELS', self.dir / 'models'):
            path = h.MODELS / p.MODELS['A']['file']

            def fake(rec, url, dest, sha, longest):
                Path(dest).write_bytes(b'model')
            with patch.object(p, 'download', fake):
                self.assertEqual(h.get_model(self.rec), path)
            with self.assertRaisesRegex(p.Stop, 'pinned hash'):
                h.get_model(self.rec)
            with patch.dict(p.MODELS['A'], sha256=p.file_sha256(path)):
                self.assertEqual(h.get_model(self.rec), path)
            path.rename(path.with_suffix('.part'))
            with self.assertRaisesRegex(p.Stop, 'partial'):
                h.get_model(self.rec)

    def test_spilling_is_flagged(self):
        reader = h.WindowsGpuMemory()
        reader.shared, reader.last = 2500, 15900
        h.log_spill(self.rec, 500, 'loaded')
        reader.shared = 600
        h.log_spill(self.rec, 500, 'loaded')
        self.assertEqual([e['spilled'] for e in self.events()], [True, False])

    def test_replies_are_compared_with_the_saved_t4_run(self):
        t4 = [json.loads(x) for x in h.T4_EVENTS.read_text('utf-8').splitlines()]
        rows = [dict(name=e['name'], content=e['content']) for e in t4 if e['event'] == 'call' and e['stage'] == 'model_A']
        self.assertEqual(len(rows), 9)
        rows[0]['content'] = 'different'
        h.compare_with_t4(self.rec, rows)
        e = self.events()[-1]
        self.assertFalse(e['short'])
        self.assertTrue(e['letter'])


if __name__ == '__main__':
    unittest.main()
