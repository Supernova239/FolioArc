"""File groups share the review server. Native selection is the only browser import path."""
import json, os, sys, subprocess, threading, webbrowser
from pathlib import Path
from settings import SPACE, save, require, load
from platform_io import lock_file
from studio import Desk, home_for, pick
from files2 import ext, TEX_EXTRAS, OFFICE
from contextlib import contextmanager

@contextmanager
def exclusive(p):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('a+b') as f:
        f.seek(0)
        try:lock_file(f)
        except OSError:raise ValueError('另一个看板正在更新文件组，请稍后重试') from None
        yield


def selected_paths():
    script="""import json,tkinter as tk
from tkinter import filedialog
root=tk.Tk();root.withdraw();root.attributes('-topmost',True)
print(json.dumps(list(filedialog.askopenfilenames(parent=root,title='选择审阅文件，可多选'))))
root.destroy()"""
    raw=subprocess.run([sys.executable,'-I','-B','-c',script],stdin=subprocess.DEVNULL,
                       capture_output=True,check=True,timeout=300,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    return json.loads(raw.stdout)

def register(paths):
    sources=pick(SPACE,paths)
    home=home_for(sources)
    manifest=home/'sources.json'
    info=json.dumps([str(p) for p in sources],ensure_ascii=False).encode()
    require(not manifest.exists() or manifest.read_bytes()==info,'文件组标识冲突')
    if not (home/'history.sqlite').exists():save(home/'group-format',b'3')
    save(manifest,info)
    return home.name

def open_group(token):
    import re
    require(re.fullmatch('[a-f0-9]{24}',token or ''),'文件组无效')
    home=SPACE/'desks'/token
    paths=[Path(x) for x in json.loads((home/'sources.json').read_bytes())]
    require(home==home_for(paths) and all(p.resolve()==p and p.is_file() for p in paths),'源文件已移动')
    owner=(home/'running').open('a+b')
    owner.seek(0)
    try:lock_file(owner)
    except OSError:
        owner.close()
        raise ValueError('该文件组已在其他项目打开。请在原看板操作或停止该项目后重试。') from None
    try:
        desk=_load_desk(home,paths)
        desk.group_owner=owner
        return desk
    except BaseException:
        owner.close()
        raise

def _load_desk(home,paths):
    managed=[]
    for i,p in enumerate(paths):
        if (home/'group-format').exists() or ext(p) in TEX_EXTRAS or any((a/'latex/main.tex').is_file() for a in p.parents) or ext(p) in OFFICE+['py','r','js','svg','html','htm','pdf','xml','json','yaml','csv','tsv','png','jpg','jpeg','tex'] or (p.parent/'AGENTS.md').exists():
            dst=home/'copies'/str(i)/p.name
            if not dst.exists():save(dst,p.read_bytes())
            managed.append(dst)
        else:managed.append(p)
    d=Desk(managed,home)
    d.sources={str(i):p for i,p in enumerate(paths)}
    return d

class Groups:
    def __init__(self,folder,main):
        self.folder=Path(folder)
        self.main=main
        self.registry=self.folder/'file-groups.json'
        self.lock=threading.RLock()
        self.cache={}
    def bind(self,paths):
        key=register(paths)
        with self.lock,exclusive(self.registry.with_suffix('.lock')):
            keys=self.keys()
            if key not in keys:save(self.registry,json.dumps([key,*keys]).encode())
        return key
    def keys(self):
        if not self.registry.exists():return []
        return json.loads(self.registry.read_bytes())
    def handle(self,d):
        key=d.get('group','')
        if d['act']=='groups':
            return [{'id':k,'name':'、'.join(Path(t).name for t in json.loads((SPACE/'desks'/k/'sources.json').read_bytes()))[:125]} for k in self.keys()]
        if d['act']=='choose':
            paths=selected_paths()
            return dict(id=self.bind(paths) if paths else '')
        with self.lock:
            if key:
                require(key in self.keys(),'文件组未与此项目绑定')
                if key not in self.cache:self.cache[key]=open_group(key)
                desk=self.cache[key]
            else:desk=self.main()
        answer=desk.api(d)
        if d['act']=='state' and key:
            for k,item in answer['files'].items():item['source']=str(desk.sources[k])
        return answer

def launch(paths,auto=True):
    # Keep the active manuscript bound when adding files. Use a local index only
    # for a collection with no Markdown/TeX entry point.
    import run
    sources=pick(SPACE,paths)
    paper=next((p for p in sources if ext(p) in ('md','tex') and not p.is_relative_to(SPACE)),None)
    if not paper:
        paper=SPACE.parent/'Samples'/'Collections'/home_for(sources).name/'index.md'
        if not paper.exists():save(paper,'# 文件审阅\n\n从左侧「文件」查看已选文档。'.encode())
    root=paper.parent.parent if paper.parent.name.lower() in ('latex','tex','manuscript') else paper.parent
    key=run.setup(['--root',str(root),'--main',paper.relative_to(root).as_posix()])
    os.environ['SPVPLUS_ID']=key
    _,_,folder=load()
    groups=Groups(folder/'official',None)
    key=groups.bind(sources)
    if run.cmd('official.py','open','--no-open'):raise ValueError('看板启动失败')
    live=json.loads((folder/'official'/'live.json').read_bytes())
    url=live['url']+'#files/'+key
    print('FILES_URL='+url,flush=True)
    if auto:webbrowser.open(url)
