"""Build from registered files only, bind coordinates to the exact source snapshot."""
from files2 import *
import gzip,shutil,subprocess
def sync_rows(payload,lookup):
 records=[];ids={};page=-1;mag=1000;unit=1;xo=yo=0
 for s in payload.splitlines():
  if s.startswith('Input:'):
   _,tag,file=s.split(':',2)
   if file:
    name=os.path.normcase(str(Path(file).resolve()))
    if name in lookup:ids[tag]=lookup[name]
  elif s.startswith('Magnification:'):mag=int(s.split(':',1)[1])
  elif s.startswith('Unit:'):unit=int(s.split(':',1)[1])
  elif s.startswith('X Offset:'):xo=int(s.split(':',1)[1])
  elif s.startswith('Y Offset:'):yo=int(s.split(':',1)[1])
  elif re.match(r'^\{\d+',s):page=int(s[1:])-1
  elif s.startswith('}'):page=-1
  elif page>=0:
   m=re.match(r'^[ghxk(]([0-9]+),(\d+)(?:,\d+)?:(-?\d+),(-?\d+)',s)
   if not m or m[1] not in ids:continue
   scale=unit/65536*72/72.27*1000/mag
   records.append(dict(page=page,k=ids[m[1]],line=int(m[2]),x=(int(m[3])+xo)*scale,y=(int(m[4])+yo)*scale))
 require(records,'SyncTeX 没有可验证的源行坐标')
 return records
def engine(h,d):
 candidate=shutil.which('tectonic') or h.meta('tectonic')
 if d.get('pick'):
  import tkinter as tk
  from tkinter import filedialog
  binary='tectonic.exe' if os.name=='nt' else 'tectonic'
  t=tk.Tk();t.withdraw();candidate=filedialog.askopenfilename(title='选择受信任的 '+binary,filetypes=[('Tectonic',binary)]);t.destroy()
  require(candidate and Path(candidate).name.lower()==binary and os.access(candidate,os.X_OK),'请选择可执行的 '+binary)
  h.set('tectonic',candidate);h.set('tectonic-hash',sha(Path(candidate).read_bytes()))
 require(candidate and Path(candidate).is_file(),'需要 Tectonic，请点「选择编译器」')
 if h.meta('tectonic')==candidate:require(h.meta('tectonic-hash')==sha(Path(candidate).read_bytes()),'编译器已变动，请重新选择')
 return str(candidate)
def location(h,job,rec):
 k=rec['k'];s=decode(h.get(job['hashes'][k]))[0]
 parts=re.split(r'((?:\r?\n[ \t]*){2,})',s);line=1;idx=None;best=10**9
 for i,part in enumerate(parts):
  end=line+part.count('\n')
  if i%2==0 and part.strip():
   score=max(0,line-rec['line'],rec['line']-end)
   if score<best:best=score;idx=i
  line=end
 return dict(rec,key=str(idx),s=parts[idx][:550],file=h.paths[k].name)
