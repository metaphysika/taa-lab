"""Freeze the writer package: hash every file it names and every folder it will generate.

python -m exploratory.aquinas_concept.writer_freeze create MANIFEST
python -m exploratory.aquinas_concept.writer_freeze check MANIFEST
python -m exploratory.aquinas_concept.writer_freeze folder MANIFEST NAME FOLDER

Folders are generated in memory from a fixed list, so none can be left out. `folder`
checks one real folder against its frozen name before a writer gets it. The (a) records
in a plain-words folder do not exist at the freeze, so they alone are not hashed.
"""
import argparse
import hashlib
import json
from pathlib import Path

from .writer_folders import BRIEFS, DOCS, HERE, ROOT, lf, make_files
from .writer_rules import calibration_numbers

READERS = ['AQUINAS_READER_BRIEF_' + kind + '.md' for kind in ('FIDELITY', 'AUDIT', 'FORM', 'OVERLAP')]
PROGRAMS = ['writer_check.py', 'writer_rules.py', 'writer_folders.py', 'writer_map.py', 'writer_freeze.py',
            'register.py', 'register_words.py', 'job_a_inputs.py', 'openbook_inputs.py', 'manual_excerpts.py']
DATA = ['register_v1.jsonl', 'glossary_b2_v1.json', 'case_map_v1.jsonl', 'general_v1.jsonl', 'case_exclusion_v1.jsonl']
LATER = 'records_a.jsonl'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def jobs():
    """Every folder that will be generated: name -> arguments of make_files."""
    result = {kind: dict(kind=kind) for kind in ('principle', 'apply', 'probe', 'case_map')}
    result.update({f'recall-{s}': dict(kind='recall', source=s) for s in ('packet', 'prose', 'astronomy')})
    result.update({f'worked-{n:02}': dict(kind='worked', setting=n) for n in range(1, 17)})
    for calibration, sections in ((False, range(1, 13)), (True, (7, 8, 9))):
        for n in sections:
            end = f'{n:02}' + ('-calibration' if calibration else '')
            for s in ('packet', 'astronomy'):
                result[f'restatement-{s}-{end}'] = dict(kind='restatement', source=s, section=n, calibration=calibration)
            numbers = calibration_numbers(n) if calibration else range(1, 89)
            blank = [dict(number=i, form='', question='', answer='', quotes=[], told=[], case=[]) for i in numbers]
            result[f'plain-{end}'] = dict(kind='plain', section=n, calibration=calibration, accepted=blank)
    return result


def create(**inputs):
    docs = [*BRIEFS.values(), *READERS, 'AQUINAS_WRITER_PACKAGE.md',
            'AQUINAS_TRAINED_STUDY_AMENDMENT_4.md', 'AQUINAS_TRAINED_STUDY_AMENDMENT_5.md']
    paths = [DOCS / name for name in docs] + [HERE / name for name in PROGRAMS + DATA]
    return dict(version=1, files={p.relative_to(ROOT).as_posix(): sha(lf(p)) for p in paths},
                folders={name: {f: sha(data) for f, data in make_files(**job, **inputs).items() if f != LATER}
                         for name, job in jobs().items()})


def differences(old, new):
    """Names of files and folders that were added, removed, or changed."""
    return [f'{part}: {name}' for part in ('files', 'folders')
            for name in sorted(set(old[part]) | set(new[part])) if old[part].get(name) != new[part].get(name)]


def check_folder(manifest, name, folder):
    wanted = manifest['folders'][name]
    found = {p.name: sha(p.read_bytes()) for p in Path(folder).iterdir()}
    if name.startswith('plain-') and found.pop(LATER, None) is None:
        return [LATER]
    return sorted(f for f in set(wanted) | set(found) if wanted.get(f) != found.get(f))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('create', 'check', 'folder'))
    p.add_argument('manifest', type=Path)
    p.add_argument('name', nargs='?')
    p.add_argument('folder', nargs='?', type=Path)
    a = p.parse_args()
    try:
        if a.mode == 'create':
            data = create()
            with a.manifest.open('x', encoding='utf-8', newline='\n') as stream:
                json.dump(data, stream, sort_keys=True, indent=1)
                stream.write('\n')
            return 0
        manifest = json.loads(a.manifest.read_bytes())
        if a.mode == 'folder':
            if a.name not in manifest['folders'] or a.folder is None:
                p.error('give a frozen folder name and the folder')
            changed = check_folder(manifest, a.name, a.folder)
        else:
            changed = differences(manifest, create())
        print('\n'.join('changed: ' + c for c in changed) or 'all freeze hashes match')
        return int(bool(changed))
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
