"""Build from a dedicated, relocatable CPython installation and a fresh wheel target."""
import argparse, hashlib, json, os, platform, shutil, sys
from pathlib import Path
from importlib.metadata import distributions

def files(root):
    for p in sorted(root.rglob('*')):
        if p.is_file(): yield p

def fingerprint(root):
    for p in files(root):
        with p.open('rb') as f:
            yield hashlib.file_digest(f,'sha256').hexdigest()+'  '+p.relative_to(root).as_posix()

def build(target,wheels):
    base=Path(sys.base_prefix)
    if target.exists() or target.is_relative_to(base) or target.is_relative_to(wheels):
        raise ValueError('Choose a new, empty destination outside the distribution.')
    if not (base/'LICENSE.txt').is_file() and not (base/'LICENSE').is_file():
        raise ValueError('Use a standalone CPython build with its license file')
    if sys.version_info[:2]!=(3,12):raise ValueError('Use Python 3.12')
    skip={'__pycache__','site-packages','test','tests','idle_test','Scripts','BUILD','.git','__pypackages__','__editable__','config.cache'}
    def ignore(folder,items):
        return [i for i in items if i in skip or i.endswith(('.pyc','.pyo','.pdb')) or i.startswith('pip3')]
    rt=target/'runtime'
    shutil.copytree(base,rt,ignore=ignore,symlinks=os.name!='nt')
    dest=rt/('Lib/site-packages' if os.name=='nt' else 'lib/python3.12/site-packages')
    def deps(folder,items):
        hidden={'.lock','direct_url.json','uv_cache.json','uv_build.json','uv.json','REQUESTED','INSTALLER'}
        if Path(folder)==wheels:hidden.update({'bin','Scripts','share','PyWin32.chm'})
        return [i for i in items if i in hidden|{'__pycache__','test','tests','testing_data'} or i.endswith(('.pyc','.pyo'))]
    shutil.copytree(wheels,dest,ignore=deps)
    packages=[]
    for d in distributions(path=[str(dest)]):
        meta=d.metadata
        if not d.files:raise ValueError(d.name)
        licenses=[p.as_posix() for p in d.files if (any(v in p.name.lower() for v in ('license','copying','notice','copyright')) or 'licenses' in p.parts) and dest.joinpath(p).is_file() and '..' not in p.parts]
        if d.name.lower()=='latex2mathml' and not licenses:licenses.append('licenses/latex2mathml-MIT.txt')
        packages.append({'name':d.name,'version':d.version,'license':meta.get('License-Expression') or (meta.get('License') or 'see METADATA')[:140],'notices':licenses})
    packages.sort(key=lambda x:x['name'].lower())
    assert {'pypdfium2','pdfminer.six','pypdf','latex2mathml','tomlkit','matplotlib'}<={p['name'].lower() for p in packages}
    (target/'runtime-components.json').write_text(json.dumps({'python':platform.python_version(),'python_license':'runtime/LICENSE.txt','system':sys.platform,'arch':platform.machine(),'packages':packages},indent=2),encoding='utf-8')
    (target/'runtime-sha256.txt').write_text('\n'.join(fingerprint(rt))+'\n',encoding='utf-8')
    print(len(packages),'wheel distributions;',sum(p.stat().st_size for p in files(rt)),'bytes')
    print('See metadata for:',[p['name'] for p in packages if not p['notices']])

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('target',type=Path)
    ap.add_argument('wheels',type=Path)
    a=ap.parse_args()
    build(a.target.resolve(),a.wheels.resolve())
