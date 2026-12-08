"""Local-only public agentic staging. Never uploads or invokes Kaggle."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from .agentic import STEPS, problems
from .agentic_run import approval, SOURCE
from .openbook_inputs import ROOT, encode, sha
from .openbook_run import MODEL, WHEELS, STACK, SETTINGS
from .openbook_stage import NOTEBOOK, validate_quota
from .u1_giveaway import load


def blob(commit, name):
    return subprocess.check_output(['git','show',f'{commit}:{name}'],cwd=ROOT)


def require_checkout(commit, paths):
    head = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    dirty = subprocess.check_output(['git','status','--porcelain','--untracked-files=all','--',*paths],cwd=ROOT)
    if head != commit or dirty.strip():
        raise ValueError('stage from the exact clean commit, including public unit files')


def stage(output, commit, owner, cases, quota_hours, allowance_hours):
    validate_quota(quota_hours, allowance_hours)
    if not re.fullmatch('[a-f0-9]{40}',commit) or not re.fullmatch('[a-z0-9_-]+',owner):
        raise ValueError('exact commit and owner required')
    if list(cases) not in (['U1'],['F1'],['U1','F1']):
        raise ValueError('one named unit or both in U1,F1 order')
    if any(not re.fullmatch(r'exploratory/aquinas_agentic_public/[A-Za-z0-9_-]+\.json', n) for n in cases.values()):
        raise ValueError('only public unit paths allowed')
    require_checkout(commit, [*SOURCE, *cases.values()])
    files = {n:blob(commit,n) for n in SOURCE}
    bound = {}
    for unit,name in cases.items():
        if not re.fullmatch(r'exploratory/aquinas_agentic_public/[A-Za-z0-9_-]+\.json',name):
            raise ValueError('only public unit paths allowed')
        raw = blob(commit,name)
        rows=load(raw)
        if rows['unit'] != unit or problems(rows):
            raise ValueError('invalid public unit')
        files[name]=raw
        bound[unit]=dict(path=name,sha256=sha(raw))
    # Planning assumptions, not an empirical fit claim; no extra probe job.
    estimated_seconds = 1800 + len(cases)*24*STEPS*768/8
    if estimated_seconds > min(quota_hours,allowance_hours,11)*3600:
        raise ValueError('insufficient quota for conservative planning estimate')
    suffix=sha(encode([commit,bound]))[:12]
    slug='aquinas-agentic-'+suffix
    source_slug=slug+'-source'
    receipt_slug=slug+'-receipt'
    binding=dict(commit=commit,job='public-agentic',units=list(cases),cases=bound,
                 model=MODEL,wheels=WHEELS,stack=STACK,settings=SETTINGS,steps=STEPS,
                 adapter=None,reading=None,quota_hours=quota_hours,allowance_hours=allowance_hours,
                 time_limit_seconds=int(min(quota_hours,allowance_hours,11)*3600),
                 estimated_seconds=estimated_seconds,source_dataset=f'{owner}/{source_slug}',
                 receipt_dataset=f'{owner}/{receipt_slug}',source_sha256={n:sha(b) for n,b in files.items()})
    output=Path(output).resolve()
    if output.is_relative_to(ROOT.resolve()):
        raise ValueError('stage outside repo')
    output.mkdir(parents=True,exist_ok=False)
    def dataset(name):
        folder=output/name
        folder.mkdir()
        (folder/'dataset-metadata.json').write_bytes(encode(dict(id=f'{owner}/{name}',title=name,
                                                            licenses=[dict(name='other')],isPrivate=True)))
        return folder
    source=dataset(source_slug)/'taa-lab'
    source.mkdir()
    (source/'COMMIT.txt').write_text(commit+'\n',encoding='utf-8')
    for n,b in files.items():
        dest=source/n
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(b)
    (dataset(receipt_slug)/'receipt.json').write_bytes(encode(dict(approved=False,approval_words=None,
                required_approval_words=approval(binding),binding=binding)))
    folder=output/slug
    folder.mkdir()
    code=NOTEBOOK.replace('binding = BINDING',f'binding = {binding!r}').replace('OUTPUT_SLUG',slug).replace(
        'exploratory.aquinas_concept.openbook_run import run','exploratory.aquinas_concept.agentic_run import run')
    # Kaggle's papermill refuses a notebook with no kernel name before any cell runs (launch 1, 2026-12-06).
    kernelspec=dict(display_name='Python 3',name='python3',language='python')
    (folder/'agentic.ipynb').write_bytes(encode(dict(nbformat=4,nbformat_minor=5,metadata=dict(kernelspec=kernelspec),cells=[
        dict(id='aquinas-agentic',cell_type='code',metadata={},execution_count=None,outputs=[],source=code.splitlines(keepends=True))])))
    (folder/'kernel-metadata.json').write_bytes(encode(dict(id=f'{owner}/{slug}',title=slug,
        code_file='agentic.ipynb',language='python',kernel_type='notebook',is_private=True,enable_gpu=True,
        enable_internet=False,dataset_sources=[binding['source_dataset'],binding['receipt_dataset'],WHEELS],model_sources=[MODEL])))
    (output/'binding.json').write_bytes(encode(binding))
    return binding


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--commit',required=True)
    p.add_argument('--owner',required=True)
    p.add_argument('--u1')
    p.add_argument('--f1')
    p.add_argument('--quota-hours',type=float,required=True)
    p.add_argument('--allowance-hours',type=float,required=True)
    a=p.parse_args()
    print(encode(stage(a.output,a.commit,a.owner,{u:n for u,n in [('U1',a.u1),('F1',a.f1)] if n},
                       a.quota_hours,a.allowance_hours)).decode())

if __name__=='__main__':
    main()
