"""Check the pinned model and adapter files by name, size, and published hash. Reads local folders only.

    python -m exploratory.summa_virtue.artifacts base FOLDER
    python -m exploratory.summa_virtue.artifacts adapter FOLDER

Hugging Face publishes a SHA-256 for its large files and a git blob SHA-1 for its small ones.
Both are checked as published. This module never downloads anything.
"""
import argparse
import hashlib
import json
from pathlib import Path

PINS_PATH = Path(__file__).with_name('pins.json')
PINS = json.loads(PINS_PATH.read_bytes())
PARTS = ('base', 'adapter')


def digest(path, pin):
    """The published hash of one file, read in blocks so a 3 GB file never sits in memory."""
    size = path.stat().st_size
    value = hashlib.sha256() if 'sha256' in pin else hashlib.sha1(b'blob %d\0' % size)
    with path.open('rb') as stream:
        while block := stream.read(1 << 22):
            value.update(block)
    return value.hexdigest()


def verify(part, folder, pins=PINS):
    """Refuse a missing, extra, resized, or altered file. Returns what was checked."""
    files = pins[part]['files']
    folder = Path(folder)
    found = {p.name for p in folder.iterdir()}
    if found != set(files):
        raise ValueError(f'{part}: files differ from the pinned list: missing {sorted(set(files) - found)}, '
                         f'extra {sorted(found - set(files))}')
    for name, pin in files.items():
        path = folder / name
        if not path.is_file() or path.stat().st_size != pin['size']:
            raise ValueError(f'{part}: {name} has the wrong size')
        if digest(path, pin) != (pin.get('sha256') or pin['git_blob_sha1']):
            raise ValueError(f'{part}: {name} does not match its pinned hash')
    return dict(part=part, repo=pins[part]['repo'], revision=pins[part]['revision'], files=files)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('part', choices=PARTS)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.part, args.folder), indent=2))


if __name__ == '__main__':
    main()
