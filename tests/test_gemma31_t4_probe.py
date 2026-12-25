"""Offline tests for the Colab T4 probe. A fake server stands in: no download, model, or GPU."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import struct
import tempfile
import threading
import types
import unittest
from unittest.mock import patch

from exploratory.gemma31_t4 import t4_probe as p


class FakeLlama(BaseHTTPRequestHandler):
    scale = 0.0

    def log_message(self, *a):
        pass

    def send(self, body):
        raw = json.dumps(body).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.send({'/health': dict(status='ok'), '/props': dict(chat_template='T'),
                   '/lora-adapters': [dict(id=0, path='x', scale=0.0)]}[self.path])

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/tokenize':
            return self.send(dict(tokens=body['content'].split()))
        if self.path == '/lora-adapters':
            type(self).scale = body[0]['scale']
            return self.send(dict(success=True))
        text = body['messages'][-1]['content']
        reply = '7431' if 'blue tin?' in text else '{"choice": "B", "reason": "x"}' if 'JSON' in text else '48 fit.'
        thinking = body['chat_template_kwargs']['enable_thinking']
        choice = dict(finish_reason='stop', message=dict(content=reply, reasoning_content='12 x 4' if thinking else None))
        if body.get('logprobs'):
            choice['logprobs'] = dict(content=[dict(token='a', logprob=-1.0 - type(self).scale)])
        self.send(dict(choices=[choice], timings=dict(prompt_n=len(text.split()), prompt_per_second=100.0,
                                                      predicted_n=200, predicted_per_second=10.0)))


class ProbeTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)

    def serve(self):
        s = ThreadingHTTPServer(('127.0.0.1', 0), FakeLlama)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        patcher = patch.object(p, 'PORT', s.server_address[1])
        patcher.start()
        self.addCleanup(patcher.stop)

    def events(self, rec):
        return [json.loads(x) for x in (rec.out / 'events.jsonl').read_text('utf-8').splitlines()]

    def test_adapter_shape_matches_the_public_weights_and_the_labs_adapters(self):
        shapes = p.adapter_shapes()
        self.assertEqual(len(shapes), 410)
        # Rank 8, four bytes a number. The lab's Dec 1 adapter file is 244,980,744 bytes with its header.
        size = sum(sum(s) for s in shapes.values()) * 8 * 4
        self.assertEqual(size, 244858880)
        self.assertLess(244980744 - size, 200000)

    def test_standin_adapter_file_is_well_formed(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest('numpy is not installed here; it is on the Colab image')
        with patch.object(p, 'adapter_shapes', lambda: {'model.language_model.layers.0.self_attn.q_proj': (6, 4)}):
            p.write_standin_adapter(self.dir / 'a', rank=2)
        raw = (self.dir / 'a' / 'adapter_model.safetensors').read_bytes()
        n = struct.unpack('<Q', raw[:8])[0]
        header = json.loads(raw[8:8 + n])
        self.assertEqual(max(v['data_offsets'][1] for v in header.values()), len(raw) - 8 - n)
        self.assertEqual(len(header), 2)

    def test_calls_and_adapter_checks_against_a_fake_server(self):
        self.serve()
        rec = p.Recorder(self.dir / 'out')
        rec.stage = 'model_A'
        rows = p.full_calls(rec)
        self.assertEqual(len(rows), 9)
        checks = [e for e in self.events(rec) if e['event'] == 'checks'][0]
        for k in ('repeat_identical', 'json_ok', 'thinking_has_48', 'thinking_used', 'found_planted_number'):
            self.assertTrue(checks[k], k)
        self.assertLessEqual(rows[7]['prompt_tokens'], p.LONG_PROMPT)
        self.assertGreater(rows[7]['prompt_tokens'], p.LONG_PROMPT * 0.95)
        p.adapter_calls(rec)
        got = [e for e in self.events(rec) if e['event'] == 'adapter_checks'][0]
        self.assertTrue(got['on_changes_output'] and got['off_restores_output'])
        # 1,500 tokens at 100/s plus 400 at 10/s is 55 s a call, 1.528 hours per 100.
        self.assertEqual(p.hours_per_100(self.events(rec), 1500, 400), 1.528)

    def test_a_failed_call_is_saved_and_not_retried(self):
        rec = p.Recorder(self.dir / 'out')
        sent = []

        def broken(*a):
            sent.append(a)
            raise ConnectionResetError('gone')
        status = {}
        with patch.object(p, 'post', broken):
            p.attempt(rec, 'model_A', status, lambda: p.full_calls(rec))
        self.assertEqual(len(sent), 1)
        self.assertEqual(status['model_A'], 'stopped: call short failed')
        self.assertIn('call_failed', [e['event'] for e in self.events(rec)])

    def test_time_limits_skip_late_steps(self):
        now = [0.0]
        rec = p.Recorder(self.dir / 'out', clock=lambda: now[0])
        now[0] = p.TOTAL_SECONDS - p.NEEDS['model_B'] + 1
        status = {}
        p.attempt(rec, 'model_B', status, lambda: self.fail('should not run'))
        self.assertTrue(status['model_B'].startswith('skipped'))
        now[0] = p.TOTAL_SECONDS - 30
        with self.assertRaises(p.Stop):
            p.one_call(rec, 'late', p.user('hi'), 5)

    def test_the_machines_own_library_folder_is_kept(self):
        got = p.library_env(['/a', '/b'], {'LD_LIBRARY_PATH': '/usr/lib64-nvidia', 'X': '1'})
        self.assertEqual(got, {'LD_LIBRARY_PATH': '/a:/b:/usr/lib64-nvidia', 'X': '1'})
        self.assertEqual(p.library_env(['/a'], {})['LD_LIBRARY_PATH'], '/a')

    def test_wrong_gpu_is_refused(self):
        quiet = types.SimpleNamespace(log=lambda *a, **k: None)
        for name in ('NVIDIA L4, 580, 23034, 0\n', 'Tesla T4, 580, 15360, 0\nTesla T4, 580, 15360, 0\n', ''):
            with self.subTest(name), patch.object(p, 'run', lambda *a, **k: (0, name, '')):
                with self.assertRaises(p.Stop):
                    p.check_gpu(quiet)
        with patch.object(p, 'run', lambda *a, **k: (0, 'Tesla T4, 580, 15360, 0\n', '')):
            p.check_gpu(quiet)

    def test_placement_reads_the_layer_count(self):
        self.assertEqual(p.placement('x: offloaded 61/61 layers to GPU\n')['offloaded'], [61, 61])
        self.assertIsNone(p.placement('CUDA out of memory')['offloaded'])
        log = 'load_tensors:        CUDA0 model buffer size = 11200.50 MiB\nload_tensors:   CPU_Mapped model buffer size =  900.00 MiB\n'
        self.assertEqual(p.placement(log)['weights_mib'], {'CUDA0': 11200.5, 'CPU_Mapped': 900.0})

    def test_server_uses_the_gpu_for_everything_and_never_shrinks_the_context(self):
        cmd = p.server_command('s', 'm', 'f16')
        for flag, value in (('-ngl', 'all'), ('--fit', 'off'), ('-c', '16384'), ('-np', '1'),
                            ('--ctx-checkpoints', '0')):
            self.assertEqual(cmd[cmd.index(flag) + 1], value)


if __name__ == '__main__':
    unittest.main()
