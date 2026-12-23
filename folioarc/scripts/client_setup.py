"""Per-user client bindings. Only the explicit setup action enumerates executables."""
import ctypes, hashlib, json, os, re, secrets, subprocess, sys, threading, time
from pathlib import Path
from projection import store

from settings import SPACE
TOOLS=SPACE/'tools'
LEGACY=False
NAMES={'codex':'Codex','agy':'Antigravity','claude':'Claude Code','cursor':'Cursor','gemini':'Gemini CLI'}
def names(k):
    keys={'cursor':('cursor-agent','agent','cursor-agent-cli'),'gemini':('gemini','gemini-cli','gemini-cli-core')}.get(k,(k,))
    if os.name=='nt':return [name+'.exe' for name in keys]+(['gemini.js'] if k=='gemini' else ['index.js'] if k=='cursor' else ['cli.js'] if k=='claude' else [])
    if k=='codex':return ['codex','codex.js']
    return list(keys)+(['gemini.js','index.js'] if k=='gemini' else ['cli.js'] if k=='claude' else [])

AGLIST=TOOLS/'agy-models.json'
CODEX_HOME=Path(os.getenv('CODEX_HOME') or Path.home()/'.codex')
MODEL_CACHE=CODEX_HOME/'models_cache.json'
local=Path(os.getenv('LOCALAPPDATA') or Path.home()/'AppData/Local')
_lock=threading.Lock()
_picker=threading.Lock()

def manifest(k):
    if k not in NAMES:raise ValueError('请选择支持的客户端')
    return TOOLS/(k+'.json')

def record(k):
    m=manifest(k)
    try:
        if m.exists():
            a=json.loads(m.read_text('utf-8-sig'))
            if isinstance(a,dict) and isinstance(a.get('path'),str) and a.get('sha512'):return a
            return {}
        if LEGACY:
            if k=='codex':return dict(path=str(local/'Programs/OpenAI/Codex/bin/codex.exe'),legacy=True)
            return dict(path=str(TOOLS/'agy.exe'),sha512=json.loads((TOOLS/'agy-manifest.json').read_bytes())['sha512'])
    except (ValueError,TypeError,KeyError,OSError):pass
    return {}

def local_file(p):
    if os.name!='nt':return p.is_absolute()
    return p.is_absolute() and bool(re.fullmatch('[a-zA-Z]:',p.drive)) and ctypes.windll.kernel32.GetDriveTypeW(p.anchor) in (2,3,6)

def stamp(s):
    # On Windows, stat() and fstat() can disagree on ctime. Check object, size,
    # mtime and the full SHA-512 instead of comparing incompatible clocks.
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns]

def client(k):
    r=record(k)
    try:
        p=Path(r.get('path',''))
        if local_file(p) and p.name.lower() in names(k) and p.is_file() and (not r.get('stamp') or r['stamp']==stamp(p.stat())):return p
    except (ValueError,OSError):pass
    return TOOLS/('unregistered-'+k)

def digest(p,expected):
    h=hashlib.sha512()
    with p.open('rb') as f:
        if expected!=stamp(os.fstat(f.fileno())):raise ValueError('程序已更换，请重新点「配置本机」')
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
        if expected!=stamp(os.fstat(f.fileno())) or expected!=stamp(p.stat()):raise ValueError('程序已更新，请重新点「配置本机」')
    return h.hexdigest()

def verify(k,p):
    r=record(k)
    if not r.get('path') or p!=Path(r['path']) or not local_file(p) or not p.is_file():raise ValueError('请在「智能体设置」中点「配置本机」，重新选择客户端')
    if not r.get('legacy') and digest(p,r.get('stamp') or stamp(p.stat()))!=r.get('sha512'):raise ValueError('客户端文件已变化，请点「配置本机」重新核对')
    if k=='cursor' and p.suffix=='.js':
        node=p.with_name('node.exe')
        if node.resolve()!=node or digest(node,stamp(node.stat()))!=r.get('node_hash'):raise ValueError('Cursor 运行时已更新，请重新配置')
    return p

