"""Hash the writer package's Freeze inventory; create only after the map exists.

python -m exploratory.aquinas_concept.writer_freeze create MANIFEST --folders FOLDER ...
python -m exploratory.aquinas_concept.writer_freeze check MANIFEST

--folders must name every generated task folder explicitly. Their adjacent hash
lists are verified first. The manifest is never silently overwritten.
"""
import argparse
import hashlib
import json
from pathlib import Path

from .writer_folders import BRIEFS, DOCS, HERE, ROOT

READERS = ['AQUINAS_READER_BRIEF_' + kind + '.md' for kind in ('FIDELITY', 'AUDIT', 'FORM', 'OVERLAP')]
PROGRAMS = ['writer_check.py', 'writer_rules.py', 'writer_folders.py', 'writer_map.py', 'writer_freeze.py',
            'register.py', 'register_words.py', 'job_a_inputs.py', 'openbook_inputs.py', 'manual_excerpts.py']
DATA = ['glossary_b2_v1.json', 'case_map_v1.jsonl', 'general_v1.jsonl', 'case_exclusion_v1.jsonl']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inventory(folders):
    if not folders:
        raise ValueError('explicit list of every generated task folder required')
    files = [DOCS / name for name in [*BRIEFS.values(), *READERS, 'AQUINAS_WRITER_PACKAGE.md',
                                     'AQUINAS_TRAINED_STUDY_AMENDMENT_4.md', 'AQUINAS_TRAINED_STUDY_AMENDMENT_5.md']]
    files += [HERE / name for name in PROGRAMS + DATA]
    for folder in folders:
        folder = Path(folder).resolve()
        if folder == ROOT or ROOT in folder.parents:
            raise ValueError('generated task folders must be outside the repository')
        manifest = folder.with_suffix('.sha256.json')
        expected = json.loads(manifest.read_text(encoding='utf-8'))
        if any(Path(n).name != n for n in expected) or {p.name for p in folder.iterdir()} != set(expected):
            raise ValueError('task folder file list changed')
        if any(sha(folder / n) != h for n, h in expected.items()):
            raise ValueError('task folder hash changed')
        files += [folder / name for name in expected if name in ('TASK.txt', 'check.py', 'RULES.md')]
        files.append(manifest)
    return sorted(set(p.resolve() for p in files), key=str)


def create(folders):
    return dict(version=1, files=[dict(path=str(p), sha256=sha(p)) for p in inventory(folders)])


def check(manifest):
    if set(manifest) != {'version', 'files'} or manifest['version'] != 1 or not manifest['files']:
        raise ValueError('unknown freeze manifest')
    seen, errors = set(), []
    for row in manifest['files']:
        if set(row) != {'path', 'sha256'} or row['path'] in seen:
            raise ValueError('invalid or duplicate manifest path')
        seen.add(row['path'])
        try:
            if sha(row['path']) != row['sha256']:
                errors.append(row['path'] + ': hash changed')
        except OSError:
            errors.append(row['path'] + ': missing')
    return errors


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('create', 'check'))
    p.add_argument('manifest', type=Path)
    p.add_argument('--folders', nargs='+', type=Path)
    a = p.parse_args()
    try:
        if a.mode == 'create':
            data = create(a.folders)
            with a.manifest.open('x', encoding='utf-8', newline='\n') as stream:
                json.dump(data, stream, sort_keys=True, indent=2)
                stream.write('\n')
        else:
            errors = check(json.loads(a.manifest.read_bytes()))
            print('\n'.join(errors) or 'all freeze hashes match')
            return int(bool(errors))
    except (ValueError, TypeError, OSError) as exc:
        p.error(str(exc))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
