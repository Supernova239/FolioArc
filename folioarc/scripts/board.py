"""Local launcher using the verified viewer. Runtime files never go into the paper."""
import os, sys, time, threading, subprocess, webbrowser, traceback
from urllib.request import build_opener, ProxyHandler
from datetime import datetime
from projection import HOME, SKILL, BASELINE, PROJECT, put, store, read, sha, sig, render, Path, json, uuid
sys.path.insert(0,str(SKILL/'scripts'))
os.environ['NO_PROXY']=os.environ['no_proxy']='127.0.0.1,localhost'
client=build_opener(ProxyHandler({}))
from bound import STATE
RUN=STATE/'sessions'
PAPER='Review_current_zh.md'
def stamp():
    return datetime.now().isoformat(timespec='seconds')
def project(folder):
    return folder/'Review'
def pair(folder):
    return 'Review_previous_zh.md' if folder.name=='baseline' else 'Review_before_zh.md'
def update(folder,src):
    root=project(folder)
    paper,images,meta=render(src, True)
    watched=[src/k for k in meta['inputs']]+list(images.values())
    a=sig(watched)
    (root/'figures').mkdir(parents=True,exist_ok=True)
    meta['images']={}
    for name,p in images.items():
        b=p.read_bytes()
        if not b.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('PNG not ready: '+name)
        meta['images'][name]=sha(b)
        put(root/'figures'/name,b)
    if a!=sig(watched) or any(sha((src/k).read_bytes())!=v for k,v in meta['inputs'].items()):
        raise ValueError('Files changed during read. Waiting for a stable save.')
    put(root/PAPER,paper)
    store(folder/'source-map.json',meta)
    store(folder/'sync.json',dict(ok=True,synced=stamp(),sha256=sha(paper)))
    return watched,a
def initialize(folder,base):
    folder.mkdir(exist_ok=True,parents=True)
    path=project(folder)/pair(folder)
    if not path.exists():
        paper,_,meta=render(base)
        meta['captured']=stamp()
        store(folder/'baseline.json',meta)
        put(path,paper)
    if sha(path.read_bytes())!=json.loads(read(folder/'baseline.json'))['projection_sha256']:
        raise ValueError('Baseline changed. Check baseline.json.')
def serve(folder,src=PROJECT):
    import scan_project as scan, live_server
    lock=(folder/'service.lock').open('a+b')
    lock.seek(0)
    try: __import__("platform_io").lock_file(lock)
    except OSError: return
    watch,prev=update(folder,src)
    root=project(folder)
    def analyze(path,skip_image_embed=False):
        return scan.analyze_project(path,manuscript_override=PAPER,baseline_override=pair(folder),
                                    fig_dir_override='figures',skip_image_embed=skip_image_embed)
    state=live_server.LiveWorkbenchState(root=root,inbox_path=folder/'inbox.json',
        skip_dirs=scan.SKIP_DIRS,analyze_fn=analyze,payload_fn=scan.build_workbench_payload,
        template_path=SKILL/'templates'/'workbench.html',diff_fn=scan.compute_arbitrary_diff_payload)
    state.asset_fn=scan.render_asset_bytes
    state.get_snapshot(force=True)
    server=live_server.create_live_server(state,0)
    url=f'http://127.0.0.1:{server.server_port}/'
    token=uuid.uuid4().hex
    threading.Thread(target=server.serve_forever,daemon=True).start()
    info=dict(url=url,pid=os.getpid(),started=stamp(),token=token,root=str(root),inbox=str(folder/'inbox.json'))
    store(folder/'live.json',info)
    stop=folder/'stop.request'
    try:
        while not (stop.exists() and read(stop).strip()==token):
            time.sleep(.75)
            try:
                now=sig(watch)
                if now!=prev:
                    time.sleep(.25)
                    if sig(watch)!=now: continue
                    watch,prev=update(folder,src)
            except Exception as e:
                prev=None
                store(folder/'sync.json',dict(ok=False,at=stamp(),error=str(e)))
                time.sleep(1.5)
    finally:
        server.shutdown()
        server.server_close()
        store(folder/'live.json',{**info,'closed':stamp()})
        lock.close()
def session(folder):
    try:
        d=json.loads(read(folder/'live.json'))
        if 'closed' in d: return None
        import re
        if not re.fullmatch(r'http://127\.0\.0\.1:\d{1,5}/',d['url']): return None
        with client.open(d['url']+'api/state',timeout=4) as response: data=json.load(response)
        if Path(data['live']['inbox_path']).resolve()!=(folder/'inbox.json').resolve(): return None
        if not any(Path(x['abs_path']).resolve()==project(folder)/PAPER for x in data['active_files']): return None
        return d
    except (KeyError,ValueError,OSError,TypeError): return None
def launch(folder):
    d=session(folder)
    if d: return d
    with (folder/'server.log').open('ab') as log:
        args=[sys.executable,'-B','-X','utf8','-u',str(HOME/'board.py'),'serve',folder.name]
        proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=log,stderr=log,cwd=HOME,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    for i in range(110):
        time.sleep(.2)
        d=session(folder)
        if d: return d
        if proc.poll() not in [None,0]: break
    raise RuntimeError('Cannot start review. Check '+str(folder/'server.log'))
def folder_for(name):
    if name=='history': name='baseline'
    if name=='last': name=read(RUN/'last.txt').strip()
    import re
    if not re.fullmatch(r'(baseline|round-\d{8}-\d{6}-\d{6})',name): raise ValueError('Invalid review folder')
    return RUN/name
def main():
    args=sys.argv[1:]
    cmd=args.pop(0) if args else 'history'
    if cmd=='serve': return serve(folder_for(args[0]))
    if cmd=='stop':
        stops=[]
        for p in RUN.glob('*/live.json'):
            d=json.loads(read(p))
            if 'closed' not in d:
                put(p.parent/'stop.request',d['token'])
                stops.append(p)
        deadline=time.monotonic()+9
        while stops and time.monotonic()<deadline:
            time.sleep(.2)
            stops=[p for p in stops if 'closed' not in json.loads(read(p))]
        print('Stopped. No other processes were targeted.' if not stops else 'Close not confirmed: '+str(stops))
        return int(bool(stops))
    if cmd=='comments':
        import read_comments
        folder=folder_for(args.pop(0))
        d=session(folder)
        if not d: raise ValueError('Open the matching session first.')
        if '--check' not in args and '--latest' not in args and not ('--revision' in args and '--comment-id' in args):
            raise ValueError('Specify approved --revision N --comment-id ID, or --latest N.')
        sys.argv=[sys.argv[0],*args]
        return read_comments.main((d['url'],project(folder),folder/'inbox.json'))
    if cmd=='new':
        folder=RUN/datetime.now().strftime('round-%Y%m%d-%H%M%S-%f')
        initialize(folder,PROJECT)
    else:
        if cmd=='last' and not (RUN/'last.txt').is_file(): raise ValueError('Start a new round with 02 first.')
        folder=folder_for(cmd)
        if folder.name=='baseline': initialize(folder,BASELINE)
        elif not (folder/'baseline.json').is_file(): raise FileNotFoundError('Round missing')
    d=launch(folder)
    if cmd=='new': put(RUN/'last.txt',folder.name)
    print(folder.name,d['url'],'INBOX_PATH='+d['inbox'],flush=True)
    if '--no-open' not in args: webbrowser.open(d['url'])
if __name__=='__main__':
    try: sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