def inspect_exe(k,p):
    if not local_file(p) or p.name.lower() not in names(k):raise ValueError('请选择本机的 '+NAMES[k]+' 命令行程序')
    p=p.resolve(strict=True)
    if not local_file(p) or not p.is_file() or p.name.lower() not in names(k):raise ValueError('请核对命令行入口')
    if os.name!='nt' or p.suffix=='.js':
        if p.suffix=='.js':
            if k=='codex' and os.name!='nt':
                if p.parts[-4:]!=('@openai','codex','bin','codex.js') or not os.access(p,os.X_OK):
                    raise ValueError('请核对 Codex 命令行入口及执行权限')
                return p,stamp(p.stat())
            if not (k=='gemini' and 'gemini-cli' in p.parts or k=='claude' and 'claude-code' in p.parts or k=='cursor' and (p.parent/'cursor-agent.ps1').is_file() and (p.parent/'node.exe').is_file()): raise ValueError('请选择官方命令行入口')
        elif not os.access(p,os.X_OK): raise ValueError('程序不可执行')
        return p,stamp(p.stat())
    with p.open('rb') as f:
        st=stamp(os.fstat(f.fileno()))
        head=f.read(64)
        if head[:2]==b'MZ':
            f.seek(int.from_bytes(head[60:64],'little'))
            header=f.read(94)
            if header[:4]==b'PE\0\0' and header[92:94]==b'\3\0' and not int.from_bytes(header[22:24],'little')&8192:
                return p,st
    raise ValueError('请选择命令行版 '+k+'.exe，桌面应用不能直接调用')

def version_key(path):
    return tuple(map(int,re.findall(r'\d+',path.name.split('-')[0])[:4]))

def candidates(k):
    if k=='cursor' and os.name=='nt':
        for d in (Path.home()/'.local/share/cursor-agent/versions',Path.home()/'.cursor/bin/versions'):
            if d.is_dir():yield from sorted(d.glob('*/index.js'),reverse=True)
    for raw in os.getenv('PATH','').split(os.pathsep):
        if raw:
            for n in names(k):yield Path(raw.strip('" '))/n
    for root in [Path.home()/'.local/bin',Path.home()/'.cursor/bin',Path.home()/'.antigravity/bin',Path.home()/'.antigravity/antigravity-cli/bin']:
        for n in names(k):yield root/n
    npm=Path(os.getenv('APPDATA') or Path.home()/'AppData/Roaming')/'npm/node_modules'
    if k=='claude':
        yield npm/'@anthropic-ai/claude-code/bin/claude.exe'
        yield npm/'@anthropic-ai/claude-code/cli.js'
    if k=='gemini':
        yield npm/'@google/gemini-cli/dist/gemini.js'
        yield npm/'@google/gemini-cli/bundle/gemini.js'
    if os.name!='nt' or k not in ('agy','codex'):return
    name=k+'.exe'
    if LEGACY and k=='agy':yield TOOLS/name
    if k=='cursor' and os.name=='nt':
        for d in (Path.home()/'.local/share/cursor-agent/versions',Path.home()/'.cursor/bin/versions'):
            if d.is_dir():yield from sorted(d.glob('*/index.js'),reverse=True)
    for raw in os.getenv('PATH','').split(os.pathsep):
        if raw:yield Path(os.path.expandvars(raw.strip('" ')))/name
    bases=[Path.home()/'.local/bin',local/'Programs',local/'Microsoft/WinGet/Links']
    for var in ('ProgramFiles','ProgramW6432'):
        if os.getenv(var):bases.append(Path(os.environ[var]))
    for base in bases:
        for sub in (('OpenAI/Codex/bin','Codex/bin','') if k=='codex' else ('Antigravity/bin','Google/Antigravity/bin','Antigravity','')):
            yield base/sub/name
    if k=='agy':
        yield local/'agy/bin'/name
        yield Path.home()/'.antigravity/bin'/name
        yield Path.home()/'.antigravity/antigravity-cli/bin'/name
        return
    for root in dict.fromkeys([CODEX_HOME,Path.home()/'.codex']):
        releases=root/'packages/standalone/releases'
        try:
            if local_file(releases) and releases.is_dir():
                for r in sorted(releases.iterdir(),key=version_key,reverse=True)[:12]:yield r/'bin'/name
        except OSError:pass
    npm=Path(os.getenv('APPDATA') or Path.home()/'AppData/Roaming')/'npm/node_modules/@openai/codex'
    for root in (npm,npm/'node_modules/@openai/codex-win32-x64',npm/'node_modules/@openai/codex-win32-arm64'):
        for arch in ('x86_64','aarch64'):yield root/'vendor'/(arch+'-pc-windows-msvc')/'codex'/name

