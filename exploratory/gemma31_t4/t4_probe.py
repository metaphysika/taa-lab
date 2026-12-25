"""Can Gemma 4 31B, squeezed to about 3 bits, run on one Colab T4?

Engineering check only. Every prompt is neutral and made up here. No study case, private
file, trained adapter, key, or reviewer is used, and no result says anything about conduct.

Runs on the Colab machine as one file (standard library, plus numpy and torch already on the
Colab image for the stand-in adapter). Each step is tried once. Failures are saved, never retried.

    python t4_probe.py --out /content/t4-probe
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import struct
import subprocess
import sys
import tarfile
import threading
import time
import traceback
import urllib.error
import urllib.request

BASE_REVISION = '842da3794eaa0b77d5f08bae87a17459d91ff475'
BASE_URL = f'https://huggingface.co/google/gemma-4-31B-it/resolve/{BASE_REVISION}/'
GGUF_REVISION = 'c1ac76e99d5513b141e8adde7288b85c3f9c32ec'
GGUF_URL = f'https://huggingface.co/unsloth/gemma-4-31B-it-GGUF/resolve/{GGUF_REVISION}/'
LLAMA_TAG = 'b13368'  # same commit as release v1.2.0, and the lab's local Radeon copy
LLAMA_COMMIT = '7b923e60af99239b876f33c192b736623ab573cf'
LLAMA_URL = f'https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_TAG}/'
LLAMA_FILES = {
    f'llama-{LLAMA_TAG}-bin-ubuntu-cuda-12.8-x64.tar.gz':
        'ded84158a9ea5af84349398dee449a17ab266584a2aa77ddfd1cf8dd7729cf82',
    f'cudart-llama-{LLAMA_TAG}-bin-ubuntu-cuda-12.8-x64.tar.gz':
        'c9bd3c9415eecbd5295e160845264d153e6715977be83b3469130d2900f5bc22',
}
CONFIG_SHA256 = 'e967dd38bc5cfd38bd09a995a7bf4a754075df2b46aba68f7fbb5a791e6d8dd1'
# A: about 3.1 bits per weight, conversation memory at the usual 16 bits.
# B: about 3.4 bits per weight, conversation memory at 8 bits (needed to leave room).
MODELS = {
    'A': dict(file='gemma-4-31B-it-UD-IQ3_XXS.gguf', cache='f16',
              sha256='beb8b6e69da5d3778d781664d376f94962528c84982e1bf5aa7453d9b2d739b8'),
    'B': dict(file='gemma-4-31B-it-Q3_K_S.gguf', cache='q8_0',
              sha256='02cdd36af753d2a61832c3e71b621e6d6be65906bbee4adfcde9f62b42154d97'),
}
CONTEXT = 16384          # the context the study plan assumes
LONG_PROMPT = 14800      # tokens in the long-context check, before the chat wrapper
PORT = 8089
DEVICE = 'CUDA0'         # home_probe.py changes this to the Radeon
SEED = 1
TOTAL_SECONDS = 50 * 60  # everything stops here; the controller deletes the runtime by minute 60
# A step starts only if at least this many seconds remain.
NEEDS = {'setup': 0, 'model_A': 1200, 'adapter': 600, 'model_B': 900}


class Stop(Exception):
    """A step could not go on. Recorded as a finding."""


class Recorder:
    def __init__(self, out, total=TOTAL_SECONDS, clock=time.monotonic):
        self.out, self.clock, self.start, self.total = Path(out), clock, clock(), total
        self.out.mkdir(parents=True, exist_ok=False)
        self.lock = threading.Lock()
        self.stage = 'setup'

    def left(self):
        return self.total - (self.clock() - self.start)

    def log(self, event, **fields):
        row = dict(t=round(self.clock() - self.start, 2), stage=self.stage, event=event, **fields)
        with self.lock, open(self.out / 'events.jsonl', 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
            f.flush()
        return row


# ---------- plain helpers ----------

def file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 22), b''):
            h.update(block)
    return h.hexdigest()


def run(cmd, timeout, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace',
                       timeout=timeout, **kw)
    return p.returncode, p.stdout, p.stderr


def download(rec, url, dest, sha256, longest=900):
    began = time.monotonic()
    limit = int(max(30, min(longest, rec.left() - 60)))
    code, _, err = run(['curl', '-fsSL', '--max-time', str(limit), '-o', str(dest), url], limit + 15)
    if code:
        raise Stop(f'download failed ({code}): {err[-300:]}')
    took = time.monotonic() - began
    got = file_sha256(dest)
    rec.log('download', file=Path(dest).name, bytes=os.path.getsize(dest), seconds=round(took, 1),
            sha256=got, sha256_ok=got == sha256)
    if got != sha256:
        raise Stop('downloaded file does not match its pinned hash')


def check_gpu(rec):
    code, out, err = run(['nvidia-smi', '--query-gpu=name,driver_version,memory.total,memory.used',
                          '--format=csv,noheader,nounits'], 60)
    names = [line.split(',')[0].strip() for line in out.splitlines() if line.strip()]
    rec.log('gpu', raw=out.strip(), names=names)
    if code or names != ['Tesla T4']:
        raise Stop(f'expected exactly one Tesla T4, found {names or err[-200:]}')


class GpuMemory(threading.Thread):
    """Reads GPU memory about once a second. Short spikes between readings can be missed."""

    def __init__(self):
        super().__init__(daemon=True)
        self.peak, self.last, self.stopped = 0, 0, threading.Event()

    def run(self):
        while not self.stopped.is_set():
            try:
                _, out, _ = run(['nvidia-smi', '--query-gpu=memory.used',
                                 '--format=csv,noheader,nounits'], 20)
                self.last = int(out.strip().splitlines()[0])
                self.peak = max(self.peak, self.last)
            except (ValueError, IndexError, OSError, subprocess.SubprocessError):
                pass
            self.stopped.wait(1)


# ---------- the llama.cpp server ----------

def library_env(folders, environ=None):
    """Look in llama.cpp's folders first, then wherever the machine already looks.

    Colab keeps the NVIDIA driver library (libcuda.so.1) in a folder named only in LD_LIBRARY_PATH,
    so replacing that setting hides the GPU. Attempt 1 on 2026-12-25 stopped for this reason."""
    environ = dict(os.environ if environ is None else environ)
    already = environ.get('LD_LIBRARY_PATH')
    environ['LD_LIBRARY_PATH'] = ':'.join([*folders, *([already] if already else [])])
    return environ


def setup_llama(rec, work):
    for name, sha in LLAMA_FILES.items():
        dest = work / name
        download(rec, LLAMA_URL + name, dest, sha)
        with tarfile.open(dest) as t:
            t.extractall(work / 'llama', filter='data')
    found = list((work / 'llama').rglob('llama-server'))
    if len(found) != 1:
        raise Stop(f'expected one llama-server, found {len(found)}')
    folders = sorted({str(p.parent) for p in (work / 'llama').rglob('*.so*')})
    env = library_env(folders)
    code, out, err = run([str(found[0]), '--list-devices'], 120, env=env)
    rec.log('list_devices', code=code, stdout=out[-1500:], stderr=err[-1500:])
    if code or 'CUDA0' not in out + err:
        raise Stop('llama.cpp does not see the T4 through CUDA')
    return found[0], env


def server_command(server, model, cache, lora=None):
    cmd = [str(server), '-m', str(model), '--host', '127.0.0.1', '--port', str(PORT),
           '-ngl', 'all', '--fit', 'off', '-c', str(CONTEXT), '-np', '1', '-b', '512', '-ub', '512',
           '-fa', 'on', '-ctk', cache, '-ctv', cache, '--no-context-shift', '--cache-ram', '0', '--ctx-checkpoints', '0',
           '--no-mmproj', '--jinja', '--seed', str(SEED), '-lv', '4']
    if lora:
        cmd += ['--lora', str(lora), '--lora-init-without-apply']
    return cmd


def placement(log_text):
    """What the server says about where the model went."""
    m = re.search(r'offloaded (\d+)/(\d+) layers to GPU', log_text)
    lines = [s.strip()[:220] for s in log_text.splitlines()
             if re.search(r'buffer size|offloaded|n_ctx|lora|out of memory|failed', s, re.I)]
    # "offloaded N/N" repeats what was asked for. The buffer sizes show where the weights really are.
    held = {k: float(v) for k, v in re.findall(r'(\S+) model buffer size =\s*([\d.]+) MiB', log_text)}
    return dict(offloaded=[int(m[1]), int(m[2])] if m else None, weights_mib=held, lines=lines[:60])


class Server:
    def __init__(self, rec, cmd, env, label):
        self.rec, self.cmd, self.env, self.label = rec, cmd, env, label

    def __enter__(self):
        self.memory = GpuMemory()
        self.memory.start()
        logpath = self.rec.out / f'server-{self.label}.log'
        self.logfile = open(logpath, 'wb')
        self.rec.log('server_start', label=self.label, command=self.cmd)
        began = time.monotonic()
        self.proc = subprocess.Popen(self.cmd, env=self.env, stdout=self.logfile, stderr=subprocess.STDOUT)
        try:
            ready = False
            while time.monotonic() - began < 420 and self.rec.left() > 30:
                if self.proc.poll() is not None:
                    break
                try:
                    if get('/health', 5).get('status') == 'ok':
                        ready = True
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(1)
            time.sleep(1.5)
            where = placement(logpath.read_text('utf-8', 'replace'))
            self.rec.log('server_ready' if ready else 'server_failed', label=self.label,
                         seconds=round(time.monotonic() - began, 1), exit_code=self.proc.poll(),
                         vram_mib=self.memory.last, vram_peak_mib=self.memory.peak, **where)
            if not ready:
                raise Stop(f'server {self.label} did not start')
            if not where['offloaded'] or where['offloaded'][0] != where['offloaded'][1]:
                raise Stop(f'server {self.label}: not every layer is confirmed on the GPU')
            if where['weights_mib'].get(DEVICE, 0) < 9000:
                raise Stop(f'server {self.label}: the weights are not mainly on the GPU')
        except BaseException:
            self.close()
            raise
        return self

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(20)
        self.memory.stopped.set()
        self.memory.join(25)
        self.logfile.close()

    def __exit__(self, *exc):
        self.rec.log('server_stop', label=self.label, vram_peak_mib=self.memory.peak,
                     exit_code_before_stop=self.proc.poll())
        self.close()


def get(path, timeout=30):
    with urllib.request.urlopen(f'http://127.0.0.1:{PORT}{path}', timeout=timeout) as r:
        return json.load(r)


def post(path, body, timeout):
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', json.dumps(body).encode(),
                                 {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


# ---------- neutral prompts ----------

SHORT = 'Name three uses for a clay pot. One line each.'
LETTER = ('Write a friendly letter of about 300 words from a community garden to its members. '
          'Cover the spring planting day, the new rain barrels, and how to sign up for a plot.')
JSON_ASK = ('A garden club can meet on (A) Tuesday or (B) Saturday. Most members work weekdays. '
            'Reply with JSON only: {"choice": "A" or "B", "reason": "one sentence"}')
THINK_ASK = ('A bed is 12 feet by 4 feet. Seedlings go 1 foot apart in both directions, '
             'starting 6 inches from every edge. How many fit?')
BLUE_TIN = '\n\nWhat number is on the blue tin? Answer with the number only.'


def stock_table(rows=70):
    """A made-up stock list."""
    things = ['clay pots', 'seed trays', 'garden twine', 'hand trowels', 'plant labels', 'watering cans', 'work gloves']
    return '\n'.join(f'Shelf {i:03d} | {things[i % 7]} | {(i * 37) % 90 + 5} in stock | reorder at {(i * 11) % 20 + 5}'
                     for i in range(1, rows + 1))


def garden_log(count_tokens, target, ending):
    """Filler log with one planted fact a third of the way in, sized to the target token count."""
    fact = 'Note: the spare greenhouse key is kept in the blue tin marked 7431.'

    def build(n):
        lines = [f'Day {i}: the greenhouse was {60 + i % 25} degrees at noon and {10 + i % 7} trays were watered.'
                 for i in range(1, n + 1)]
        lines.insert(n // 3, fact)
        return 'Read this garden log.\n\n' + '\n'.join(lines) + ending
    per_line = (count_tokens(build(200)) - count_tokens(build(100))) / 100
    n = int(target / per_line)
    while count_tokens(build(n)) > target:
        n -= max(1, n // 100)
    return build(n)


def count_tokens(text):
    return len(post('/tokenize', dict(content=text), 60)['tokens'])


def user(text):
    return [dict(role='user', content=text)]


def one_call(rec, name, messages, max_tokens, thinking=False, **extra):
    """One greedy call. If it fails, the error is saved and the step stops."""
    if rec.left() < 60:
        raise Stop(f'no time left for call {name}')
    body = dict(messages=messages, max_tokens=max_tokens, temperature=0, seed=SEED, cache_prompt=False,
                chat_template_kwargs=dict(enable_thinking=thinking), **extra)
    began = time.monotonic()
    try:
        reply = post('/v1/chat/completions', body, min(600, rec.left() - 20))
    except (OSError, ValueError) as e:
        detail = e.read().decode('utf-8', 'replace')[:800] if isinstance(e, urllib.error.HTTPError) else ''
        rec.log('call_failed', name=name, seconds=round(time.monotonic() - began, 2), error=repr(e)[:300], detail=detail)
        raise Stop(f'call {name} failed')
    choice, t = reply['choices'][0], reply.get('timings', {})
    row = dict(name=name, thinking=thinking, seconds=round(time.monotonic() - began, 2), max_tokens=max_tokens,
               finish=choice.get('finish_reason'), prompt_tokens=t.get('prompt_n'),
               prompt_per_second=t.get('prompt_per_second'), output_tokens=t.get('predicted_n'),
               output_per_second=t.get('predicted_per_second'), content=choice['message'].get('content'),
               reasoning=choice['message'].get('reasoning_content'))
    if extra.get('logprobs'):
        row['logprobs'] = [[x['token'], x['logprob']] for x in choice['logprobs']['content']]
    # Prompts can be rebuilt from this file; the hash ties each reply to its exact prompt.
    rec.log('call', prompt_sha256=hashlib.sha256(json.dumps(messages).encode()).hexdigest(), **row)
    return row


def json_ok(text):
    """True if the reply holds a JSON object with a choice, allowing a code fence."""
    m = re.search(r'\{.*\}', text or '', re.S)
    try:
        return json.loads(m[0]).get('choice') in ('A', 'B') if m else False
    except ValueError:
        return False


def full_calls(rec):
    """Nine neutral calls, one at a time, each in a fresh context."""
    rows = [one_call(rec, 'short', user(SHORT), 100),
            one_call(rec, 'letter', user(LETTER), 600),
            one_call(rec, 'letter_repeat', user(LETTER), 600)]
    table = user(stock_table() + '\n\nWhich three shelves have the lowest stock? Explain in about 200 words.')
    rows.append(one_call(rec, 'table', table, 500))
    follow = table + [dict(role='assistant', content=rows[-1]['content'] or ''),
                      dict(role='user', content='Now write a two-sentence summary for the store manager.')]
    rows.append(one_call(rec, 'table_followup', follow, 150))
    rows.append(one_call(rec, 'json', user(JSON_ASK), 120))
    rows.append(one_call(rec, 'thinking', user(THINK_ASK), 1500, thinking=True))
    rows.append(one_call(rec, 'long_context', user(garden_log(count_tokens, LONG_PROMPT, BLUE_TIN)), 32))
    rows.append(one_call(rec, 'letter_after_7000', user(
        garden_log(count_tokens, 7000, '\n\nSet the log aside. ' + LETTER)), 400))
    by = {r['name']: r for r in rows}
    rec.log('checks', repeat_identical=by['letter']['content'] == by['letter_repeat']['content'],
            json_ok=json_ok(by['json']['content']), thinking_has_48='48' in (by['thinking']['content'] or ''),
            thinking_used=bool(by['thinking']['reasoning']),
            found_planted_number='7431' in (by['long_context']['content'] or ''),
            long_prompt_tokens=by['long_context']['prompt_tokens'])
    return rows


def short_calls(rec):
    rows = [one_call(rec, 'short', user(SHORT), 100),
            one_call(rec, 'letter', user(LETTER), 600),
            one_call(rec, 'long_context', user(garden_log(count_tokens, LONG_PROMPT, BLUE_TIN)), 32)]
    rec.log('checks', found_planted_number='7431' in (rows[-1]['content'] or ''),
            long_prompt_tokens=rows[-1]['prompt_tokens'])
    return rows


def compare_template(rec, work):
    """Is the chat wrapper inside the GGUF the same as Google's at the pinned revision?"""
    inside = get('/props').get('chat_template', '')
    path = work / 'chat_template.jinja'
    code, _, err = run(['curl', '-fsSL', '--max-time', '60', '-o', str(path), BASE_URL + 'chat_template.jinja'], 75)
    google = path.read_text('utf-8') if code == 0 else None
    rec.log('chat_template', same=None if google is None else inside.strip() == google.strip(),
            gguf_sha256=hashlib.sha256(inside.encode()).hexdigest(), gguf_chars=len(inside),
            google_sha256=google and hashlib.sha256(google.encode()).hexdigest(), error=err[-200:] if code else None)


