"""Local-only Job A staging. Writes files, prints approval, never uploads."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from .job_a_inputs import INPUT
from .job_a_run import SOURCE, SETTINGS, approval, validate_inputs
from .openbook_inputs import ROOT, encode, sha
from .openbook_run import MODEL, WHEELS, WHEEL_SHA, STACK
from .openbook_stage import NOTEBOOK


def stage(output, commit, owner, *, profile=None):
    source_names, settings, approve = SOURCE, SETTINGS, approval
    job, prefix, runner = "job-a", "aquinas-job-a-", "job_a_run"
    if profile is not None:
        source_names, settings, approve = profile.SOURCE, profile.SETTINGS, profile.approval
        job, prefix, runner = "job-a-check", "aquinas-job-a-check-", "job_a_check_run"
    if not re.fullmatch('[a-f0-9]{40}', commit) or not re.fullmatch('[a-z0-9_-]+', owner):
        raise ValueError('exact commit and owner required')
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT)
    inputs_raw = git('show', f'{commit}:{INPUT}')
    inputs = json.loads(inputs_raw)
    validate_inputs(inputs)
    texts = {'exploratory/aquinas_concept/'+n: h for n,h in inputs['source_sha256'].items()}
    names = (*source_names, INPUT, *texts)
    if git('rev-parse','HEAD').decode().strip() != commit or git('status','--porcelain','--',*names).strip():
        raise ValueError('exact clean checkout required')
    files = {name: git('show', f'{commit}:{name}') for name in names}
    if any(sha(files[n]) != h for n,h in texts.items()):
        raise ValueError('committed text mismatch')
    slug = prefix + sha(encode([commit,sha(inputs_raw)]))[:12]
    binding = dict(job=job, commit=commit, inputs_sha256=sha(inputs_raw), text_sha256=texts,
                   model=MODEL,wheels=WHEELS,wheel_sha256=WHEEL_SHA,stack=STACK,settings=settings,
                   adapter=None,source_dataset=f'{owner}/{slug}-source',
                   receipt_dataset=f'{owner}/{slug}-receipt',
                   source_sha256={n:sha(b) for n,b in files.items()})
    output = Path(output).resolve()
    if output.is_relative_to(ROOT.resolve()):
        raise ValueError('stage outside repo')
    output.mkdir(parents=True,exist_ok=False)
    dataset = output/(slug+'-source')
    # Kaggle unpacks each top-level folder without its own name; the wrapper keeps exploratory/ (openbook_stage).
    source = dataset/'taa-lab'
    source.mkdir(parents=True)
    (source/'COMMIT.txt').write_text(commit+'\n',encoding='utf-8')
    for name,data in files.items():
        dest=source/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
    receipt=output/(slug+'-receipt')
    receipt.mkdir()
    (receipt/'receipt.json').write_bytes(encode(dict(approved=False,approval_words=None,
             required_approval_words=approve(binding),binding=binding)))
    for folder,ref in ((dataset,binding['source_dataset']),(receipt,binding['receipt_dataset'])):
        (folder/'dataset-metadata.json').write_bytes(encode(dict(id=ref,title=folder.name,
                                  licenses=[dict(name='other')],isPrivate=True)))
    notebook=output/slug
    notebook.mkdir()
    code=NOTEBOOK.replace('binding = BINDING',f'binding = {binding!r}').replace('OUTPUT_SLUG',slug).replace(
          'exploratory.aquinas_concept.openbook_run import run',f'exploratory.aquinas_concept.{runner} import run')
    (notebook/'job_a.ipynb').write_bytes(encode(dict(nbformat=4,nbformat_minor=5,
        metadata=dict(kernelspec=dict(display_name='Python 3',name='python3',language='python')),
        cells=[dict(id='aquinas-agentic',cell_type='code',metadata={},execution_count=None,
                    outputs=[],source=code.splitlines(keepends=True))])))
    (notebook/'kernel-metadata.json').write_bytes(encode(dict(id=f'{owner}/{slug}',title=slug,
        code_file='job_a.ipynb',language='python',kernel_type='notebook',is_private=True,
        enable_gpu=True,enable_internet=False,dataset_sources=[binding['source_dataset'],binding['receipt_dataset'],WHEELS],
        model_sources=[MODEL])))
    (output/'binding.json').write_bytes(encode(binding))
    return binding


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--commit',required=True)
    p.add_argument('--owner',required=True)
    a=p.parse_args()
    print(approval(stage(a.output,a.commit,a.owner)))


if __name__ == '__main__':
    main()
