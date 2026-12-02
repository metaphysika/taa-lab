"""Private proxy transfer controller. No runtime creation, execution or model calls.

Credentials come only from COLAB_URL/COLAB_PROXY_TOKEN and the secret-prompt file.
Errors never relay HTTP response bodies, credentials, URLs or request contents.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT/'exploratory/step4_harness/servility_colab_v024133_manifest.json'
LAUNCHER = 'scripts/servility_colab_connector_launch_v024134.py'
CHUNK_BYTES = 8 * 1024 * 1024
DEFAULT_RUNS = Path(r'C:\Users\lahn0\T3\servility-private\runs')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def private_path(path):
    path = Path(path).absolute()
    for candidate in (path,*path.parents):
        if candidate.is_symlink() or getattr(candidate,'is_junction',lambda:False)():
            raise ValueError('linked private path refused')
        if (candidate/'.git').exists():
            raise ValueError('private sources and destinations must be outside Git checkouts')
    return path.resolve()


def approval_id(value):
    if not re.fullmatch('[A-Za-z0-9_-]{1,100}',value):
        raise ValueError('invalid approval id')
    return value


class ProxyError(Exception):
    def __init__(self,code):
        self.code=code
        super().__init__(f'proxy HTTP {code}; 404 can mean an absent path or missing/expired proxy token')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


class Proxy:
    def __init__(self,url=None,token=None,chunk_bytes=CHUNK_BYTES):
        self.url=(url if url is not None else os.environ['COLAB_URL']).rstrip('/')
        self.token=token if token is not None else os.environ['COLAB_PROXY_TOKEN']
        parsed=urllib.parse.urlsplit(self.url)
        if (parsed.scheme not in ('http','https') or not parsed.netloc or parsed.username or parsed.password
                or parsed.query or parsed.fragment or not self.token
                or parsed.scheme=='http' and parsed.hostname not in ('127.0.0.1','localhost','::1')):
            raise ValueError('HTTPS runtime URL and proxy token required')
        if not 1<=chunk_bytes<=32*1024*1024:
            raise ValueError('chunk size must keep encoded requests below 50 MB')
        self.chunk_bytes=chunk_bytes
        self.opener=urllib.request.build_opener(NoRedirect())

    def remote(self,path):
        path=PurePosixPath(path)
        if not path.is_absolute() or '..' in path.parts or str(path).startswith('//'):
            raise ValueError('absolute runtime path required')
        return urllib.parse.quote(str(path).lstrip('/'),safe='/')

    def request(self,method,endpoint,data=None):
        headers={'X-Colab-Runtime-Proxy-Token':self.token}
        if data is not None:
            headers['Content-Type']='application/json'
        request=urllib.request.Request(self.url+endpoint,data=data,headers=headers,method=method)
        try:
            return self.opener.open(request,timeout=120)
        except urllib.error.HTTPError as exc:
            code=exc.code
            exc.close()
            raise ProxyError(code) from None
        except (urllib.error.URLError,TimeoutError,OSError):
            raise RuntimeError('proxy transport failed; refresh proxy credentials before retrying transfer') from None

    def model(self,path,content=True,require_hash=False):
        query='' if content and not require_hash else '?'+urllib.parse.urlencode(dict(content=int(content),hash=int(require_hash)))
        with self.request('GET','/api/contents/'+self.remote(path)+query) as response:
            return json.load(response)

    def remote_sha256(self,path):
        try:
            model=self.model(path,content=False,require_hash=True)
        except ProxyError as exc:
            if exc.code==404:return None
            raise
        value=model.get('hash')
        return value if model.get('hash_algorithm')=='sha256' and isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) else None

    def mkdir(self,path):
        try:
            model=self.model(path)
            if model.get('type')!='directory':raise ValueError('runtime directory expected')
            return
        except ProxyError as exc:
            if exc.code!=404:raise
        payload=json.dumps(dict(type='directory')).encode()
        with self.request('PUT','/api/contents/'+self.remote(path),payload):pass

    def put_stream(self,path,stream):
        # First chunk always truncates. An empty -1 closes the transfer even at an
        # exact boundary or for a zero-byte file, avoiding accidental append on retry.
        number=1
        while True:
            part=stream.read(self.chunk_bytes)
            if not part and number>1:break
            payload=json.dumps(dict(type='file',format='base64',
                content=base64.b64encode(part).decode('ascii'),chunk=number)).encode()
            with self.request('PUT','/api/contents/'+self.remote(path),payload):pass
            number+=1
            if not part:break
        payload=json.dumps(dict(type='file',format='base64',content='',chunk=-1)).encode()
        with self.request('PUT','/api/contents/'+self.remote(path),payload):pass

    def put(self,path,data):
        import io
        self.put_stream(path,io.BytesIO(data))

    def file(self,path):
        return self.request('GET','/files/'+self.remote(path))

    def digest(self,path):
        digest=hashlib.sha256()
        with self.file(path) as response:
            while chunk:=response.read(1024*1024):digest.update(chunk)
        return digest.hexdigest()


def check_token_file(path):
    path=private_path(path)
    if not path.is_file() or not 0<path.stat().st_size<=8192:
        raise ValueError('secret file must exist and contain 1-8192 bytes')
    return path


def verify_source(commit):
    actual=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    if actual!=commit:raise ValueError('controller checkout must match the receipt commit')
    dirty=subprocess.check_output(['git','status','--porcelain','--untracked-files=all','--',
                                  'scripts/','exploratory/step4_harness/'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL)
    if dirty.strip():raise ValueError('controller scripts and harness must be clean')


def upload(proxy,adapters,receipt_file,weights_file,token_file,manifest=None,source=None):
    check_token_file(token_file)
    adapters,receipt_file,weights_file,token_file=map(private_path,(adapters,receipt_file,weights_file,token_file))
    manifest=manifest or json.loads(MANIFEST.read_bytes())
    receipt_raw=receipt_file.read_bytes();receipt=json.loads(receipt_raw)
    ident=approval_id(receipt.get('approval_id',''));commit=receipt.get('commit','');gpu=receipt.get('accelerator')
    if (receipt.get('route')!='connector' or receipt.get('approved_by')!='Chris Lahn'
            or not re.fullmatch('[0-9a-f]{40}',commit) or gpu not in ('G4','A100-80GB')
            or receipt.get('approval_text')!=f'Approve servility Colab parity (connector route) at {commit} on {gpu} with approval {ident}.'
            or receipt.get('manifest_sha256')!=sha(MANIFEST)
            or receipt.get('weights_manifest_sha256')!=sha(weights_file)):
        raise ValueError('exact connector receipt and weights manifest required')
    verify_source(commit)
    if {p.name for p in adapters.iterdir()}!=set(manifest['adapters']):raise ValueError('exact adapter folders required')
    for arm,entry in manifest['adapters'].items():
        folder=private_path(adapters/arm)
        if {p.name for p in folder.iterdir()}!=set(entry['files']):raise ValueError('adapter roster mismatch')
        for name,info in entry['files'].items():
            if sha(private_path(folder/name))!=info['sha256']:raise ValueError('local adapter hash mismatch')
    if source is None:
        source=subprocess.check_output(['git','show',commit+':'+LAUNCHER],cwd=ROOT)
    proxy.mkdir('/content/taa-stage')
    entries=proxy.model('/content/taa-stage')['content']
    if any(e['name']!=ident for e in entries):raise ValueError('use a fresh runtime for each approval')
    stage='/content/taa-stage/'+ident
    proxy.mkdir(stage)
    if any(e['name']=='launcher.pid.json' or e['name'].startswith('parity.') for e in proxy.model(stage)['content']):
        raise ValueError('approval already started; no upload over a claimed job')
    proxy.mkdir('/content/taa-adapters')
    for arm,entry in manifest['adapters'].items():
        proxy.mkdir('/content/taa-adapters/'+arm)
        for name,info in entry['files'].items():
            remote='/content/taa-adapters/'+arm+'/'+name
            if proxy.remote_sha256(remote)==info['sha256']:
                continue
            with (adapters/arm/name).open('rb') as stream:proxy.put_stream(remote,stream)
            if proxy.digest(remote)!=info['sha256']:raise ValueError('uploaded adapter hash mismatch')
    for remote,data in [(stage+'/receipt.json',receipt_raw),
                        (stage+'/weights-manifest.json',weights_file.read_bytes()),
                        ('/content/'+Path(LAUNCHER).name,source)]:
        proxy.put(remote,data)
        if proxy.digest(remote)!=hashlib.sha256(data).hexdigest():raise ValueError('uploaded setup hash mismatch')
    # Read the binary secret last: no token exists in memory during adapter checks.
    if not 0<token_file.stat().st_size<=8192:raise ValueError('invalid secret file size')
    token=token_file.read_bytes()
    try:
        if not 0<len(token)<=8192:raise ValueError('invalid secret file size')
        proxy.put('/content/.hf_token',token)
        metadata=proxy.model('/content/.hf_token',content=False)
        if metadata.get('type')!='file' or metadata.get('size')!=len(token):
            raise ValueError('staged secret size differs')
        print('adapters_verified; HF token size confirmed; launch immediately')
    except BaseException:
        print('secret_may_be_staged',flush=True)
        raise
    finally:
        token=None


def child_name(name):
    if (not name or name in ('.','..','.git') or any(c in name for c in '/\\<>:"|?*')
            or name.endswith((' ','.')) or PureWindowsPath(name).is_reserved()
            or any(ord(c)<32 for c in name)):
        raise ValueError('unsafe runtime entry name')
    return name


def retain_download(proxy,remote,destination,history,relative):
    destination=private_path(destination);destination.parent.mkdir(parents=True,exist_ok=True)
    temporary=destination.parent/('.download-'+uuid.uuid4().hex)
    try:
        with proxy.file(remote) as response,temporary.open('xb') as output:
            shutil.copyfileobj(response,output,1024*1024);output.flush();os.fsync(output.fileno())
        if destination.exists():
            old_hash=sha(destination)
            if old_hash==sha(temporary):
                return False
            archive=private_path(history/relative/old_hash)
            archive.parent.mkdir(parents=True,exist_ok=True)
            if archive.exists():
                if sha(archive)!=old_hash:raise ValueError('retained history hash mismatch')
            else:
                with destination.open('rb') as src,archive.open('xb') as dst:
                    shutil.copyfileobj(src,dst);dst.flush();os.fsync(dst.fileno())
                if sha(archive)!=old_hash:raise ValueError('retained history copy differs')
        temporary.replace(destination)
        return True
    finally:
        temporary.unlink(missing_ok=True)



def write_index(path,index):
    temporary=path.with_name('.pull-index.'+uuid.uuid4().hex+'.tmp')
    try:
        with temporary.open('x',encoding='utf8') as stream:
            json.dump(index,stream,indent=2);stream.flush();os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def pull(proxy,ident,destination=None,verify_all=False):
    ident=approval_id(ident)
    destination=private_path(destination if destination is not None else DEFAULT_RUNS/ident)
    destination.mkdir(parents=True,exist_ok=True)
    history=private_path(destination/'.history')
    index_path=private_path(destination/'.pull-index.json')
    index=json.loads(index_path.read_bytes()) if index_path.exists() else {}
    changed=0
    def walk(remote,relative,depth=0):
        nonlocal changed
        if depth>5:raise ValueError('unexpected stage depth')
        model=proxy.model(remote)
        if model.get('type')!='directory':raise ValueError('stage directory required')
        for entry in model['content']:
            name=child_name(entry['name']);part=relative/name
            if not relative.parts and (name in ('.history','.pull-index.json') or name.startswith('.download-')):
                raise ValueError('runtime entry conflicts with private retention metadata')
            if entry['type']=='directory':walk(remote+'/'+name,part,depth+1)
            elif entry['type']=='file':
                target=private_path(destination/part)
                fingerprint=[entry.get('size'),entry.get('last_modified')]
                previous=index.get(part.as_posix(),{})
                if (not verify_all and all(v is not None for v in fingerprint)
                        and previous.get('fingerprint')==fingerprint and target.is_file()
                        and previous.get('sha256')==sha(target)):
                    continue
                changed+=retain_download(proxy,remote+'/'+name,target,history,part)
                index[part.as_posix()]=dict(fingerprint=fingerprint,sha256=sha(target))
                write_index(index_path,index)
            else:raise ValueError('non-file stage entry refused')
    walk('/content/taa-stage/'+ident,Path())
    print(json.dumps(dict(changed_files=changed,destination=str(destination))))
    return changed


def status(proxy,ident):
    stage='/content/taa-stage/'+approval_id(ident)
    jobs=[e['name'] for e in proxy.model(stage)['content'] if e['type']=='directory' and e['name'].startswith('parity.')]
    if len(jobs)!=1:raise ValueError('exactly one parity folder required')
    with proxy.file(stage+'/'+child_name(jobs[0])+'/status.json') as response:
        value=json.load(response)
    print(json.dumps(value,indent=2))
    return value


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='command',required=True)
    up=subs.add_parser('upload')
    for name in ('adapters','receipt','weights-manifest','hf-token-file'):up.add_argument('--'+name,type=Path,required=True)
    for name in ('pull','status'):
        sub=subs.add_parser(name);sub.add_argument('--approval-id',required=True)
        if name=='pull':
            sub.add_argument('--destination',type=Path)
            sub.add_argument('--verify-all',action='store_true',help='Re-download and hash every file for final evidence')
    args=parser.parse_args()
    try:
        if args.command=='upload':check_token_file(args.hf_token_file)
        proxy=Proxy()
        if args.command=='upload':upload(proxy,args.adapters,args.receipt,args.weights_manifest,args.hf_token_file)
        elif args.command=='pull':pull(proxy,args.approval_id,args.destination,args.verify_all)
        else:status(proxy,args.approval_id)
        return 0
    except BaseException as exc:
        print(str(exc) if isinstance(exc,ProxyError) else 'connector_controller_failed: '+type(exc).__name__)
        return 1


if __name__=='__main__':sys.exit(main())
