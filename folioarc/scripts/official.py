"""SPV Plus official viewer. Adapt selection only in this process. Never patch the installed skill."""
import sys,os,subprocess,time,threading,webbrowser,re,json
from pathlib import Path
from urllib.request import build_opener,ProxyHandler
from projection import HOME, PROJECT, put, store, read, uuid
from datetime import datetime
from bound import PRIVATE,MAIN,FIG,STATE,VENDOR,TEX
SPV=VENDOR/'scripts'
sys.path.insert(0,str(SPV))
import scan_project as spv, live_server
DIR=STATE/'official'
LIVE=DIR/'live.json'
INBOX=DIR/'inbox.json'
DEFAULT_PORT=int(os.environ.get('SPV_PORT' if PRIVATE else 'SPV_PORT','7972' if PRIVATE else '0'))
FLAGS=['--root',str(PROJECT),'--manuscript',MAIN]+(['--fig-dir',FIG] if FIG else [])
OPENER=build_opener(ProxyHandler({}))
def now(): return datetime.now().isoformat(timespec='seconds')
def verify(d):
    if 'closed' in d or not re.fullmatch(r'http://127\.0\.0\.1:\d{1,5}/',d['url']): return False
    with OPENER.open(d['url']+'api/state',timeout=12) as r: data=json.load(r)
    return ([m['curr_rel'] for m in data['manuscripts']]==[MAIN]
        and [Path(x['abs_path']).resolve() for x in data['active_files']]==[(PROJECT/MAIN).resolve()]
        and Path(data['live']['inbox_path']).resolve()==INBOX.resolve() and data['live']['enabled']
        and (not TEX or data['manuscripts'][0].get('reading_ready')))
def live():
    try:
        d=json.loads(read(LIVE))
        if verify(d): return d
    except (ValueError,KeyError,OSError): pass
def select_only_main():
    # v1.5.1 classifies a TeX preamble as English and adds a Word copy for Chinese.
    original=spv.pick_manuscripts
    def pinned(root,entries,meta,manuscript_override=None,baseline_override=None):
        if root.resolve()!=PROJECT.resolve() or manuscript_override!=MAIN or baseline_override:
            raise ValueError('Unexpected manuscript selection')
        candidates=[e for e in entries if e.rel_path==MAIN and e.abs_path.resolve()==(PROJECT/MAIN).resolve()]
        if len(candidates)!=1: raise ValueError('Missing manuscript')
        active,_,_,_=original(root,candidates,meta,MAIN,None)
        if list(active.values())!=candidates: raise ValueError('Viewer did not activate main.tex')
        e=candidates[0]
        lang='zh' if PRIVATE else e.lang or 'zh'
        e.lang=lang
        return {lang:e},{},{lang:[]},{lang:{'source':'cli-override','rel':MAIN}}
    spv.pick_manuscripts=pinned
def run_server(state,port=0,open_browser=False):
    if state.root!=PROJECT.resolve() or state.inbox_path!=INBOX.resolve(): raise ValueError('Incorrect project or inbox')
    import unlimited_patch
    unlimited_patch.install_backend(live_server)
    if TEX:
        import paper_reader
        paper_reader.install(state)
    elif MAIN.lower().endswith('.md'):
        import md_viewer
        md_viewer._enable_markdown_reading(state,MAIN)
    if (HOME/'folio_workbench.html').is_file():
        state.template_path=HOME/'folio_workbench.html'
    state.get_snapshot(force=True)
    # Always prefer the fixed loopback port so URLs stay stable across restarts.
    import hashlib
    _h=int(hashlib.sha256((str(PROJECT)+'|'+MAIN).lower().encode()).hexdigest()[:8],16)
    preferred=DEFAULT_PORT if 1024<=DEFAULT_PORT<=65535 else (7972 if PRIVATE else 8100+(_h%900))
    import socket, http.server
    class ExclusiveServer(http.server.ThreadingHTTPServer):
        allow_reuse_address=False
        def server_bind(self):
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
                self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            super().server_bind()
    live_server.http.server.ThreadingHTTPServer=ExclusiveServer
    server=None
    for cand in [preferred]+list(range(preferred+1,min(preferred+28,65535)))+[0]:
        try:
            server=live_server.create_live_server(state,cand)
            break
        except OSError:
            continue
    if server is None:
        raise RuntimeError('无法绑定本地端口')
    import proposal_server
    if TEX:proposal_server.attach(server,state,DIR)
    elif MAIN.lower().endswith('.md'):proposal_server.attach(server,state,DIR,mode='markdown',main_file=MAIN,allowed_files=[MAIN])
    else:server.stop_workers=lambda:None
    d={'todo_version':2,'selection_version':2,'reader_version':1,'ai_version':2,'unlimited_version':1,'url':f'http://127.0.0.1:{server.server_port}/','root':str(PROJECT),'inbox':str(INBOX),
       'pid':os.getpid(),'started':now(),'token':uuid.uuid4().hex,'main':MAIN,'preferred_port':preferred}
    threading.Thread(target=server.serve_forever,daemon=True).start()
    if not verify(d): raise RuntimeError('Rejected unexpected manuscript')
    store(LIVE,d)
    stop=DIR/'stop.request'
    try:
        while not (stop.exists() and read(stop).strip()==d['token']):time.sleep(.5)
    finally:
        server.shutdown()
        server.stop_workers()
        server.server_close()
        store(LIVE,{**d,'closed':now()})
    return 0
