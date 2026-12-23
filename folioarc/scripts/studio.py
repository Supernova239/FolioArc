"""Local review desk with snapshot-based previews. Never runs manuscript code."""
from boot2 import enable
enable()
from files2 import *
import research,audit23
import webbrowser,secrets,urllib.request,urllib.parse,urllib.error,http.server,concurrent.futures,traceback
HERE=Path(__file__).resolve().parent
try:from settings import SPACE
except ImportError:SPACE=Path(os.environ['LOCALAPPDATA'])/'SPVPlus'/'local'
def hkey(s):return sha(s.encode())[:24]
def diff(a,b):
 split=lambda s:re.findall(r'\$[^$\n]*\$|\\[a-zA-Z]+(?:\{[^}]*\})?|[A-Za-z0-9_]+|\s+|.',s)
 x,y=split(a),split(b)
 if len(x)+len(y)>30000:x=a.splitlines(True);y=b.splitlines(True)
 result=[]
 for op,i,j,k,l in difflib.SequenceMatcher(None,x,y,autojunk=len(x)>3000).get_opcodes():
  if i!=j:result.append(['=' if op=='equal' else '-', ''.join(x[i:j])])
  if op!='equal':result.append(['+',''.join(y[k:l])])
 return result
def align(x,y):
 # Order-preserving dynamic programming. Length, identifiers and equations are only anchors.
 require(len(x)*len(y)<=100000,'请先分章节选择对照稿')
 def key(s):return set(re.findall(r'\$[^$]*\$|\d+(?:\.\d+)?|[A-Z]{2,}',s))
 def length(s):return len(s)+1.7*len(re.findall(r'[\u3400-\u9fff]',s))
 dp={(0,0):(0,None)}
 for i in range(len(x)+1):
  for j in range(len(y)+1):
   if not i+j:continue
   choices=[]
   for a,b in [(1,1),(1,0),(0,1),(1,2),(2,1)]:
    if i<a or j<b:continue
    l='\n'.join(v['s'] for v in x[i-a:i]);r='\n'.join(v['s'] for v in y[j-b:j])
    score=1.15 if not a*b else abs(math.log((1+length(l))/(1+length(r))))+.85*len(key(l)^key(r))+.45*(a+b-2)
    choices.append((score+dp[i-a,j-b][0],(a,b)))
   dp[i,j]=min(choices)
 i,j=len(x),len(y);out=[]
 while i+j:
  a,b=dp[i,j][1]
  out.append(dict(left=x[i-a:i],right=y[j-b:j]));i-=a;j-=b
 return out[::-1]
def lookup(doi):
 require(re.fullmatch(r'10\.\d{4,9}/[-A-Za-z0-9._;()/+:]+',doi) and len(doi)<240,'DOI 格式无效')
 slug=urllib.parse.quote(doi,safe='/')
 out={'doi':doi,'time':stamp(),'url':'https://doi.org/'+slug,'support':'未核实。题录或相似文字无法单独证明论断。'}
 for kind,url in [('Crossref','https://api.crossref.org/works/'+slug),('OpenAlex','https://api.openalex.org/works/https://doi.org/'+slug)]:
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'SPV-Review/2.0'}),timeout=10) as f:d=json.loads(f.read(4000000))
   if kind=='Crossref':
    m=d['message'];out[kind]=dict(title=m.get('title'),match=m.get('DOI','').casefold()==doi.casefold(),abstract=re.sub('<[^>]*>','',m.get('abstract',''))[:5000],update=m.get('update-to',[]))
   else:
    idx=d.get('abstract_inverted_index') or {}
    out[kind]=dict(title=d.get('title'),retracted=d.get('is_retracted'),abstract=' '.join(w for i,w in sorted((i,w) for w,seq in idx.items() for i in seq))[:5000],open_access=d.get('open_access'))
  except Exception as ex:out[kind]='未取得资料 · '+type(ex).__name__
 return out
def references(hist,v):
 out=[]
 for k,p in hist.paths.items():
  if ext(p) not in ('bib','ris'):continue
  raw=decode(hist.get(v['files'][k]))[0]
  for part in re.split(r'(?m)(?=^@[\w]+\s*\{|^TY  - )',raw):
   if not part.strip():continue
   m=re.search(r'@\w+\s*{\s*([^,\s]+)',part);d=re.search(r'10\.\d{4,9}/[-A-Za-z0-9._;()/+:]+',part)
   out.append(dict(key=m[1] if m else str(len(out)+1),s=part[:2500],doi=d[0].rstrip('.,;') if d else '',k=k))
 return out