def build(desk,d):
 h=desk.h;base=int(d['base']);k=d['k'];p=h.paths[k];e=ext(p);v=h.versions()[base-1]
 require(e in ('tex','docx'),'请选择 TeX 主入口或 DOCX')
 root=h.home/'proofs'/uuid.uuid4().hex;root.mkdir(parents=True)
 hashes={k:v['files'][k]}
 if e=='tex':
  origins=getattr(desk,'sources',h.paths);main=Path(origins[k]);src=root/'src';out=root/'build';out.mkdir()
  names={};cmd=engine(h,d)
  for i,file in h.paths.items():
   path=Path(origins[i])
   if ext(file) not in ('tex','bib','png','jpg','jpeg','pdf','cls','sty','bbl','bst','csv') or not path.is_relative_to(main.parent):continue
   target=src/path.relative_to(main.parent)
   b=h.get(v['files'][i])
   if ext(file) in ('tex','sty','cls'):
    text=decode(b)[0]
    require(not re.search(r'\\(?:input|include|includegraphics|openin|openout|usepackage)\s*(?:\[[^\]]+\])?\s*\{?\s*(?:/|\\|[a-zA-Z]:|\.\.)',text),'编译仅支持已登记的项目内相对路径')
   put(target,b);hashes[i]=v['files'][i];names[os.path.normcase(str(target.resolve()))]=i
  proc=subprocess.run([cmd,'--only-cached','--untrusted','--synctex','--outdir',str(out),main.name],cwd=src,capture_output=True,timeout=100,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
  require(proc.returncode==0,'编译失败，保留上次成功的校样。'+proc.stderr.decode('utf8','replace')[-420:])
  path=out/(main.stem+'.pdf')
  with gzip.open(out/(main.stem+'.synctex.gz'),'rt',encoding='utf8') as g:records=sync_rows(g.read(),names)
 else:
  from native21 import word_pdf
  path=root/'word.pdf';put(root/p.name,h.get(hashes[k]))
  paras=word_pdf(root/p.name,path)
  r=blocks(h.get(hashes[k]),'docx');records=[]
  import pdf_backend as pymupdf
  with pymupdf.open(path) as doc:
   for a in paras:
    s=a['text'];hits=[x for x in r if x['s'].strip()==s and not x.get('ro')]
    if not s or len(hits)!=1 or not 0<=a['page']<len(doc):continue
    for rect in doc[a['page']].search_for(s[:60])[:1]:
     records.append(dict(k=k,key=hits[0]['id'],s=s,file=p.name,line=a['idx']+1,page=a['page'],x=rect.x0,y=rect.y0))
  require(records,'Word 未找到可验证的段落映射')
 job=dict(k=k,base=base,hashes=hashes,pdf=h.blob(path.read_bytes()),records=records,at=stamp(),path=str(path))
 require(h.current()['id']==base and all(sha(h.read(i))==a for i,a in hashes.items()),'编译期间源文件已变化')
 h.set('proof-'+k,job);h.set('lastproof',k)
 return dict(page=0,pdf=job['pdf'],count=len(records))
def api(desk,d):
 import pdf_backend as pymupdf
 h=desk.h
 if d['act']=='proof-build':return build(desk,d)
 job=h.meta('proof-'+d.get('root',h.meta('lastproof','')))
 require(job,'请先从 TeX 主文件或 Word 生成校样')
 stale=any(sha(h.read(k))!=a for k,a in job['hashes'].items())
 with pymupdf.open(stream=h.get(job['pdf']),filetype='pdf') as doc:
  n=int(d.get('index',0));best=None
  if d['act']=='proof-forward':
   require(not stale,'源已变化，请重编后定位')
   k=d['k'];key=d['key']
   if ext(h.paths[k])=='docx':hits=[r for r in job['records'] if r['k']==k and r['key']==key]
   else:
    parts=re.split(r'((?:\r?\n[ \t]*){2,})',decode(h.get(job['hashes'][k]))[0]);start=1+''.join(parts[:int(key)]).count('\n');end=start+parts[int(key)].count('\n')
    hits=[r for r in job['records'] if r['k']==k and start<=r['line']<=end]
   require(hits,'没有经过校验的定位结果')
   best=hits[0];n=best['page']
  require(0<=n<len(doc),'页码超出范围');pg=doc[n]
  if d['act']=='proof-hit':
   require(not stale and d['pdf']==job['pdf'],'校样或源文件已变化，请重新生成')
   x,y=pg.rect.width*d['x'],pg.rect.height*d['y'];rr=[r for r in job['records'] if r['page']==n and abs(r['y']-y)<19]
   rr.sort(key=lambda r:abs(r['y']-y)+min(5,abs(r['x']-x)/40))
   result={}
   for it in rr[:100]:
    a=it if 'key' in it else location(h,job,it)
    result.setdefault((a['k'],a['key']),a)
   words=pg.get_text('words')
   near=[w[4].strip('.,:;()') for w in words if w[1]-1<=y<=w[3]+1 and w[0]-3<=x<=w[2]+3]
   line=[w[4].strip('.,:;()') for w in words if w[1]<=y<=w[3] and len(w[4])>4]
   def score(a):
    src=a['s'].casefold()
    return (sum(word.casefold() in src for word in near),sum(word.casefold() in src for word in line),-abs(a['y']-y))
   return sorted(result.values(),key=score,reverse=True)[:6]
  if best:
   pg.draw_rect(pymupdf.Rect(0,best['y']-11,pg.rect.width,best['y']+6),color=None,fill=(.98,.78,.1),fill_opacity=.32)
  return dict(index=n,pages=len(doc),path=job['path'],base=job['base'],stale=stale,pdf=job['pdf'],img=data(pg.get_pixmap(matrix=pymupdf.Matrix(1.35,1.35)).tobytes(),'image/png'))
