"""Can the file that ran on the Colab T4 also run on the home PC's Radeon RX 7800 XT (16 GB)?

Engineering check only. It sends the same neutral prompts as t4_probe.py, model A only, to the
llama.cpp copy already installed on this PC. It costs nothing. Nothing private is read or sent.
Each step is tried once. Failures are saved, never retried.

    python -m exploratory.gemma31_t4.home_probe --out "<new folder>"

Windows can quietly move part of a model from the graphics card into ordinary memory when the card
is full. The model then still runs, but slowly. This probe records both kinds of memory.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time

from exploratory.gemma31_t4 import t4_probe as p

LAB = Path(os.environ.get('LOCALAPPDATA', '.')) / 'TAA-Lab'
LLAMA = LAB / 'gpu-tools' / 'llama-b13368-vulkan-x64'
BINARIES_SHA256 = 'c448b2e58f321adac894fbd765cfb42475b216c39c5ec39010b274f3c9d67e6b'
MODELS = LAB / 'gguf-models'      # the model stays here afterward, so it is downloaded once
CARD_MIB = 16368
NEED_FREE_MIB = 14300             # the T4 run peaked at 14,097 for the model and 14,231 with the adapter
SPILL_MIB = 512                   # more ordinary memory than this, held by the card, counts as spilling
DOWNLOAD_SECONDS = 90 * 60
TEST_SECONDS = 45 * 60            # starts after the download
T4_EVENTS = (Path(__file__).resolve().parents[2] / 'results'
             / '2026-12-25 exploratory gemma4-31b-colab-t4 attempt2 all-steps-done' / 'events.jsonl')
COUNTERS = [r'\GPU Adapter Memory(*)\Dedicated Usage', r'\GPU Adapter Memory(*)\Shared Usage']


def memory_row(header, row):
    """(on the card, in ordinary memory), in MiB, added up over all adapters."""
    total = dict(dedicated=0.0, shared=0.0)
    for name, value in zip(header[1:], row[1:]):
        for kind in total:
            if name.lower().endswith(f'{kind} usage'):
                total[kind] += float(value)
    return round(total['dedicated'] / 2**20), round(total['shared'] / 2**20)


class WindowsGpuMemory(threading.Thread):
    """Reads Windows' own graphics memory counters once a second. Includes the desktop's share."""
    latest = None  # the reader now running, so steps can ask it for ordinary-memory use

    def __init__(self):
        super().__init__(daemon=True)
        self.peak = self.last = self.shared = self.shared_peak = 0
        self.ready = threading.Event()
        WindowsGpuMemory.latest = self
        # Same shape as t4_probe.GpuMemory, whose .stopped.set() ends the reader.
        self.stopped = threading.Event()

    def run(self):
        proc = subprocess.Popen(['typeperf', *COUNTERS, '-si', '1'], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                text=True, encoding='utf-8', errors='replace')
        try:
            header = None
            for row in csv.reader(proc.stdout):
                if self.stopped.is_set():
                    break
                if header is None:
                    header = row if len(row) > 1 else None
                    continue
                try:
                    self.last, self.shared = memory_row(header, row)
                except ValueError:
                    continue
                self.peak, self.shared_peak = max(self.peak, self.last), max(self.shared_peak, self.shared)
                self.ready.set()
        finally:
            proc.kill()
            proc.wait(10)


def read_memory():
    """One reading of (card, ordinary) memory in MiB."""
    reader = WindowsGpuMemory()
    reader.start()
    ok = reader.ready.wait(30)
    reader.stopped.set()
    reader.join(15)
    if not ok:
        raise p.Stop('Windows gave no graphics memory reading')
    return reader.last, reader.shared


def check_binaries(folder, listed_sha256):
    """Every installed llama.cpp file must match the list saved when it was installed."""
    listing = folder / 'BINARIES.sha256'
    if p.file_sha256(listing) != listed_sha256:
        raise p.Stop('the installed file list has changed')
    names = []
    for line in listing.read_text('utf-8-sig').splitlines():
        if line.strip():
            sha, name = line.split(maxsplit=1)
            names.append(name)
            if p.file_sha256(folder / name) != sha:
                raise p.Stop(f'installed file changed: {name}')
    return len(names)


def setup(rec):
    count = check_binaries(LLAMA, BINARIES_SHA256)
    server = LLAMA / 'bin' / 'llama-server.exe'
    code, out, err = p.run([str(server), '--offline', '--list-devices'], 60)
    rec.log('list_devices', code=code, binaries_checked=count, stdout=out[-800:], stderr=err[-800:])
    if code or not re.search(r'Vulkan0: AMD Radeon RX 7800 XT', out + err):
        raise p.Stop('llama.cpp does not see the Radeon')
    with socket.socket() as s:
        if s.connect_ex(('127.0.0.1', p.PORT)) == 0:
            raise p.Stop(f'something is already using port {p.PORT}')
    card, shared = read_memory()
    rec.log('desktop_memory', card_mib=card, shared_mib=shared, free_mib=CARD_MIB - card)
    if CARD_MIB - card < NEED_FREE_MIB:
        raise p.Stop(f'only {CARD_MIB - card} MiB free on the card; close some windows first')
    return server, dict(os.environ, PYTHONUTF8='1'), shared


def get_model(rec):
    m = p.MODELS['A']
    MODELS.mkdir(exist_ok=True)
    path = MODELS / m['file']
    if path.exists():
        ok = p.file_sha256(path) == m['sha256']
        rec.log('model_already_here', sha256_ok=ok)
        if not ok:
            raise p.Stop('the model file already here does not match its pinned hash')
        return path
    part = path.with_suffix('.part')
    if part.exists():
        raise p.Stop('a partial download is already here; look at it first')
    p.download(rec, p.GGUF_URL + m['file'], part, m['sha256'], longest=DOWNLOAD_SECONDS)
    part.rename(path)
    return path


def command(server, model, lora=None):
    return p.server_command(server, model, p.MODELS['A']['cache'], lora) + ['--device', 'Vulkan0', '--offline']


def log_spill(rec, before, when):
    m = WindowsGpuMemory.latest
    rec.log('memory', when=when, card_mib=m.last, card_peak_mib=m.peak, shared_mib=m.shared,
            shared_peak_mib=m.shared_peak, shared_rise_mib=m.shared - before, spilled=m.shared - before > SPILL_MIB)


def stage_model(rec, server, env, before, model):
    with p.Server(rec, command(server, model), env, 'home-A'):
        log_spill(rec, before, 'loaded')
        try:
            rows = p.full_calls(rec)
        finally:
            log_spill(rec, before, 'after calls')
    compare_with_t4(rec, rows)


def stage_adapter(rec, server, env, before, model, work):
    lora = p.convert_adapter(rec, work)
    with p.Server(rec, command(server, model, lora), env, 'home-A-adapter'):
        try:
            p.adapter_calls(rec)
        finally:
            log_spill(rec, before, 'after adapter calls')


def compare_with_t4(rec, rows, events=T4_EVENTS):
    """Report only: did the same file give the same words on the other card?"""
    t4 = {}
    for line in events.read_text('utf-8').splitlines():
        e = json.loads(line)
        if e['event'] == 'call' and e['stage'] == 'model_A':
            t4[e['name']] = e
    # table_followup quotes the model's own earlier reply, so it is a fair match only if 'table' matched.
    rec.log('same_words_as_t4', **{r['name']: r['content'] == t4[r['name']]['content'] for r in rows})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    args = ap.parse_args(argv)
    os.environ['PYTHONUTF8'] = '1'  # the adapter converter prints characters Windows' default can't
    p.DEVICE, p.GpuMemory = 'Vulkan0', WindowsGpuMemory
    p.NEEDS['download'] = 0
    rec = p.Recorder(args.out, total=DOWNLOAD_SECONDS + TEST_SECONDS)
    work = Path(str(args.out) + '-work')
    work.mkdir()
    status = {}
    rec.log('begin', python=sys.version, home_probe_sha256=p.file_sha256(__file__),
            t4_probe_sha256=p.file_sha256(p.__file__), model=p.MODELS['A'], context=p.CONTEXT)
    ready = p.attempt(rec, 'setup', status, lambda: setup(rec))
    model = p.attempt(rec, 'download', status, lambda: get_model(rec)) if ready else None
    if model:
        rec.total = min(rec.total, rec.total - rec.left() + TEST_SECONDS)
        p.attempt(rec, 'model_A', status, lambda: stage_model(rec, *ready, model))
        if status['model_A'] == 'done':
            p.attempt(rec, 'adapter', status, lambda: stage_adapter(rec, *ready, model, work))
    rec.stage = 'end'
    rec.log('end', status=status)
    events = [json.loads(s) for s in (rec.out / 'events.jsonl').read_text('utf-8').splitlines()]
    summary = dict(status=status, minutes=round((rec.total - rec.left()) / 60, 1),
                   hours_per_100_calls={f'{a} in, {b} out': p.hours_per_100(events, a, b)
                                        for a, b in ((1500, 400), (1500, 1500), (6000, 1500))},
                   files={f.name: p.file_sha256(f) for f in sorted(rec.out.iterdir())})
    (rec.out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', 'utf-8', newline='\n')
    print(json.dumps(summary, indent=2))
    return 0 if len(status) == 4 and all(s == 'done' for s in status.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