def pick(root,paths):
 out=[]
 for p in paths:
  p=Path(p).resolve(strict=True)
  if p.is_dir():
   for q in sorted(p.rglob('*')):
    if any(x.startswith('.') or x.lower() in ('outputs','_history','node_modules','build','backups','private') for x in q.relative_to(p).parts):continue
    if q.is_file() and q.resolve()==q and ext(q) in TYPES and ext(q) not in ('zip','py','js','r','json','xml','yaml'):out.append(q)
  elif ext(p)=='zip':
   z=safezip(p.read_bytes());dest=root/'imports'/sha(p.read_bytes())[:24]
   for name in z.namelist():
    q=dest/name
    if ext(q) in TYPES and ext(q)!='zip' and not name.endswith('/'):
     require(q.resolve()==q and q.is_relative_to(dest),'压缩包路径错误')
     if not q.exists():put(q,z.read(name))
     out.append(q)
  elif ext(p) in TYPES:out.append(p)
  if p.is_file() and ext(p) in ('md','tex'):
   def include(src):
    for name in re.findall(r'\\(?:input|include|includegraphics)(?:\[.*?\])?\{([^}]+)\}|!\[[^\]]*\]\(([^)]+)\)',decode(src.read_bytes())[0]):
     ref=name[0] or name[1]
     if Path(ref).anchor or ':' in ref or '\x00' in ref:continue
     q=(src.parent/ref).resolve()
     if not q.suffix:q=q.with_suffix('.tex')
     if q.is_relative_to(p.parent) and q.is_file() and q not in out and ext(q) in ('tex',*IMAGE):
      out.append(q)
      if ext(q)=='tex':include(q)
   include(p)
 out=list(dict.fromkeys(out));require(out and len(out)<=500 and sum(p.stat().st_size for p in out)<=1024**3,'请指定 1–500 份受支持文件，总大小不超过 1 GB')
 return out
def home_for(paths):return SPACE/'desks'/hkey(dump([str(p) for p in paths]))
def export(h,name,b):
 p=h.home/'exports'/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]+'-'+Path(name).name);put(p,b);return str(p)
def converted(h,p):
 dest=h.home.resolve()/'exports'/(uuid.uuid4().hex[:8]+'.docx');dest.parent.mkdir(exist_ok=True)
 import pythoncom,win32com.client
 pythoncom.CoInitialize()
 try:
  word=win32com.client.DispatchEx('Word.Application')
  try:
   word.AutomationSecurity=3;word.Visible=False;word.DisplayAlerts=0;was=word.Options.UpdateLinksAtOpen;word.Options.UpdateLinksAtOpen=False
   doc=word.Documents.Open(str(p),ReadOnly=True,AddToRecentFiles=False,ConfirmConversions=False,Visible=False)
   try:doc.SaveAs2(str(dest),FileFormat=16,AddToRecentFiles=False)
   finally:doc.Close(False)
  finally:
   if 'was' in locals():word.Options.UpdateLinksAtOpen=was
   word.Quit(False)
 finally:pythoncom.CoUninitialize()
 return str(dest)
def file_panel():
 import json
 html=(HERE/'files_panel.html').read_text('utf8')
 body=(HERE/'files_logic.js').read_text('utf8').replace('/* STEPS */',(HERE/'steps.js').read_text('utf8'))
 body=body.replace('/* EXTRA */','\n'.join((HERE/f).read_text('utf8') for f in ['popover.js','desk21.js','chart21.js']))
 return (HERE/'files_panel.js').read_text('utf8').replace('/* PANEL_HTML */',json.dumps(html,ensure_ascii=False)).replace('/* PANEL_JS */',body).replace('</script','<\\/script')