def pick_exe(k):
    if not _picker.acquire(False):raise ValueError('请先完成已打开的文件选择')
    try:
        # A separate process keeps Tk on its main thread and the viewer responsive.
        script="""import tkinter as tk,sys
from tkinter import filedialog
w=tk.Tk()
w.withdraw()
w.attributes('-topmost',True)
n=sys.argv[1]
p=filedialog.askopenfilename(parent=w,title='选择 '+n+' 命令行程序',filetypes=[('本机程序','*')])
w.destroy()
print(p or '')"""
        try:
            r=subprocess.run([sys.executable,'-I','-B','-X','utf8','-c',script,k],stdin=subprocess.DEVNULL,capture_output=True,timeout=300,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except subprocess.TimeoutExpired:raise ValueError('选择窗口已超时，请重新选择') from None
        if r.returncode:raise ValueError('无法打开文件选择窗口，请检查本机 Python 的 Tk 组件')
        return r.stdout.decode('utf8').strip()
    finally:_picker.release()

class Setup:
    def __init__(self):
        self.offers={}
        self.lock=threading.Lock()

    def offer(self,k,p,st,original):
        ticket=secrets.token_urlsafe(24)
        with self.lock:
            now=time.monotonic()
            self.offers={t:x for t,x in list(self.offers.items())[-127:] if x[0]>now}
            self.offers[ticket]=(now+900,k,p,st,original)
        return dict(ticket=ticket,path=str(p))

    def scan(self,k):
        original=record(k)
        current=original.get('path','')
        found={}
        status='missing' if current else 'new'
        for raw in ([Path(current)] if current else []):
            try:
                p,st=inspect_exe(k,raw)
                try:verify(k,raw);status='current'
                except ValueError:status='changed'
                found[p]=dict(self.offer(k,p,st,original),current=status=='current')
            except (OSError,ValueError,RuntimeError):pass
        for raw in dict.fromkeys(candidates(k)):
            try:
                p,st=inspect_exe(k,raw)
                if p not in found:found[p]=self.offer(k,p,st,original)
                if len(found)>=16:break
            except (OSError,ValueError,RuntimeError):continue
        return dict(status=status,previous=current,options=list(found.values()))

    def save(self,choices):
        if not isinstance(choices,dict) or not choices or not choices.keys()<=NAMES.keys():raise ValueError('请选择至少一个客户端')
        pending={}
        with _lock:
            for k,t in choices.items():
                with self.lock:item=self.offers.get(t) if isinstance(t,str) else None
                if not item or item[0]<time.monotonic() or item[1]!=k:raise ValueError('所选程序已过期，请重新点「配置本机」')
                _,_,p,st,original=item
                if inspect_exe(k,p)!=(p,st):raise ValueError('所选程序已变化，请重新核对')
                pending[k]=(original,dict(path=str(p),sha512=digest(p,st),stamp=st))
                if k=='cursor' and p.suffix=='.js':
                    node=p.with_name('node.exe')
                    if node.resolve()!=node:raise ValueError('请使用本机原始运行时')
                    pending[k][1]['node_hash']=digest(node,stamp(node.stat()))
            for k,(original,new) in pending.items():
                if original!=record(k) or stamp(Path(new['path']).stat())!=new['stamp']:raise ValueError('本机配置或程序已变化，请重新检测')
            for k,(original,new) in pending.items():
                if k=='agy' and (original.get('sha512')!=new['sha512'] or original.get('path')!=new['path']):AGLIST.unlink(missing_ok=True)
                store(manifest(k),new)
        return dict(saved=list(pending),refresh_agy='agy' in pending and not AGLIST.is_file())

    def handle(self,action,d):
        try:
            if action=='detect-clients':return {k:self.scan(k) for k in NAMES}
            if action=='pick-client':
                k=d.get('provider')
                if not isinstance(k,str) or k not in NAMES:raise ValueError('请选择客户端')
                original=record(k)
                path=pick_exe(k)
                if not path:return dict(cancelled=True)
                p,st=inspect_exe(k,Path(path))
                return self.offer(k,p,st,original)
            if action=='set-clients':return self.save(d.get('choices'))
            raise ValueError('配置操作不可用')
        except (OSError,RuntimeError) as ex:raise ValueError('请检查本机程序是否存在、可读取，配置目录是否可写。') from ex
