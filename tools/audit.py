"""Scan tracked paths or an extracted release. Report categories, never the matched content."""
from pathlib import Path
import argparse, subprocess, sys, os, re, zipfile, json, hashlib, io
ROOT=Path(__file__).resolve().parents[1]
rules={
 'private path':rb'(?i)(?:[a-z]:[\\/]+(?:users|results|runse|home)[\\/]+|/[h]ome/[^/$<\s]+/|/[u]sers/[^/$<\s]+/|\\\\sshfs\.)',
 'credentials':rb'(?:gh[pousr]_[A-Za-z0-9_]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)',
 'private id':rb'(?i)(?:[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}|[A-Z0-9_.+-]+@[a-z0-9.-]+\.[a-z]{2,})',
 'service data':rb'(?i)"(?:csrf_token|access_token|api_key|refresh_token)"\s*:\s*"[A-Za-z0-9_.-]{12,}"'}
compiled=[(name,re.compile(pattern)) for name,pattern in rules.items()]
names={'live.json','settings.json','inbox.json','revision_ledger.jsonl','credentials.json','auth.json','.env'}
def check(name,b,extra=()):
    p=Path(name)
    issues=[]
    icon=bool(re.fullmatch(r'runtime/(?:Lib|lib/python3[.]12)/site-packages/matplotlib/mpl-data/images/[a-zA-Z0-9_-]+[.]pdf',name))
    if p.name in names or p.suffix=='.pdf' and not icon or p.suffix in ('.db','.sqlite','.sqlite3','.pyc','.log','.pem','.key','.docx') or any(v in p.parts for v in ('.git','__pycache__','node_modules','backups')):issues.append('unexpected file')
    upstream=name.startswith('runtime/')
    for key,r in compiled:
        if upstream and key in ('private id','private path'):continue
        if not r.search(b):continue
        # Verified 51.0.1 module: _SK_START is the 35-byte format label, never key material.
        if (key=='credentials' and upstream and name.endswith('/cryptography/hazmat/primitives/serialization/ssh.py')
            and hashlib.sha256(b).hexdigest()=='b01d1b8c833108619e39c1714eb178ad159d65a463f7d95c89dd36b8b5f9f9fd'):
            continue
        issues.append(key)
    if any(x in b.lower() or x in name.lower().encode() for x in extra):issues.append('local marker')
    if not upstream and p.suffix=='.png':
        from PIL import Image
        img=Image.open(io.BytesIO(b))
        if any(k.lower() in ('exif','author','comment','description','xml:com.adobe.xmp') for k in img.info):issues.append('image metadata')
        img.verify()
    return issues

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--folder',type=Path)
    parser.add_argument('--markers',type=Path,help='private, never add to git')
    cfg=parser.parse_args()
    extra=[] if not cfg.markers else [s.strip().lower() for s in cfg.markers.read_bytes().splitlines() if s.strip()]
    assert check('example.txt',b'gh' + b'p_' + b'a'*36)==['credentials']
    assert 'private path' in check('example.txt',b'C:'+b'/Us'+b'ers/'+b'Test/secrets')
    root=cfg.folder or ROOT
    if cfg.folder:paths=[p for p in root.rglob('*') if p.is_file()]
    else:paths=[root/os.fsdecode(n) for n in subprocess.check_output(['git','ls-files','-z'],cwd=root).split(b'\0') if n]
    failures=0
    for p in paths:
        rel=p.relative_to(root).as_posix()
        if p.is_symlink() and not p.resolve().is_relative_to(root.resolve()):raise ValueError('symlink outside package')
        issues=check(rel,p.read_bytes(),extra)
        if issues:
            print(rel,', '.join(issues))
            failures+=1
    print('checked',len(paths),'flagged',failures)
    return int(bool(failures))
if __name__=='__main__':sys.exit(main())