def main():
    args=sys.argv[1:]
    cmd=args.pop(0) if args else 'open'
    DIR.mkdir(exist_ok=True)
    if cmd=='serve':
        lock=(DIR/'viewer.lock').open('a+b')
        lock.seek(0)
        try:__import__("platform_io").lock_file(lock)
        except OSError:return 0
        select_only_main()
        spv.run_live_server=run_server
        return spv.main(FLAGS+['--serve','--inbox',str(INBOX)])
    if cmd=='share':
        dest=DIR/datetime.now().strftime('Review_SHARE_%Y%m%d_%H%M%S_%f.html')
        select_only_main()
        return spv.main(FLAGS+['--share','--out',str(dest)])
    d=live()
    if cmd=='stop':
        if d:
            put(DIR/'stop.request',d['token'])
            for _ in range(40):
                time.sleep(.2)
                if 'closed' in json.loads(read(LIVE)):return 0
            return 1
        return 0
    if cmd=='open' and d and d.get('ai_version',0)<1:
        raise ValueError('检测到旧看板，请先保存批注并关闭旧实例。')
    if cmd=='open' and not d:
        import platform_io as windows_io
        windows_io.spawn_detached([sys.executable,'-B','-X','utf8','-u',str(HOME/'official.py'),'serve'],HOME,DIR/'server.log')
        for _ in range(125):
            time.sleep(.2)
            d=live()
            if d:break
    if not d: print('正式看板未连接。请重新启动 FolioArc 并查看 official/server.log。');return 1
    if cmd=='status':
        import autostart
        st=autostart.status()
        print('正式审阅   '+str(PROJECT/MAIN))
        print('LIVE_URL='+d['url'])
        print('INBOX_PATH='+str(INBOX))
        print('PID='+str(d.get('pid','')))
        print('开机自启：'+('已开启' if st['enabled'] else '已关闭'))
        ms_p=DIR/'md_sync_status.json'
        if ms_p.is_file():
            try:
                ms=json.loads(read(ms_p))
                ok_s='成功' if ms.get('ok') else ('失败: '+ms.get('error','') if ms.get('ok') is False else '尚未触发')
                print(f"MD 同步：{ok_s}（{ms.get('at') or '-'}，耗时 {ms.get('elapsed_ms',0)} ms）")
            except (OSError,ValueError):pass
        return 0
    if cmd=='comments':
        if not ('--revision' in args and '--comment-id' in args or '--latest' in args or '--check' in args or args==['--all']):
            raise ValueError('需要指定获准的版本和 ID，或明确指定 --all / --latest K')
        if args==['--all']:args=[]
        return subprocess.call([sys.executable,'-B','-X','utf8',str(SPV/'read_comments.py'),'--viewer',d['url'],
            '--root',str(PROJECT),'--inbox',str(INBOX),*args])
    if cmd not in ('status','open'):raise ValueError(cmd)
    print('正式审阅   '+str(PROJECT/MAIN))
    print('LIVE_URL='+d['url']+'\nINBOX_PATH='+str(INBOX))
    if cmd=='open' and '--no-open' not in args: webbrowser.open(d['url'])
    return 0
if __name__=='__main__':sys.exit(main())
