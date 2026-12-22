"""Read-only SPV Plus prose projection. No TeX execution or traversal of arbitrary includes."""
from pathlib import Path
import hashlib, re, json, os, uuid

HOME = Path(__file__).resolve().parent
try:
    from bound import BASELINE,PROJECT,VENDOR
    SKILL=VENDOR
except Exception:
    BASELINE=PROJECT=None
    VENDOR=SKILL=HOME/'vendor'
def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str): data=data.encode('utf-8')
    if path.is_file() and path.read_bytes()==data: return
    tmp=path.with_name('.'+uuid.uuid4().hex+'.tmp')
    tmp.write_bytes(data)
    os.replace(tmp,path)

def store(path, val):
    put(path,json.dumps(val,ensure_ascii=False,indent=2)+'\n')

def read(path):
    return path.read_text(encoding='utf-8-sig')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def sig(paths):
    def one(p):
        s=p.stat()
        return (s.st_size,s.st_mtime_ns,s.st_ino)
    return tuple(one(p) for p in paths)

def render(src, figures=False):
    import scan_project as scan
    from bound import MAIN,FIG
    deps=set()
    raw=scan.read_manuscript_text(src,src/MAIN,used_deps=deps)
    if not raw:raise ValueError('主文件不可读')
    files={f:sha((src/f).read_bytes()) for f in deps|{MAIN}}
    parts=scan.split_into_sections(raw)
    images={}
    if figures and FIG and (src/FIG).is_dir():
        for p in (src/FIG).glob('*.png'):
            if p.is_file() and p.resolve().is_relative_to(src):images[p.name]=p
    body=raw
    if MAIN.lower().endswith('.tex'):
        from paper_reader import grouped
        head,split,rest=raw.partition(r'\begin{document}')
        body=(rest if split else raw).split(r'\end{document}',1)[0]
        if split:
            try:
                title=grouped(head,'title')
                if title.startswith(r'\textbf{'):title=grouped(title,'textbf')
                body=title+'\n\n'+body
            except ValueError:pass
            defs=dict(re.findall(r'(?m)^\s*\\(?:newcommand|renewcommand)\s*\{\\([A-Za-z]+)\}\s*\{([^{}\n]*)\}',head))
            body=re.sub(r'\\([A-Za-z]+)\b(?:\{\})?',lambda m:defs.get(m[1],m[0]),body)
        body=body.replace(r'\maketitle','')
    body=re.sub(r'\\((?:sub)*section|chapter)\*?\{([^{}\n]*)\}',lambda m:'\n\n'+'#'*(1+m[1].count('sub'))+' '+m[2]+'\n\n',body)
    out=(body.strip()+'\n').encode()
    return out,images,dict(source=str(src),projection_sha256=sha(out),inputs=files,sections=[s for s,_ in parts])
