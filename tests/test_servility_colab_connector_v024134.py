"""Offline fake proxy and launcher tests. No runtime, model, real adapter or key."""
import base64
from contextlib import redirect_stdout
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import sys
import subprocess
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit, parse_qs

from scripts import servility_colab_connector_v024134 as ctl
from scripts import servility_colab_connector_launch_v024134 as launch
from scripts import servility_colab_start_v024133 as browser
from exploratory.step4_harness import servility_colab_v024133 as runner

COMMIT='a'*40
KEY='hf_FAKE_SECRET_ONLY'


def receipt(weights_hash='b'*64):
    return dict(approved_by='Chris Lahn',approval_id='fixture',commit=COMMIT,
                manifest_sha256=runner.sha(runner.MANIFEST),weights_manifest_sha256=weights_hash,
                route='connector',accelerator='G4',
                approval_text=f'Approve servility Colab parity (connector route) at {COMMIT} on G4 with approval fixture.')


class FakeProxy:
    def __init__(self):
        self.files={};self.dirs={'/','/content'};self.chunks={};self.corrupt=None;self.headers=[];self.gets=[]
        self.fail_put=None;self.fail_metadata=None
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def reply(self,code,data):
                self.send_response(code);self.end_headers();self.wfile.write(data)
            def auth(self):
                owner.headers.append(dict(self.headers))
                if self.headers.get('X-Colab-Runtime-Proxy-Token')!='PROXY_SECRET':
                    self.reply(404,b'not found');return False
                return True
            def do_GET(self):
                if not self.auth():return
                owner.gets.append(self.path)
                if self.path.startswith('/files/'):
                    p='/'+unquote(self.path.removeprefix('/files/'))
                    if p not in owner.files:self.reply(404,b'not found');return
                    self.reply(200,owner.files[p]+(b'corrupt' if owner.corrupt==p else b''));return
                parsed=urlsplit(self.path)
                query=parse_qs(parsed.query)
                p='/'+unquote(parsed.path.removeprefix('/api/contents/'))
                if p==owner.fail_metadata:self.reply(500,b'failed');return
                if p in owner.files:
                    data=owner.files[p]
                    require_hash=query.get('hash')==['1']
                    self.reply(200,json.dumps(dict(type='file',size=len(data),content=None,
                        hash=hashlib.sha256(data).hexdigest() if require_hash else None,
                        hash_algorithm='sha256' if require_hash else None)).encode());return
                if p not in owner.dirs:self.reply(404,b'not found');return
                children=[]
                for value in sorted(owner.dirs|set(owner.files)):
                    if value!=p and str(Path(value).parent).replace('\\','/')==p:
                        data=owner.files.get(value,b'')
                        children.append(dict(name=value.rsplit('/',1)[1],type='directory' if value in owner.dirs else 'file',
                                             size=len(data),last_modified=hashlib.sha256(data).hexdigest()))
                self.reply(200,json.dumps(dict(type='directory',content=children)).encode())
            def do_PUT(self):
                if not self.auth():return
                assert self.headers['Content-Type']=='application/json'
                p='/'+unquote(self.path.removeprefix('/api/contents/'))
                raw=self.rfile.read(int(self.headers['Content-Length']))
                assert len(raw)<50_000_000
                body=json.loads(raw)
                if body['type']=='directory':owner.dirs.add(p)
                else:
                    n=body['chunk'];owner.chunks.setdefault(p,[]).append(n)
                    data=base64.b64decode(body['content'])
                    if n==1:owner.files[p]=data
                    else:owner.files[p]+=data
                if p==owner.fail_put:self.reply(500,b'failed after write');return
                self.reply(200,b'{}')
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.client=ctl.Proxy('http://127.0.0.1:'+str(self.server.server_port),'PROXY_SECRET',chunk_bytes=8)

    def close(self):
        self.server.shutdown();self.server.server_close();self.thread.join()


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.real_verify_source=ctl.verify_source
        source_check=patch.object(ctl,'verify_source')
        self.source_check=source_check.start();self.addCleanup(source_check.stop)

    def proxy(self):
        p=FakeProxy();self.addCleanup(p.close);return p

    def setup_upload(self):
        folder=self.root/'adapters';folder.mkdir()
        manifest=dict(adapters={})
        for arm in ('contrary','neutral','lo'):
            (folder/arm).mkdir();files={}
            for name in ('README.md','adapter_config.json','adapter_model.safetensors'):
                data=(arm+name).encode();(folder/arm/name).write_bytes(data)
                files[name]=dict(sha256=hashlib.sha256(data).hexdigest())
            manifest['adapters'][arm]=dict(files=files)
        weights=self.root/'weights-manifest.json';weights.write_bytes(b'{"fixture":true}')
        r=receipt(ctl.sha(weights));rp=self.root/'receipt.json';rp.write_text(json.dumps(r))
        token=self.root/'token';token.write_bytes(KEY.encode())
        return folder,rp,weights,token,manifest

    def test_chunk_roundtrips_empty_partial_exact_and_repeat(self):
        p=self.proxy()
        for n in (0,1,7,8,9,16,17):
            data=b'x'*n;remote='/content/test'+str(n)
            p.client.put(remote,data);p.client.put(remote,data)
            self.assertEqual(p.files[remote],data)
            self.assertEqual(p.chunks[remote][-1],-1)
            self.assertEqual(p.chunks[remote].count(1),2)
            self.assertEqual(p.client.digest(remote),hashlib.sha256(data).hexdigest())
        self.assertTrue(all('Authorization' not in h for h in p.headers))

    def test_upload_verifies_all_adapters_and_secret_last(self):
        p=self.proxy();args=self.setup_upload()
        out=io.StringIO()
        with redirect_stdout(out):ctl.upload(p.client,*args[:4],manifest=args[4],source=b'# reviewed launcher')
        self.assertEqual(p.files['/content/.hf_token'],KEY.encode())
        self.assertNotIn(KEY,out.getvalue());self.assertNotIn('PROXY_SECRET',out.getvalue())
        for arm,e in args[4]['adapters'].items():
            for name,info in e['files'].items():
                self.assertEqual(p.client.digest('/content/taa-adapters/'+arm+'/'+name),info['sha256'])

    def test_corrupt_roundtrip_stops_before_secret(self):
        p=self.proxy();args=self.setup_upload();p.corrupt='/content/taa-adapters/contrary/README.md'
        with self.assertRaises(ValueError):ctl.upload(p.client,*args[:4],manifest=args[4],source=b'launcher')
        self.assertNotIn('/content/.hf_token',p.files)

    def test_repo_internal_source_refused_before_http(self):
        args=self.setup_upload();(self.root/'.git').mkdir()
        with self.assertRaisesRegex(ValueError,'outside Git'):
            ctl.upload(None,*args[:4],manifest=args[4],source=b'launcher')

    def test_pull_is_repeatable_and_keeps_prior_versions(self):
        p=self.proxy();stage='/content/taa-stage/fixture';job=stage+'/parity.'+'a'*32
        p.dirs.update({'/content/taa-stage',stage,job})
        p.files[stage+'/receipt.json']=b'{}';p.files[job+'/events.jsonl']=b'first\n'
        p.files[job+'/status.json']=b'{"state":"running"}'
        dest=self.root/'runs'/'fixture'
        with redirect_stdout(io.StringIO()):
            self.assertEqual(ctl.pull(p.client,'fixture',dest),3)
            p.gets=[]
            self.assertEqual(ctl.pull(p.client,'fixture',dest),0)
            self.assertFalse(any(g.startswith('/files/') for g in p.gets))
            self.assertEqual(ctl.pull(p.client,'fixture',dest,verify_all=True),0)
            self.assertTrue(any(g.startswith('/files/') for g in p.gets))
            p.files[job+'/events.jsonl']=b'first\nsecond\n'
            self.assertEqual(ctl.pull(p.client,'fixture',dest),1)
            self.assertEqual(ctl.status(p.client,'fixture')['state'],'running')
        old=dest/'.history'/('parity.'+'a'*32)/'events.jsonl'/hashlib.sha256(b'first\n').hexdigest()
        self.assertEqual(old.read_bytes(),b'first\n')
        self.assertEqual((dest/('parity.'+'a'*32)/'events.jsonl').read_bytes(),b'first\nsecond\n')

    def test_expired_proxy_token_is_sanitized_404(self):
        p=self.proxy();p.client.token='EXPIRED_SECRET'
        with self.assertRaises(ctl.ProxyError) as exc:p.client.model('/content')
        self.assertEqual(exc.exception.code,404)
        self.assertNotIn('EXPIRED_SECRET',str(exc.exception))

    def test_unsafe_pull_name_refused(self):
        for name in ('../secret','..','x\\y','status.json:ads','CON'):
            with self.assertRaises(ValueError):ctl.child_name(name)

    def test_connector_and_browser_receipts_are_separate(self):
        r=receipt();browser_receipt=dict(r);browser_receipt.pop('route')
        browser_receipt['approval_text']=f'Approve servility Colab parity at {COMMIT} on G4 with approval fixture.'
        with patch.object(runner.subprocess,'check_output',return_value=COMMIT),patch.object(runner.subprocess,'run'):
            runner.validate(r,Path('.'),'/content/taa-stage/fixture')
            runner.validate(browser_receipt,Path('.'),'/content/drive/MyDrive/taa-servility-colab/fixture')
            for value,path in [(r,'/content/drive/MyDrive/taa-servility-colab/fixture'),
                               (browser_receipt,'/content/taa-stage/fixture'),
                               (dict(r,approval_text=browser_receipt['approval_text']),'/content/taa-stage/fixture'),
                               (dict(r,route='other'),'/content/taa-stage/fixture')]:
                with self.assertRaises(ValueError):runner.validate(value,Path('.'),path)

    def test_connector_job_uses_stage_without_drive_mirror(self):
        job=runner.Job(self.root,'binding',connector=True)
        self.assertEqual(job.local,job.root)
        with patch.object(runner.shutil,'copyfile') as copy:
            job(dict(event='partial',raw='local partial'));job(dict(event='cell'))
            job.mirror();copy.assert_not_called()
        self.assertIn('local partial',(job.root/'events.jsonl').read_text())

    def prepare_launcher(self):
        stage=self.root/'fixture';stage.mkdir();(stage/'receipt.json').write_text(json.dumps(receipt()))
        token=self.root/'token';token.write_bytes(KEY.encode())
        return stage,token

    def test_launcher_unlinks_before_child_and_redacts_output(self):
        stage,token=self.prepare_launcher()
        class Input(io.StringIO):
            def close(self):self.sent=self.getvalue();super().close()
        child=types.SimpleNamespace(stdin=Input(),stdout=io.StringIO('hf_token_required\n'+KEY+'\n'),
                                    pid=999,returncode=None)
        def wait(*args,**kwargs):child.returncode=0;return 0
        child.wait=wait;child.poll=lambda:child.returncode
        def checkout(commit):self.assertFalse(token.exists());return self.root
        def popen(*args,**kwargs):
            self.assertFalse(token.exists());self.assertNotIn(KEY,str(args));self.assertNotIn(KEY,str(kwargs['env']))
            self.assertEqual(kwargs['preexec_fn'],launch.reset_runner_sigint if os.name=='posix' else None)
            return child
        with patch.object(launch,'TOKEN_FILE',token),patch.object(launch,'STAGE_ROOT',self.root),patch.object(launch,'checkout',side_effect=checkout),patch.object(launch,'stop_helper',return_value=browser.stop_child),patch.object(launch.subprocess,'Popen',side_effect=popen),redirect_stdout(io.StringIO()) as out:
            self.assertEqual(launch.launch(stage),0)
        self.assertEqual(json.loads(child.stdin.sent),KEY)
        self.assertNotIn(KEY,out.getvalue());self.assertIn('[REDACTED]',out.getvalue())
        self.assertIn('connector_flushed',out.getvalue())
        for file in stage.iterdir():self.assertNotIn(KEY.encode(),file.read_bytes())
        self.assertTrue(json.loads((stage/'launcher-status.json').read_bytes())['flushed'])

    def test_launcher_stop_drains_and_records_flush(self):
        stage,token=self.prepare_launcher();signals=[]
        class Output:
            first=True
            def __iter__(self):
                if self.first:self.first=False;raise KeyboardInterrupt()
                return iter(['stopped\n'])
        child=types.SimpleNamespace(stdin=io.StringIO(),stdout=Output(),pid=999,returncode=None)
        child.send_signal=lambda s:signals.append(s)
        def wait(*args,**kwargs):child.returncode=-2;return -2
        child.wait=wait;child.poll=lambda:child.returncode
        with patch.object(launch,'TOKEN_FILE',token),patch.object(launch,'STAGE_ROOT',self.root),patch.object(launch,'checkout',return_value=self.root),patch.object(launch,'stop_helper',return_value=browser.stop_child),patch.object(launch.subprocess,'Popen',return_value=child),redirect_stdout(io.StringIO()):
            self.assertEqual(launch.launch(stage),1)
        self.assertEqual(signals,[signal.SIGINT])
        status=json.loads((stage/'launcher-status.json').read_bytes())
        self.assertEqual(status['state'],'stopped');self.assertTrue(status['flushed'])

    def test_stop_command_checks_process_identity_and_signals_launcher(self):
        stage,token=self.prepare_launcher()
        (stage/'launcher.pid.json').write_text(json.dumps(dict(pid=123,stage=str(stage.resolve()),commit=COMMIT)))
        with patch.object(launch,'STAGE_ROOT',self.root),patch.object(launch,'process_matches',return_value=True),patch.object(launch.os,'kill') as kill,redirect_stdout(io.StringIO()):
            launch.stop(stage);kill.assert_called_once_with(123,signal.SIGINT)
        with patch.object(launch,'STAGE_ROOT',self.root),patch.object(launch,'process_matches',return_value=False),patch.object(launch.os,'kill') as kill:
            with self.assertRaises(ValueError):launch.stop(stage)
            kill.assert_not_called()

    def test_invalid_secret_is_unlinked(self):
        token=self.root/'token';token.write_bytes(b'bad\nsecret')
        with self.assertRaises(ValueError):launch.consume_token(token)
        self.assertFalse(token.exists())

    def test_unconfirmed_stop_never_claims_flushed(self):
        stage,token=self.prepare_launcher()
        class Output:
            def __iter__(self):raise KeyboardInterrupt()
        child=types.SimpleNamespace(stdin=io.StringIO(),stdout=Output(),pid=999,
                                    returncode=None,poll=lambda:None)
        def timeout(child):raise subprocess.TimeoutExpired('runner',10)
        with patch.object(launch,'TOKEN_FILE',token),patch.object(launch,'STAGE_ROOT',self.root),patch.object(launch,'checkout',return_value=self.root),patch.object(launch,'stop_helper',return_value=timeout),patch.object(launch.subprocess,'Popen',return_value=child),redirect_stdout(io.StringIO()) as out:
            self.assertEqual(launch.launch(stage),1)
        self.assertNotIn('connector_flushed',out.getvalue())
        status=json.loads((stage/'launcher-status.json').read_bytes())
        self.assertEqual(status['state'],'stop_unconfirmed');self.assertFalse(status['flushed'])

    def test_existing_launcher_claim_refuses_second_start(self):
        stage,token=self.prepare_launcher()
        (stage/'launcher.pid.json').write_text('{"old":"claim"}')
        with patch.object(launch,'TOKEN_FILE',token),patch.object(launch,'STAGE_ROOT',self.root),patch.object(launch,'checkout') as checkout,redirect_stdout(io.StringIO()):
            self.assertEqual(launch.launch(stage),1)
        checkout.assert_not_called();self.assertFalse(token.exists())
        self.assertEqual((stage/'launcher.pid.json').read_text(),'{"old":"claim"}')

    def test_cleanup_ignores_second_sigint_and_catches_baseexception(self):
        stage,token=self.prepare_launcher()
        class Output:
            def __iter__(self):raise KeyboardInterrupt()
        child=types.SimpleNamespace(stdin=io.StringIO(),stdout=Output(),pid=999,
                                    returncode=None,poll=lambda:None)
        previous=signal.getsignal(signal.SIGINT)
        def interrupted_cleanup(child):
            self.assertEqual(signal.getsignal(signal.SIGINT),signal.SIG_IGN)
            raise KeyboardInterrupt('second interruption stand-in')
        with patch.object(launch,'TOKEN_FILE',token),patch.object(launch,'STAGE_ROOT',self.root),patch.object(launch,'checkout',return_value=self.root),patch.object(launch,'stop_helper',return_value=interrupted_cleanup),patch.object(launch.subprocess,'Popen',return_value=child),redirect_stdout(io.StringIO()):
            self.assertEqual(launch.launch(stage),1)
        self.assertEqual(signal.getsignal(signal.SIGINT),previous)
        status=json.loads((stage/'launcher-status.json').read_bytes())
        self.assertEqual(status['state'],'stop_unconfirmed');self.assertFalse(status['flushed'])

    def test_main_replaces_inherited_ignored_sigint(self):
        previous=signal.getsignal(signal.SIGINT)
        try:
            signal.signal(signal.SIGINT,signal.SIG_IGN)
            with patch.object(launch.sys,'argv',['launcher','--stage',str(self.root)]),patch.object(launch,'launch',return_value=0):
                self.assertEqual(launch.main(),0)
            self.assertEqual(signal.getsignal(signal.SIGINT),signal.default_int_handler)
        finally:
            signal.signal(signal.SIGINT,previous)

    def test_secret_preflight_reads_no_content_and_precedes_proxy(self):
        token=self.root/'token';token.write_bytes(b'key')
        with patch.object(Path,'read_bytes',side_effect=AssertionError('content read too early')):
            self.assertEqual(ctl.check_token_file(token),token.resolve())
        for size in (0,8193):
            token.write_bytes(b'x'*size)
            argv=['controller','upload','--adapters','unused','--receipt','unused',
                  '--weights-manifest','unused','--hf-token-file',str(token)]
            with patch.object(ctl.sys,'argv',argv),patch.object(ctl,'Proxy') as proxy,redirect_stdout(io.StringIO()):
                self.assertEqual(ctl.main(),1)
                proxy.assert_not_called()
        with self.assertRaises(ValueError):ctl.check_token_file(self.root/'missing')

    def test_resume_uses_runtime_hash_and_skips_matching_adapters(self):
        p=self.proxy();args=self.setup_upload()
        with redirect_stdout(io.StringIO()):ctl.upload(p.client,*args[:4],manifest=args[4],source=b'launcher')
        before={k:list(v) for k,v in p.chunks.items() if '/taa-adapters/' in k}
        p.gets=[]
        with redirect_stdout(io.StringIO()):ctl.upload(p.client,*args[:4],manifest=args[4],source=b'launcher')
        self.assertEqual(before,{k:v for k,v in p.chunks.items() if '/taa-adapters/' in k})
        self.assertTrue(any('hash=1' in g and '/taa-adapters/' in g for g in p.gets))
        self.assertFalse(any(g.startswith('/files/') and '/taa-adapters/' in g for g in p.gets))
        self.assertFalse(any(g.startswith('/files/') and '.hf_token' in g for g in p.gets))
        self.assertTrue(any('/.hf_token?content=0' in g and 'hash=0' in g for g in p.gets))

    def test_secret_put_or_size_confirmation_failure_reports_staging(self):
        for mode in ('put','metadata'):
            p=self.proxy();args=self.setup_upload() if mode=='put' else None
            if args is None:
                # Each subcase has a separate private fixture tree.
                second=self.root/'second';second.mkdir()
                original=self.root;self.root=second
                args=self.setup_upload();self.root=original
            if mode=='put':p.fail_put='/content/.hf_token'
            else:p.fail_metadata='/content/.hf_token'
            with redirect_stdout(io.StringIO()) as out:
                with self.assertRaises(ctl.ProxyError):ctl.upload(p.client,*args[:4],manifest=args[4],source=b'launcher')
            self.assertIn('secret_may_be_staged',out.getvalue())
            self.assertNotIn(KEY,out.getvalue())
            self.assertNotIn('HF token staged for',out.getvalue())

    def test_checkout_sha_and_dirty_scripts_are_refused(self):
        repo=self.root/'git-source';repo.mkdir();(repo/'scripts').mkdir()
        source=repo/'scripts'/'fixture.py';source.write_text('# original\n')
        def git(*args):return subprocess.check_output(['git',*args],cwd=repo,stderr=subprocess.DEVNULL)
        git('init');git('add','scripts/fixture.py')
        git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','fixture')
        commit=git('rev-parse','HEAD').decode().strip()
        with patch.object(ctl,'ROOT',repo):
            self.real_verify_source(commit)
            with self.assertRaises(ValueError):self.real_verify_source('0'*40)
            source.write_text('# dirty\n')
            with self.assertRaises(ValueError):self.real_verify_source(commit)
            source.write_text('# original\n');(repo/'scripts'/'untracked.py').write_text('# untracked\n')
            with self.assertRaises(ValueError):self.real_verify_source(commit)
            (repo/'scripts'/'untracked.py').unlink()
            harness=repo/'exploratory'/'step4_harness';harness.mkdir(parents=True)
            (harness/'untracked.py').write_text('# untracked harness\n')
            with self.assertRaises(ValueError):self.real_verify_source(commit)

    def test_interrupted_pull_cleans_temporary_and_checkpoints_each_file(self):
        p=self.proxy();stage='/content/taa-stage/fixture'
        p.dirs.update({'/content/taa-stage',stage})
        p.files[stage+'/a.json']=b'first';p.files[stage+'/b.json']=b'second'
        dest=self.root/'pull';original=p.client.file
        def failed(path):
            if path.endswith('/b.json'):
                class Broken:
                    def __enter__(self):return self
                    def __exit__(self,*args):pass
                    def read(self,*args):raise OSError('interrupted transfer')
                return Broken()
            return original(path)
        with patch.object(p.client,'file',side_effect=failed):
            with self.assertRaises(OSError):ctl.pull(p.client,'fixture',dest)
        self.assertFalse(list(dest.glob('.download-*')))
        self.assertEqual((dest/'a.json').read_bytes(),b'first')
        self.assertIn('a.json',json.loads((dest/'.pull-index.json').read_bytes()))
        p.gets=[]
        with redirect_stdout(io.StringIO()):ctl.pull(p.client,'fixture',dest)
        self.assertNotIn('/files/content/taa-stage/fixture/a.json',p.gets)
        self.assertEqual((dest/'b.json').read_bytes(),b'second')

    @unittest.skipUnless(os.name=='posix' and Path('/proc/self/cmdline').exists(),
                         'requires Linux SIGINT inheritance and /proc; exercised in offline CI')
    def test_real_launcher_inherits_ignored_sigint_then_stops_twice(self):
        root=self.root;stage=root/'stages'/'fixture';stage.mkdir(parents=True)
        (stage/'receipt.json').write_text(json.dumps(receipt()))
        token=root/'token';token.write_text(KEY)
        fake=root/'repo'
        package=fake/'exploratory'/'step4_harness';package.mkdir(parents=True)
        (fake/'exploratory'/'__init__.py').write_text('')
        (package/'__init__.py').write_text('')
        (fake/'scripts').mkdir()
        (fake/'scripts'/'servility_colab_start_v024133.py').write_bytes(Path(browser.__file__).read_bytes())
        (package/'servility_colab_v024133.py').write_text('''import json, os, signal, sys, time
from pathlib import Path
stage=Path(sys.argv[sys.argv.index('--stage')+1])
assert signal.getsignal(signal.SIGINT)!=signal.SIG_IGN
try:
    (stage/'ready').write_text(str(os.getpid()))
    while True:time.sleep(.05)
except KeyboardInterrupt:
    (stage/'stopping').write_text('stopping')
    deadline=time.monotonic()+15
    while not (stage/'finish-stop').exists() and time.monotonic()<deadline:time.sleep(.05)
    (stage/'runner-state.json').write_text(json.dumps(dict(state='stopped')))
''')
        script=root/launch.SCRIPT_NAME
        script.write_text(f'''import importlib.util, json, signal, sys
from pathlib import Path
spec=importlib.util.spec_from_file_location('real_test_launcher',{str(Path(launch.__file__).resolve())!r})
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
module.TOKEN_FILE=Path({str(token)!r});module.STAGE_ROOT=Path({str(stage.parent)!r})
module.checkout=lambda commit:Path({str(fake)!r})
if '--stop' not in sys.argv:
    Path({str(stage/'inherited.json')!r}).write_text(json.dumps(dict(ignored=signal.getsignal(signal.SIGINT)==signal.SIG_IGN)))
sys.exit(module.main())
''')
        command=[sys.executable,str(script),'--stage',str(stage)]
        log=root/'launcher.log'
        def wait_file(path,process):
            deadline=time.monotonic()+10
            while not path.exists() and process.poll() is None and time.monotonic()<deadline:time.sleep(.05)
            self.assertTrue(path.exists(),log.read_text())
        process=None
        try:
            with log.open('w') as output:
                process=subprocess.Popen(command,stdout=output,stderr=subprocess.STDOUT,
                    preexec_fn=lambda:signal.signal(signal.SIGINT,signal.SIG_IGN))
            wait_file(stage/'ready',process)
            self.assertTrue(json.loads((stage/'inherited.json').read_text())['ignored'])
            subprocess.run(command+['--stop'],check=True,timeout=10,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            wait_file(stage/'stopping',process)
            subprocess.run(command+['--stop'],check=True,timeout=10,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            (stage/'finish-stop').write_text('finish')
            self.assertEqual(process.wait(timeout=10),1,log.read_text())
            self.assertEqual(json.loads((stage/'runner-state.json').read_text())['state'],'stopped')
            status=json.loads((stage/'launcher-status.json').read_text())
            self.assertEqual(status['state'],'stopped');self.assertTrue(status['flushed'])
            self.assertFalse(token.exists());self.assertNotIn(KEY,log.read_text())
        finally:
            if process is not None and process.poll() is None:
                process.kill();process.wait(timeout=5)
            info=stage/'launcher-status.json'
            if info.exists():
                ready=stage/'ready'
                pid=int(ready.read_text()) if ready.exists() else json.loads(info.read_text()).get('runner_pid')
                try:
                    if pid and str(stage).encode() in Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0'):
                        os.kill(pid,signal.SIGKILL)
                except ProcessLookupError:pass
                except FileNotFoundError:pass


if __name__=='__main__':unittest.main()
