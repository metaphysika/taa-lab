"""Local papermill rehearsal of a staged notebook with a scripted backend only."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from .job_a_run import approval
from .openbook_inputs import encode


def unpack_like_kaggle(folder):
    """Kaggle unpacks each top-level folder of a dataset without that folder's own name."""
    for child in [p for p in folder.iterdir() if p.is_dir()]:
        moved = child.rename(folder/(child.name + '.unpacking'))
        for item in list(moved.iterdir()):
            item.rename(folder/item.name)
        moved.rmdir()


def rehearse(stage, output, *, profile=None):
    approve = approval if profile is None else profile.approval
    import papermill
    stage, output = Path(stage).resolve(), Path(output).resolve()
    binding=json.loads((stage/'binding.json').read_bytes())
    slug=binding['source_dataset'].split('/')[1].removesuffix('-source')
    notebook=json.loads((stage/slug/'job_a.ipynb').read_bytes())
    with tempfile.TemporaryDirectory(prefix='job-a-scripted-') as td:
        root=Path(td)/'input'
        shutil.copytree(stage,root)
        source=root/binding['source_dataset'].split('/')[1]
        unpack_like_kaggle(source)
        receipt=root/binding['receipt_dataset'].split('/')[1]/'receipt.json'
        # Synthetic receipt exists only in this temporary scripted fixture.
        receipt.write_bytes(encode(dict(approved=True,approval_words=approve(binding),binding=binding)))
        code=''.join(notebook['cells'][0]['source'])
        code=code.replace("root = Path('/kaggle/input')",f'root = Path({str(root)!r})').replace(
              "Path('/kaggle/working')",f'Path({str(output)!r})')
        notebook['cells'][0]['source']=code.splitlines(keepends=True)
        bootstrap=f"import sys\nsys.path.insert(0,{str(source)!r})\n" + """from exploratory.aquinas_concept import job_a_backend

def scripted_backend(mounted, inputs):
    return (lambda section: [-1.0]*len(section['scored_positions']),
            lambda passage: list(passage['reference']))

job_a_backend.backend = scripted_backend
"""
        if profile is not None:
            bootstrap = bootstrap.replace('job_a_backend', 'job_a_check_backend').replace(
                "lambda passage: list(passage['reference'])",
                "lambda section: [-1.0]*len(section['scored_positions'])")
        notebook['cells'].insert(0,dict(id='scripted-fixture-only',cell_type='code',metadata={},
                 execution_count=None,outputs=[],source=bootstrap.splitlines(keepends=True)))
        output.mkdir(parents=True,exist_ok=False)
        local=output/'scripted-input.ipynb'
        local.write_bytes(encode(notebook))
        papermill.execute_notebook(str(local),str(output/'scripted-executed.ipynb'),cwd=str(output))
    report=json.loads((output/slug/'summary.json').read_bytes())
    expected = dict(surprise=60,continuation=180) if profile is None else dict(single=60,chunked=60)
    if not report['complete'] or report['counts'] != expected:
        raise ValueError('scripted notebook did not complete')
    print(encode(dict(scripted_only=True,counts=report['counts'],complete=report['complete'])).decode())
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    rehearse(a.stage,a.output)


if __name__ == '__main__':
    main()