class Desk:
 def __init__(self,paths,folder=None,service=None):
  self.h=h=History(paths,folder or home_for(paths));self.service=service
  self.jobs={};self.pool=concurrent.futures.ThreadPoolExecutor(4);self.slots={};self.setup=None
  self.options=h.meta('options',[]);self.notes=h.meta('notes',[])
  self.busy=set()
  for note in self.notes:note.setdefault('status','待办')
 def legacy(self):
  if not self.service:return []
  out=[]
  for receipt in (self.service.dir/'backups').glob('*/receipt.json'):
   if receipt.is_symlink() or receipt.parent.is_symlink():continue
   try:
    info=json.loads(receipt.read_bytes())
    if info.get('status')!='success':continue
    for k,p in self.h.paths.items():
     if self.service.root/info['file']!=p:continue
     old=receipt.parent/p.name
     if not old.is_file() or old.is_symlink():continue
     b=old.read_bytes()
     if sha(b)!=info['base']:continue
     out.append(dict(id='old'+self.h.blob(b),k=k,base=1,title='部分历史 · '+info['at']+' · '+p.name,partial=True))
   except (KeyError,ValueError,OSError,TypeError):continue
  return list({x['id']+x['k']:x for x in out}.values())
 def foreign(self):
  if not self.service:return []
  out=[];h=self.h;vs=h.versions()
  for entry in self.service.listing():
   if not entry['count']:continue
   t=self.service.read(entry['id'])
   if t.get('note_only'):continue
   for k,p in h.paths.items():
    if p!=self.service.root/t['file']:continue
    v=next((v for v in reversed(vs) if v['files'][k]==t['base']),None)
    if not v:continue
    for o in t['options']:
     out.append(dict(id='ext'+o['id'],base=v['id'],k=k,key='*',title=o['agent']+' · '+o['title'],before=t['before'],new=o['after'],external=True,offset=t.get('offset',0),rid=t['id'],oid=o['id']))
  return out
 def view(self,k,ident,page=0,ocr=False):
  h=self.h;vs=h.versions();opt=None
  partial=str(ident).startswith('old')
  if partial:
   require(any(o['k']==k and o['id']==ident for o in self.legacy()),'旧记录不匹配');legacy_key=ident[3:];ident=1
  if not str(ident).isdigit():
   opt=next(o for o in self.options+self.foreign() if o['id']==ident)
   require(opt['k']==k,'此候选属于另一个文件');ident=opt['base']
  v=vs[int(ident)-1];b=h.get(v['files'][k]);e=ext(h.paths[k])
  if partial:b=h.get(legacy_key)
  if opt:
   if opt.get('blob'):b=h.get(opt['blob'])
   elif opt.get('external'):
    import selection_map as sm
    t=self.service.read(opt['rid'])
    b=(sm.markdown_splice if self.service.mode=='markdown' else sm.splice)(t,b,opt['new'])
   else:b=replace(b,e,opt['key'],opt['new'])
  rows=blocks(b,e,page,ocr)
  terms=h.meta("terms","")
  with h.tx() as c:translations={k[2:]:json.loads(v) for k,v in c.execute("select k,data from meta where k like 'tr%'")}
  if e in ('md','markdown','tex','txt','rst','qmd','typ'):
   parts=re.split(r'((?:\r?\n[ \t]*){2,})',decode(b)[0]);offset=0;offsets={}
   for i,s in enumerate(parts):
    offsets[str(i)]=offset;offset+=len(s.encode('utf-16-le'))//2
  from collections import Counter
  counts=Counter(r['s'] for r in rows)
  for i,r in enumerate(rows):
   legacy=hkey(dump([k,r['s'],rows[i-1]['s'][-60:] if i else '',rows[i+1]['s'][:60] if i+1<len(rows) else '',terms]))
   # Unique prose survives adjacent edits. Repeated passages retain context.
   unique=counts[r['s']]==1 and e in ('tex','md','markdown','txt','rst','typ','qmd')
   r['tid']=hkey(dump(['stable-v1',k,r['s'],terms])) if unique else legacy
   tid=r['tid']
   if unique and legacy in translations and tid not in translations:
    with h.tx() as c:c.execute('insert or ignore into meta values(?,?)',('tr'+tid,dump(translations[legacy])))
    translations[tid]=h.meta('tr'+tid,'')
   r['translation']=translations.get(tid,'')
   r['reused']=bool(r['translation'] and unique)
   if 'offsets' in locals():r['offset']=offsets.get(r['id'])
  return rows,b,v
 def one(self,d):
  rows,b,v=self.view(d['k'],d['base'],d.get('page',0),d.get('ocr',False))
  if d['key']=='*':return decode(b)[0],b
  r=next((r for r in rows if r['id']==d['key']),None)
  require(r is not None,'对象已变化');return r['s'],b
 def write(self,base,changes,label,origin,steps=()):
  h=self.h
  if self.service:
   if self.service.mode=='latex':
    from revisions import revision_log,append_events,now
    require(origin.get('action') in ('restore','undo','redo'),'仅允许恢复已记录源版本')
    for k in changes:
     p=h.paths[k];require(self.service.source(p.relative_to(self.service.root).as_posix())==p,'主源路径已变化')
    prev=h.current();require(prev['id']==base,'版本已变化')
    with revision_log(self.service.root/'outputs'/'revision_ledger.jsonl') as log:
     v=h.commit(base,changes,label,origin)
     events=[]
     for k in changes:
      f=h.paths[k].relative_to(self.service.root).as_posix()
      events.append(dict(event_type='revision',event_id='restore-'+uuid.uuid4().hex,date=now()[:10],actor='author',target_type='document',file=f,source_file=f,section=f,from_version=prev['files'][k],to_version=v['files'][k],anchor=dict(quote='',prefix='',suffix=''),before_snippet='',after_snippet='',reason_tag=label,trigger=label,why=label))
     try:append_events(log,events)
     except Exception as ex:raise ValueError('文件已恢复且本机版本已记录，项目回执追加失败，请核对，勿重复提交') from ex
    if self.service.on_merge:self.service.on_merge(v)
    return v
   require(self.service.mode=='markdown' and len(changes)==1,'请在原审阅看板按主源规则采纳，历史可先导出')
   k,b=next(iter(changes.items()))
   v=h.current();require(v['id']==base,'版本已变动')
   def write_snapshot(i,data):
    result=self.service.save_markdown(dict(base=v['files'][i],text=decode(data)[0].replace('\r\n','\n').replace('\r','\n')),snapshot=data,reason=label)
    if result.get('warning'):self.history_warning=result['warning']
   return h.commit(base,changes,label,origin,writer=write_snapshot,steps=steps)
  return h.commit(base,changes,label,origin,steps=steps)
 def task(self,jid,d,profile,stop):
  import platform_io as windows_io
  job=self.jobs[jid];clock=time.monotonic;start=clock()
  try:
   import md_viewer
   from proposal_server import model
   with self.slots.setdefault(profile['provider'],threading.Semaphore(2)):
    require(not stop.is_set(),'已停止');windows_io.local_task.stop=stop
    def preview(value):
     job.setdefault('first',round(clock()-start,3));job.update(draft=value,seq=job.get('seq',0)+1)
    windows_io.local_task.preview=preview
    job.update(status='生成中',queue=round(clock()-start,3))
    data=model(dict(before=d['before'],prefix='',suffix='',rounds=[d['request']],options=[],translation=d.get('translate'),note_only=d.get('reviewOnly'),terms=d['termsPreview'] if d.get('translate') and 'termsPreview' in d else self.h.meta('terms','')),profile,mode='latex' if d.get('reviewOnly') else 'markdown')
    require(not stop.is_set(),'已停止')
    with self.h.lock:
     if d.get('reviewOnly'):
      job.update(analysisResult='\n\n'.join(o['after'] for o in data['options']))
     elif d.get('fragment'):
      value=data['options'][0]['after']
      require(isinstance(value,str) and value.strip(),'未取得有效译文')
      job.update(translation=value)
     elif d.get('translate'):
      require(self.h.capture('其他应用修改')['id']==d['base'],'原文已变化，未写入译文')
      require(self.h.meta('tr'+d['tid'],'')==d.get('previous',''),'人工译文已变化，未覆盖')
      if 'termsPreview' in d:require(self.h.meta('terms','')==d['termsPreview'],'术语表已变化，未覆盖')
      translated=data['options'][0]['after']
      require(isinstance(translated,str) and translated.strip(),'译文为空，请重试')
      if d.get('previous'):self.h.set('previous-translation-'+d['tid']+'-'+str(time.time_ns()),d['previous'])
      self.h.set('tr'+d['tid'],translated)
     else:
      for x in data['options']:
       new=x['after']
       if d.get('selection'):new=d['full'].replace(d['selection'],new,1)
       self.options.append(dict(id='c'+uuid.uuid4().hex[:12],title=job['label']+' · '+x['title'],why=x['why'],new=new,before=d['full'],base=d['base'],k=d['k'],key=d['key'],note=d.get('note')))
      self.h.set('options',self.options)
     job.update(status='完成')
  except Exception as ex:job.update(status='未完成 · '+str(ex)[:130])
  finally:
   windows_io.local_task.stop=None;windows_io.local_task.preview=None;job.pop('draft',None);job['seconds']=round(clock()-start,3)
   if job.get('fragment') and stop.is_set():self.jobs.pop(jid,None)
 def api(self,d):
  h=self.h;act=d['act'];k=d.get('k','0');p=h.paths[k];e=ext(p);base=d.get('base',1)
  if act=='checkpoint':return h.mark(base,d.get('cursorSeq'))
  if act=='ping':
   ctrl=h.meta('cursor')
   return {'head':ctrl['version'],'seq':ctrl['seq'],'count':len(self.options)+(sum(x['count'] for x in self.service.listing()) if self.service else 0)}
  if act.startswith('native-'):
   import native21
   with h.lock:return native21.api(self,d)
  if act.startswith('proof-'):
   import paper21
   return paper21.api(self,d)
  if act.startswith('chart-'):
   import chart21
   with h.lock:return chart21.api(self,d)
  if act=='refs':return research.refs(h,h.versions()[int(base)-1])
  if act=='asset':return research.resolve_asset(self,d)
  if act=='resolve-title':return audit23.find(d['title'],d.get('year',''))
  if act=='zotero':return research.zotero(d['doi'].lower())
  if act in ('evidence','deep'):
   if d.get('requireCurrent'):require(h.capture('其他应用修改')['id']==base,'版本已变化，请重新预览')
   v=h.versions()[int(base)-1]
   if act=='evidence':result=research.evidence(h,v,d)
   else:
    import open24
    doi=(d.get('doi') or '').lower();result=lookup(doi) if doi else dict(doi='',time=stamp())
    open24.resolve(result,d,self)
    title=d.get('title','')
    if title and any(isinstance(result.get(x),dict) and result[x].get('title') and re.sub(r'\W','',title.lower()) not in re.sub(r'\W','',str(result[x]['title']).lower()) for x in ['Crossref','OpenAlex']):result['status']='题名可能不符，请核对 DOI'
    audit23.inspect(result,title,d.get('claim',''))
   h.set('proofcheck'+hkey(dump([v['files'],d.get('claim'),d.get('doi'),d.get('openURL'),d.get('title'),act])),result)
   return result
  if act=='open-page':
   import open24
   return open24.page(self,d)
  if act=='lookup':
   result=lookup(d['doi']);h.set('verify'+hkey(dump([d['doi'],base,k,d.get('key')])),result);return result
  if act=='convert':
   require(os.name=='nt' and e in ['rtf','doc','odt'],'转换需要 Windows 桌面 Word');return dict(path=converted(h,p))
  if act=='alignment':
   x=self.view(k,d['base'],d.get('page',0))[0]
   y=self.view(d['other'],d['base'],0)[0]
   return align([r for r in x if r['s'] and not r.get('ro')],[r for r in y if r['s'] and not r.get('ro')])
  if act=='models':
   import providers
   if d.get('refresh'):providers.refresh()
   return providers.catalog()
  if act in ('pick-client','detect-clients','set-clients'):
   from client_setup import Setup
   if not self.setup:self.setup=Setup()
   return self.setup.handle(act,d)
  if act=='fragment-info':return dict(terms=h.meta('terms',''))
  if act=='fragment-start':
   import providers
   src=d.get('preview')
   require(isinstance(src,str) and 0<len(src.strip())<=60000 and len(src)<=60000,'请选择 1 至 60000 个字符')
   require(d.get('termsPreview')==h.meta('terms',''),'术语表已变化，请重新核对')
   rows=providers.profiles(d['profiles'])
   require(len(rows)==1 and re.fullmatch('[a-f0-9-]{36}',d['id']),'选择一个模型并重新提交')
   uid=d['id'];jid=uid+'-0'
   with h.lock:
    require(uid not in self.busy,'选文已提交')
    self.busy.add(uid)
    profile=rows[0];profile['stream']=True;stop=threading.Event()
    self.jobs[jid]=dict(fragment=True,status='排队中',label=profile['provider'],stop=stop)
    self.pool.submit(self.task,jid,dict(fragment=True,translate=True,before=src,request='只翻译所选文字',termsPreview=d['termsPreview']),profile,stop)
   return {}
  if act=='fragment-result':
   job=self.jobs.get(d['id'],{}).copy()
   require(job.get('fragment'),'此选文翻译已结束')
   result={k:job[k] for k in ('status','draft','seconds','translation') if k in job}
   if 'seconds' in result:self.jobs.pop(d['id'],None)
   return result
  if act=='jobs':return {k:{a:b for a,b in v.copy().items() if a!='stop'} for k,v in list(self.jobs.items()) if not v.get('fragment')}
  if act=='stop':
   j=self.jobs.get(d['id'])
   if j:
    j['stop'].set()
    if j.get('fragment') and 'seconds' in j:self.jobs.pop(d['id'],None)
   return {}
  with h.lock:
   if act=='math':
    from latex2mathml.converter import convert
    return {s:convert(s) for s in d['expr'][:200] if len(s)<2000 and not re.search(r'\\(?:href|url|style|html|class|include|input)',s)}
   if act=='state':
    v=h.capture('其他应用修改')
    # Reconstruct the state of linked notes after recovery, also after a crash between save and event.
    versions,controls=h.snapshot();v=versions[controls["version"]-1];active=[set()]
    for v0 in versions:
     u=active[v0.get('parent') or 0].copy();o=v0.get('origin') or {};action=o.get('action')
     if o.get('note'):u.add(o['note'])
     if action=='restore':u=active[o['n']].copy()
     if v0.get('legacyOf'):u=active[v0['legacyOf']].copy()
     elif action in ('undo','redo'):u^=active[o['n']]^active[o['n']-1]
     active.append(u)
    for n in self.notes:
     if n.get('manual_at')==v['id']:continue
     if any((z.get('origin') or {}).get('note')==n['id'] for z in versions):
      n['status']='已执行' if n['id'] in active[v['id']] else '待办'
    return dict(version=v['id'],windowsOffice=(os.name=='nt'),files={i:dict(path=str(f),name=f.name,e=ext(f)) for i,f in h.paths.items()},versions=versions,controls=controls,options=self.options+self.foreign()+self.legacy(),notes=self.notes,terms=h.meta('terms',''),home=str(h.home),refs=research.refs(h,v),locked=bool(self.service and self.service.mode!='markdown'))
   if act=='compare':
    a,b=d['a'],d['b'];page=d.get('page',0)
    x,xb,_=self.view(k,a,page,d.get('ocr',False));y,yb,v=self.view(k,b,page,d.get('ocr',False)) if a!=b else (x,xb,None)
    pairs=[]
    def add(i,j):
     u=x[i] if i!=None else dict(s='');w=y[j] if j!=None else dict(s='')
     pairs.append(dict(a=u,b=w,changes=diff(u['s'],w['s']),trans=diff(u.get('translation',''),w.get('translation','')),changed=u['s']!=w['s'] or u.get('img')!=w.get('img')))
    for op,i,j,m,n in difflib.SequenceMatcher(None,[r['s'] or r['id'] for r in x],[r['s'] or r['id'] for r in y],autojunk=False).get_opcodes():
     for z in range(max(j-i,n-m)):add(i+z if i+z<j else None,m+z if m+z<n else None)
    return dict(rows=pairs,raw=decode(yb)[0] if e in TEXT else None)
   if act=='plot':
    src=d['source'];sp=h.paths[src];require(ext(sp) in ('csv','tsv') and e=='svg','请从 SVG 图件关联 CSV 或 TSV')
    source=h.versions()[base-1]['files'][src];raw=decode(h.get(source))[0]
    vals=list(csv.reader(io.StringIO(raw),delimiter='\t' if ext(sp)=='tsv' else ','))
    i,j=int(d['x']),int(d['y']);require(i>=0 and j>=0 and len(vals)>2,'坐标列或行数不符')
    pts=[(float(a[i]),float(a[j])) for a in vals[1:] if a];require(all(math.isfinite(f) for pt in pts for f in pt),'坐标值缺失或无穷')
    xs,ys=zip(*pts);x0,x1,y0,y1=min(xs),max(xs),min(ys),max(ys)
    require(x0<x1 and y0<y1,'坐标范围为零')
    line=' '.join(f'{90+580*(u-x0)/(x1-x0):.3f},{350-290*(v-y0)/(y1-y0):.3f}' for u,v in pts)
    graphic=f'<svg xmlns="http://www.w3.org/2000/svg" width="720" height="430" viewBox="0 0 720 430"><rect width="720" height="430" fill="white"/><g font-size="16"><text x="20" y="27">{html.escape(vals[0][j])}</text><path d="M90 60V350H670" stroke="black" fill="none"/><polyline points="{line}" stroke="#126964" stroke-width="2" fill="none"/><text x="350" y="414">{html.escape(vals[0][i])}</text>'
    for n in range(6):
     graphic+=f'<text x="78" y="{355-58*n}" text-anchor="end">{y0+(y1-y0)*n/5:.5g}</text><text x="{90+116*n}" y="376" text-anchor="middle">{x0+(x1-x0)*n/5:.5g}</text>'
    graphic+='</g></svg>'
    opt=dict(id='c'+uuid.uuid4().hex[:12],k=k,base=base,key='0',title='数据重绘 · '+sp.name,why='按原行顺序连接，未插值或拟合。来源 SHA256 '+source,before=decode(h.get(h.versions()[base-1]['files'][k]))[0],new=graphic,data_hash=source)
    self.options.append(opt);h.set('options',self.options);return opt
   if act=='terms':h.set('terms',d['text']);return {}
   if act=='translation':
    old=h.meta('tr'+d['tid'],'')
    if 'previous' in d:require(d['previous']==old,'译文已更新，请重新打开')
    if 'base' in d and 'previous' in d:
     require(h.capture('其他应用修改')['id']==base,'原文已变化，请重新打开')
     require(h.meta('terms','')==d.get('termsPreview',''),'术语表已变化，请重新打开')
    h.set('previous-translation-'+d['tid']+'-'+str(time.time_ns()),old)
    h.set('tr'+d['tid'],d['text']);return {}
   if act=='note':
    self.notes.append(dict(id=uuid.uuid4().hex,reviewOnly=bool(d.get('reviewOnly')),k=k,key=d['key'],base=base,s=d['text'],quote=d['quote'],region=d.get('region'),page=d.get('page',0),points=d.get('points') or [],status='待办'));h.set('notes',self.notes);return {}
   if act=='resolve':
    n=next(n for n in self.notes if n['id']==d['id']);n['status']=d['status'];n['manual_at']=base;h.set('notes',self.notes);return {}
   if act=='batch':
    require(base==h.current()['id'],'版本已变')
    import providers
    calls=[]
    for row in d['items']:
     note=next(n for n in self.notes if n['id']==row['note'])
     require(note['base']==base and note['status']=='待办','请核对批注状态')
     pts=note.get('points') or [note]
     request=note['s']+'\n仅参考以下关联位置，不修改它们。\n'+'\n'.join(x['quote'] for x in pts[:-1])
     call=dict(act='generate',note=note['id'],request=request,base=base,k=note['k'],key=note['key'],page=note.get('page',0),selection=note['quote'],preview=note['quote'],profiles=row['profiles'],stream=d.get('stream'),id=d['id']+note['id'])
     if note.get('reviewOnly'):call['reviewOnly']=True
     else:
      full=self.one(call)[0];require(full.count(note['quote'])==1,'批注目标不唯一，请重新定位')
     providers.profiles(call['profiles']);calls.append(call)
    for call in calls:self.api(call)
    return {}
   if act=='generate':
    import providers
    if d.get('translate'):
     require(h.capture('其他应用修改')['id']==base,'原文已变化，已停止翻译')
     if 'termsPreview' in d:require(h.meta('terms','')==d['termsPreview'],'术语表已变化，请重新核对')
    profiles=providers.profiles(d['profiles']);q=d.get('selection','')
    if d.get('reviewOnly'):
     require(not d.get('translate') and isinstance(q,str) and 0<len(q)<=60000,'请核对分析选文')
     full=q
    else:full,b=self.one(d)
    require(not q or full.count(q)==1,'选文存在多处，请选完整段落')
    require(d.get('preview')==(q or full),'预览与发送文字不一致，请重新选择')
    if d.get('translate'):
     require(h.meta('tr'+d['tid'],'')==d.get('previous',''),'已有译文已变化，请重新预览')
     rows,_,_=self.view(k,base,d.get('page',0))
     require(any(r['id']==d['key'] and r['tid']==d.get('tid') for r in rows),'译文基准已变化')
    uid=d['id'];require(uid not in self.busy,'已提交');self.busy.add(uid)
    for i,profile in enumerate(profiles):
     profile['stream']=d.get('stream') is True
     jid=uid+'-'+str(i);stop=threading.Event()
     self.jobs[jid]=dict(status='排队中',stop=stop,label=' · '.join(profile[t] for t in ['provider','model','effort']),base=base)
     self.pool.submit(self.task,jid,dict(d,full=full,before=q or full),profile,stop)
    return {}
   if act=='find':
    query=d['query'].strip();require(query,'请输入查询内容')
    matches=[]
    for i,path in h.paths.items():
     if ext(path) not in TEXT+OFFICE+['pdf']:continue
     raw=h.get(h.versions()[base-1]['files'][i])
     if ext(path)=='pdf':
      import pdf_backend as pymupdf
      with pymupdf.open(stream=raw,filetype='pdf') as doc:
       for pi,pg in enumerate(doc):
        for block in pg.get_text('blocks'):
         if query.lower() in block[4].lower():matches.append(dict(k=i,key='',page=pi,label=f'{path.name} · P{pi+1}',s=block[4][:600]))
     else:
      for r in blocks(raw,ext(path)):
       if query.lower() in r['s'].lower():matches.append(dict(k=i,key=r['id'],page=0,label=path.name+' '+r.get('label',''),s=r['s'][:600]))
    return matches[:100]
   if act=='export':
    v=h.versions()[int(base)-1];b=h.get(v['files'][k]);name=p.name
    if d.get('word'):
     require(e=='docx' and base>1,'请先修改一个 Word 段落')
     require(v.get('parent'),'当前版本没有上一版')
     old=h.get(h.versions()[(v.get('origin') or {}).get('saveBase',v['parent'])-1]['files'][k])
     require(old!=b,'此版本未修改 Word')
     if (v.get('origin') or {}).get('native'):
      import native21
      clean=native21.clean_session(old,b)
      return dict(path=export(h,'审阅-'+name,b),clean=export(h,'本次清洁-'+name,clean))
     before={r['id']:r for r in blocks(old,e)}
     review=old
     for r in blocks(b,e):
      if r['s']!=before[r['id']]['s']:review=replace(review,e,r['id'],r['s'],'SPV · '+v['label'][:48])
     return dict(path=export(h,'审阅-'+name,review),clean=export(h,'本次清洁-'+name,b))
    if d.get('annotated'):
     require(e=='pdf','仅支持 PDF')
     import pdf_backend as pymupdf
     with pymupdf.open(stream=b,filetype='pdf') as doc:
      count=0
      for n in self.notes:
       if n['k']!=k or not n['region'] or not n['key'].startswith('page'):continue
       pg=doc[int(n['key'][4:])];x,y=n['region'];pt=(pg.rect.width*x,pg.rect.height*y)
       pg.add_text_annot(pt,n['s']);count+=1
      require(count,'请先点选原页位置并保存批注')
      b=doc.tobytes();name='批注-'+name
    if d.get('pdf'):
     require(e=='pdf','请选择 PDF')
     name=p.stem+'.md';import pdf_backend as pymupdf
     with pymupdf.open(stream=b,filetype='pdf') as doc:
      b='\n\n'.join('## P'+str(i+1)+'\n\n'+pg.get_text() for i,pg in enumerate(doc)).encode()
    return dict(path=export(h,name,b))
   if act in ('undo','redo','restore'):
    require(h.capture('其他应用修改')['id']==base,'版本已变化，请刷新历史版本')
    ctrl=h.controls()
    require(d.get('cursorSeq')==ctrl['seq'],'历史位置已变，请刷新后重试')
    n=d['n'];changes=h.target(act,n)
    label={'undo':'撤销至','redo':'重做至','restore':'恢复'}[act]+' V'+str(n)
    if d.get('confirm') is not True:return dict(files=[str(h.paths[i]) for i in changes])
    self.history_warning=None
    self.write(base,changes,label,dict(action=act,n=n,cursorSeq=ctrl['seq']))
    return dict(controls=h.controls(),warning=self.history_warning)
   if act=='save':
    require(not self.service or self.service.mode=='markdown','请返回原看板采纳')
    require(d.get('confirm') is True,'请确认写入')
    label='手动修改';origin=dict(key=d['key'])
    if d.get('option'):
     o=next(o for o in self.options if o['id']==d['option'])
     require(o['base']==base and o['key']==d['key'] and o['k']==k and o['new']==d['text'],'候选与基准不符')
     label='采纳 '+o['title'];origin.update(option=o['id'],note=o.get('note'),data_hash=o.get('data_hash'))
    old,b=self.one(d)
    require(old==d['before'],'内容已变化')
    output=replace(b,e,d['key'],d['text'])
    from timeline import microsteps
    steps=[]
    if not d.get('option') and d.get('ops'):
     norm=lambda x:x.replace('\r\n','\n').replace('\r','\n')
     def encode_step(t):
      try:return replace(b,e,d['key'],t)
      except (ValueError,IndexError,SyntaxError):return None
     inter=microsteps(norm(old),d['text'],d['ops'],encode_step)
     steps=h.prepare_steps(k,inter)
     if d['ops'][-1][-1] in ('输入','粘贴','删除','剪切','替换','换行','格式','拖放'):origin['operation']=d['ops'][-1][-1]
    v=self.write(base,{k:output},label,origin,steps)
    if origin.get('note'):
     for n in self.notes:
      if n['id']==origin['note']:n.update(status='已执行',version=v['id'])
     h.set('notes',self.notes)
    return v
   if act=='picture':
    require(e in ('jpg','jpeg','png') and d.get('confirm') is True and not self.service,'仅支持独立位图')
    b=base64.b64decode(d['value'],validate=True);image(b,e)
    from PIL import Image
    require(Image.open(BytesIO(b)).format==('PNG' if e=='png' else 'JPEG'),'请保持图片格式')
    return self.write(base,{k:b},'更换图片',dict(source=d['source']))
   raise ValueError('未识别的操作')

def serve(paths,auto=True):
 from filehub import launch
 return launch(paths,auto)
if __name__=='__main__':
 args=[x for x in sys.argv[1:] if x!='--no-open']
 if not args:
  import tkinter as tk
  from tkinter import filedialog
  win=tk.Tk();win.withdraw();args=filedialog.askopenfilenames(title='选择稿件及相关资料，可多选')
  win.destroy()
 if args:serve(args,'--no-open' not in sys.argv)
