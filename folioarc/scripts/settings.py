"""One immutable binding per process. No data files under the installed skill."""
import os,json,sys,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
VENDOR=HERE/'vendor'
sys.path.insert(0,str(VENDOR/'scripts'))
APP='folioarc'
PRIVATE=False
def state_base():
    override=os.getenv("FOLIOARC_HOME") or os.getenv("SPVPLUS_HOME")
    if override:return Path(override).expanduser()
    if os.name=="nt":return Path(os.getenv("LOCALAPPDATA") or Path.home()/"AppData/Local")/"FolioArc"
    if sys.platform=="darwin":return Path.home()/"Library/Application Support/FolioArc"
    return Path(os.getenv("XDG_STATE_HOME") or Path.home()/".local/state")/"FolioArc"
SPACE=state_base().resolve()/APP
def require(ok,msg):
    if not ok: raise ValueError(msg)
def path_for(root,path,folder=False,must=False):
    if not path:return ''
    p=(root/path).resolve()
    require(p.is_relative_to(root) and p!=root,'所选文件必须在项目内')
    if must:require(p.is_dir() if folder else p.is_file(),'无法找到 '+str(p))
    return p.relative_to(root).as_posix()
def validate(c):
    root=Path(c['root']).resolve(strict=True)
    require(root.is_dir() and root.parent!=root,'请指定独立论文目录')
    for loc in [SPACE,HERE.parent]:
        require(not (loc.resolve().is_relative_to(root) or root.is_relative_to(loc.resolve())), '项目、技能与状态目录必须相互独立')
    main=path_for(root,c['main'],must=True)
    require(main==c['main'] and main.lower().endswith(('.tex','.md','.docx')), '请绑定 .tex、.md 或 .docx 主文件')
    for key in ('fig','aux','bbl','pdf'):
        if c[key]:
            require(path_for(root,c[key])==c[key] and (key=='fig' or c[key].lower().endswith('.'+key)), '路径与类型不符 '+key)
    if c['base']:
        base=Path(c['base']).resolve(strict=True)
        require(base!=root and not root.is_relative_to(base) and not base.is_relative_to(root) and not SPACE.is_relative_to(base) and not base.is_relative_to(SPACE),'基准须独立于主稿及运行目录')
        require(path_for(base,main,must=True)==main,'基准入口与主稿不符')
    return root
def digest(data):return hashlib.sha256(data).hexdigest()
def save(p,b):
    import uuid
    p.parent.mkdir(exist_ok=True,parents=True)
    t=p.with_name(uuid.uuid4().hex+'.tmp')
    t.write_bytes(b)
    os.replace(t,p)
def bind(c):
    validate(c)
    b=json.dumps(c,sort_keys=True,ensure_ascii=False).encode()
    key=digest(b)[:24]
    p=SPACE/'projects'/key/'binding.json'
    require(not p.exists() or p.read_bytes()==b,"绑定记录冲突，请检查项目目录")
    save(p,b)
    save(SPACE/'active',key.encode())
    os.environ['SPVPLUS_ID']=key
    print('FOLIOARC_PROJECT_ID='+key)
    print('PROJECT='+c['root']+'\nMAIN='+c['main']+'\nSTATE='+str(p.parent))
    return key
def load():
    key=os.environ.get('SPVPLUS_ID') or (SPACE/'active').read_text('ascii').strip()
    require(len(key)==24 and all(ch in '0123456789abcdef' for ch in key),'未找到项目 ID')
    p=SPACE/'projects'/key/'binding.json'
    require(p.resolve()==p,'绑定目录异常')
    b=p.read_bytes()
    require(digest(b)[:24]==key,'绑定有变化，请重新选择论文')
    c=json.loads(b)
    root=validate(c)
    os.environ['SPVPLUS_ID']=key
    return c,root,p.parent