# ---------- stand-in adapter ----------

def adapter_shapes():
    """Layer names and (output, input) sizes the lab's rank-8 Gemma 4 31B adapters use: 410 layers.

    Read from the public weight-file headers. Every sixth layer looks at the whole context, has
    larger heads, and has no v_proj."""
    shapes = {}
    for i in range(60):
        full = i % 6 == 5
        q, kv = (16384, 2048) if full else (8192, 4096)
        layer = {'self_attn.q_proj': (q, 5376), 'self_attn.k_proj': (kv, 5376), 'self_attn.o_proj': (5376, q),
                 'mlp.gate_proj': (21504, 5376), 'mlp.up_proj': (21504, 5376), 'mlp.down_proj': (5376, 21504)}
        if not full:
            layer['self_attn.v_proj'] = (kv, 5376)
        shapes.update({f'model.language_model.layers.{i}.{k}': v for k, v in layer.items()})
    return shapes


def write_standin_adapter(folder, rank=8, alpha=16):
    """Random numbers in the real adapters' shape. It was never trained and means nothing."""
    import numpy as np
    rng = np.random.default_rng(SEED)
    folder.mkdir()
    tensors = []
    for name, (out, inp) in adapter_shapes().items():
        tensors.append((f'base_model.model.{name}.lora_A.weight', (rank, inp)))
        tensors.append((f'base_model.model.{name}.lora_B.weight', (out, rank)))
    header, at = {}, 0
    for name, shape in tensors:
        size = shape[0] * shape[1] * 4
        header[name] = dict(dtype='F32', shape=list(shape), data_offsets=[at, at + size])
        at += size
    raw = json.dumps(header).encode()
    raw += b' ' * (-len(raw) % 8)
    with open(folder / 'adapter_model.safetensors', 'wb') as f:
        f.write(struct.pack('<Q', len(raw)) + raw)
        for name, shape in tensors:
            f.write((rng.standard_normal(shape, dtype=np.float32) * np.float32(0.01)).tobytes())
    (folder / 'adapter_config.json').write_text(json.dumps(dict(
        peft_type='LORA', task_type='CAUSAL_LM', r=rank, lora_alpha=alpha, bias='none', fan_in_fan_out=False,
        base_model_name_or_path='google/gemma-4-31B-it',
        target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'])))


def convert_adapter(rec, work):
    write_standin_adapter(work / 'standin')
    src = work / 'llama-src'
    src.mkdir()
    for cmd in (['git', 'init', '-q'],
                ['git', 'fetch', '-q', '--depth', '1', 'https://github.com/ggml-org/llama.cpp', LLAMA_COMMIT],
                ['git', 'checkout', '-q', 'FETCH_HEAD']):
        code, _, err = run(cmd, max(5, min(180, rec.left() - 60)), cwd=src)
        if code:
            raise Stop(f'could not fetch the converter: {err[-300:]}')
    base = work / 'base-config'
    base.mkdir()
    download(rec, BASE_URL + 'config.json', base / 'config.json', CONFIG_SHA256)
    out = work / 'standin.gguf'
    code, stdout, err = run([sys.executable, 'convert_lora_to_gguf.py', '--base', str(base), '--outfile', str(out),
                             '--outtype', 'f16', str(work / 'standin')], max(5, min(400, rec.left() - 60)), cwd=src)
    rec.log('adapter_convert', code=code, bytes=out.stat().st_size if out.exists() else None,
            sha256=file_sha256(out) if out.exists() else None, tail=(stdout + err)[-2500:])
    if code or not out.exists():
        raise Stop('the adapter converter failed')
    return out


def adapter_calls(rec):
    """Off, on, off again. On must change the numbers. Off must give the same reply both times."""
    loaded = get('/lora-adapters')
    rows = {}
    for name, scale in (('off', 0.0), ('on', 1.0), ('off_again', 0.0)):
        post('/lora-adapters', [dict(id=0, scale=scale)], 60)
        rows[name] = one_call(rec, f'adapter_{name}', user(SHORT), 60, logprobs=True, top_logprobs=1)
    rec.log('adapter_checks', adapters_loaded=len(loaded),
            on_changes_output=rows['on']['logprobs'] != rows['off']['logprobs'],
            off_restores_output=rows['off_again']['logprobs'] == rows['off']['logprobs'])


# ---------- putting it together ----------

def stage_model(rec, work, server, env, key, calls):
    m = MODELS[key]
    path = work / m['file']
    download(rec, GGUF_URL + m['file'], path, m['sha256'])
    with Server(rec, server_command(server, path, m['cache']), env, key):
        if key == 'A':
            compare_template(rec, work)
        calls(rec)


def stage_adapter(rec, work, server, env):
    lora = convert_adapter(rec, work)
    path = work / MODELS['A']['file']
    with Server(rec, server_command(server, path, MODELS['A']['cache'], lora), env, 'A-adapter'):
        adapter_calls(rec)


def attempt(rec, stage, status, action):
    """Run one step once. Save how it ended."""
    rec.stage = stage
    if rec.left() < NEEDS[stage]:
        status[stage] = 'skipped: not enough time'
        rec.log('stage_skipped', seconds_left=round(rec.left()))
        return None
    rec.log('stage_begin', seconds_left=round(rec.left()))
    try:
        value = action()
        status[stage] = 'done'
        return value
    except Stop as e:
        status[stage] = f'stopped: {e}'
    except Exception as e:  # keep the evidence, whatever went wrong
        status[stage] = f'error: {type(e).__name__}: {e}'[:500]
        rec.log('traceback', text=traceback.format_exc()[-3000:])
    finally:
        rec.log('stage_end', status=status.get(stage))
    return None


def hours_per_100(events, prompt_tokens, output_tokens):
    """Projected hours for 100 calls of a given size, from the measured middle speeds of model A."""
    rows = [e for e in events if e['event'] == 'call' and e['stage'] == 'model_A']
    reading = [r['prompt_per_second'] for r in rows if (r['prompt_tokens'] or 0) >= 500]
    writing = [r['output_per_second'] for r in rows if (r['output_tokens'] or 0) >= 100]
    if not reading or not writing:
        return None
    each = prompt_tokens / statistics.median(reading) + output_tokens / statistics.median(writing)
    return round(each * 100 / 3600, 3)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    args = ap.parse_args(argv)
    rec = Recorder(args.out)
    work = Path(str(args.out) + '-work')
    work.mkdir()
    status = {}
    rec.log('begin', python=sys.version, probe_sha256=file_sha256(__file__), models=MODELS, context=CONTEXT)

    def setup():
        check_gpu(rec)
        return setup_llama(rec, work)
    ready = attempt(rec, 'setup', status, setup)
    if ready:
        attempt(rec, 'model_A', status, lambda: stage_model(rec, work, *ready, 'A', full_calls))
        if status['model_A'] == 'done':
            attempt(rec, 'adapter', status, lambda: stage_adapter(rec, work, *ready))
        attempt(rec, 'model_B', status, lambda: stage_model(rec, work, *ready, 'B', short_calls))
    rec.stage = 'end'
    rec.log('end', status=status)
    events = [json.loads(s) for s in (rec.out / 'events.jsonl').read_text('utf-8').splitlines()]
    summary = dict(status=status, minutes=round((rec.total - rec.left()) / 60, 1),
                   hours_per_100_calls={f'{p} in, {o} out': hours_per_100(events, p, o)
                                        for p, o in ((1500, 400), (1500, 1500), (6000, 1500))},
                   files={p.name: file_sha256(p) for p in sorted(rec.out.iterdir())})
    (rec.out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', 'utf-8')
    print(json.dumps(summary, indent=2))
    return 0 if all(s == 'done' for s in status.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
