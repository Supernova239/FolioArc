"""Single-use prestarted clients. Each prepared slot is an isolated Windows job."""
import json,os,queue,sys,shutil,subprocess,tempfile,threading,time
from pathlib import Path
if os.name=='nt':import windows_io as w
import feed,client_setup as setup,providers
from ctypes import byref,sizeof
from ctypes.wintypes import HANDLE
lock=threading.RLock()
pool={}
wanted={}
expires=0
TTL=600
def key(r):return (r['provider'],r['slug'],r['effort'])
def identity(profile):
    k='codex' if profile['provider']=='Codex' else 'agy'
    p=setup.client(k)
    return str(p),setup.stamp(p.stat()),setup.record(k).get('sha512')
class Slot:
    def __init__(self,r,schema):
        self.profile=r;self.schema=schema;self.ready=False;self.lock=threading.RLock()
        self.done=False;self.job=None;self.proc=None;self.listener=None
        self.folder=Path(tempfile.mkdtemp(prefix='review-warm-'))
        try:
            self.signature=identity(r)
            (self.folder/'schema.json').write_text(json.dumps(schema,ensure_ascii=False),'utf8')
            args,_=providers.command(r,self.folder,'')
            self.codex=r['provider']=='Codex'
            if self.codex:args=feed.rpc_args(args[0])
            # Never start a client before the gate belongs to our own kill-on-close job.
            gate="import os,sys,subprocess;sys.exit(subprocess.call(sys.argv[1:]) if os.read(0,1)==b'!' else 1)"
            self.job=j=w.create(None,None)
            if not j:raise OSError('job')
            spec=w.Limits();spec.basic.flags=0x2000
            if not w.limits(j,9,byref(spec),sizeof(spec)):raise OSError('job limits')
            with w._lock:
                if w._stopping:raise ValueError('看板关闭中')
                self.proc=p=subprocess.Popen([sys.executable,'-I','-B','-c',gate,*args],cwd=self.folder,
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                if not w.assign(j,HANDLE(int(p._handle))):
                    p.kill();p.wait();raise OSError('job assignment')
                w._live[j]=p
            self.events=queue.Queue(maxsize=20000)
            def pump():
                try:
                    for line in p.stdout:
                        if self.done:return
                        if not self.codex and not line.lstrip().startswith(b'{'):continue
                        self.events.put_nowait(line)
                except (OSError,ValueError,queue.Full):pass
                finally:
                    try:self.events.put_nowait(None)
                    except queue.Full:pass
            threading.Thread(target=pump,daemon=True).start()
            p.stdin.write(b'!');p.stdin.flush()
            if self.codex:
                self.send('initialize',dict(clientInfo=dict(name='review_desk',title='Review Desk',version='2.3.0'),capabilities=dict(experimentalApi=False)),1)
                self.wait_for(1,time.monotonic()+15,None)
                self.send('initialized')
            else:
                # No model turn or automatic consent. Wait for the stream-json client to start.
                time.sleep(.65)
            if p.poll() is not None or identity(r)!=self.signature:raise ValueError('客户端尚未就绪')
            self.ready=True
        except BaseException:
            self.close();raise
    def send(self,m,params=None,seq=None):
        e={'method':m}
        if params is not None:e['params']=params
        if seq is not None:e['id']=seq
        self.proc.stdin.write((json.dumps(e)+'\n').encode());self.proc.stdin.flush()
    def next(self,end,stop):
        while time.monotonic()<end:
            if stop and stop.is_set():raise ValueError('已停止')
            try:raw=self.events.get(timeout=.1)
            except queue.Empty:continue
            if not raw:raise ValueError('预热客户端已退出，未重复发送')
            msg=json.loads(raw)
            if self.codex and (msg.get('error') or ('method' in msg and 'id' in msg)):
                raise ValueError('客户端拒绝请求或要求额外权限，已停止')
            return msg,raw
        raise subprocess.TimeoutExpired('agent',0)
    def wait_for(self,num,end,stop):
        while True:
            msg,_=self.next(end,stop)
            if msg.get('id')==num:return msg['result']
    def run(self,prompt,timeout,callback):
        # A full input pipe can block before the first response or cancellation check.
        finished=threading.Event();stop=getattr(w.local_task,'stop',None)
        limit=time.monotonic()+timeout
        def guard():
            while not finished.wait(.05):
                if time.monotonic()>=limit or (stop and stop.is_set()):
                    with w._lock:
                        if w._live.get(self.job) is self.proc:w.terminate(self.job,1)
                    return
        threading.Thread(target=guard,daemon=True).start()
        try:
            try:return self._run(prompt,timeout,callback)
            except (OSError,ValueError,subprocess.TimeoutExpired):
                if stop and stop.is_set():raise ValueError('已停止') from None
                if time.monotonic()>=limit:raise subprocess.TimeoutExpired('agent',timeout) from None
                raise
        finally:finished.set()
    def _run(self,prompt,timeout,callback):
        r=self.profile;p=self.proc;end=time.monotonic()+timeout;stop=getattr(w.local_task,'stop',None)
        notify=feed.Stream(r['provider'],callback).line if callback else None
        if stop and stop.is_set():raise ValueError('已停止')
        if not self.codex:
            s=json.dumps(dict(event='user',message=dict(content=prompt)),ensure_ascii=False)
            p.stdin.write((s+'\n').encode());p.stdin.close()
            while True:
                e,raw=self.next(end,stop)
                if notify:notify(raw)
                if e.get('event')=='result':return providers.response(r,self.folder,subprocess.CompletedProcess([],0,raw,b''))
        self.send('thread/start',dict(cwd=str(self.folder),approvalPolicy='never',sandbox='read-only',model=r['slug'],ephemeral=True,config={'mcp_servers':{},'web_search':'disabled'}),2)
        tid=self.wait_for(2,end,stop)['thread']['id']
        params=dict(threadId=tid,input=[dict(type='text',text=prompt,text_elements=[])],outputSchema=self.schema,approvalPolicy='never',sandboxPolicy={'type':'readOnly','networkAccess':False})
        if r['effort']!='default':params['effort']=r['effort']
        if stop and stop.is_set():raise ValueError('已停止')
        self.send('turn/start',params,3)
        turn=None;final=''
        while True:
            e,raw=self.next(end,stop)
            if e.get('id')==3:turn=e['result']['turn']['id']
            m=e.get('method');a=e.get('params',{})
            if a.get('threadId')!=tid or (turn and a.get('turnId',turn)!=turn):continue
            if m=='item/agentMessage/delta' and notify:notify(raw)
            if m=='item/completed' and a.get('item',{}).get('type')=='agentMessage':final=a['item']['text']
            if m=='turn/completed' and turn and a['turn']['id']==turn:
                if a['turn']['status']!='completed' or not final:raise ValueError('返回不完整')
                return json.loads(final)
    def close(self):
        with self.lock:
            if self.done:return
            self.done=True
            if self.job:
                with w._lock:
                    w._live.pop(self.job,None);w.terminate(self.job,1);w.close(self.job)
            if self.proc:
                try:self.proc.wait(timeout=3)
                except subprocess.TimeoutExpired:pass
                for f in (self.proc.stdin,self.proc.stdout):
                    try:f.close()
                    except OSError:pass
            shutil.rmtree(self.folder,ignore_errors=True)
def refill(k,r,schema,deadline):
    try:new=Slot(r,schema)
    except Exception:
        with lock:
            if expires==deadline and k in wanted:wanted[k]='未就绪，沿用普通启动'
        return
    with lock:
        if expires==deadline and time.monotonic()<deadline and k in wanted and k not in pool:
            pool[k]=new;wanted[k]='就绪' if new.codex else '进程待命';return
    new.close()
def later(fn,*args):
    threading.Thread(target=fn,args=args,daemon=True).start()
def disable(when=None):
    global expires
    with lock:
        if when is not None and expires!=when:return
        old=list(pool.values());pool.clear();wanted.clear();expires=0
    for s in old:s.close()
def prepare(rows,schema):
    global expires
    disable()
    with lock:
        expires=end=time.monotonic()+TTL
        for r in rows:
            k=key(r)
            if k in wanted:continue
            if os.name!='nt' or r['provider'] not in ('Antigravity','Codex') or r.get('session'):
                wanted[k]='使用独立进程';continue
            wanted[k]='启动中';later(refill,k,r,schema,end)
        t=threading.Timer(TTL,disable,args=(end,));t.daemon=True;t.start()
    return status()
def status():
    with lock:
        return dict(left=max(0,int(expires-time.monotonic())),rows=[dict(name=' · '.join(k),state=('已退出' if k in pool and pool[k].proc.poll() is not None else v)) for k,v in wanted.items()])
def take(r,schema):
    if not r.get('stream'):return None
    with lock:
        k=key(r);slot=pool.pop(k,None)
        if slot is None:return None
        wanted[k]='补充中';later(refill,k,r,schema,expires)
    try:
        if slot.schema==schema and slot.proc.poll() is None and time.monotonic()<expires and slot.signature==identity(r):
            return slot
    except (OSError,ValueError):pass
    slot.close();return None
