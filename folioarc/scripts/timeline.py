"""Content addressed local project history. Only files explicitly registered at open time."""
import hashlib,json,os,time,uuid,threading,sqlite3,contextlib,difflib,re
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
 if not ok:raise ValueError(msg)
def stamp():return time.strftime('%Y-%m-%d %H:%M:%S')
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 q=p.with_name('.'+uuid.uuid4().hex+'.part')
 try:
  with q.open('xb') as w:w.write(b);w.flush();os.fsync(w.fileno())
  os.replace(q,p)
 finally:q.unlink(missing_ok=True)
def dump(x):return json.dumps(x,ensure_ascii=False)
def decode(b):
 for enc in ('utf-8-sig' if b.startswith(b'\xef\xbb\xbf') else 'utf-8','utf-16' if b.startswith((b'\xff\xfe',b'\xfe\xff')) else 'gb18030'):
  try:
   s=b.decode(enc)
   if s.encode(enc)==b and '\x00' not in s:return s,enc
  except UnicodeError:pass
 raise ValueError('不支持此文本编码，请另存 UTF-8 副本')
def inverse(before,after,now):
 a,c=decode(before)[0],decode(after)[0];s,enc=decode(now)
 def span(i,j):
  for n in (80,24,8,4,2,1):
   u,v=max(0,i-n),min(len(c),j+n);key=c[u:v]
   if key and c.count(key)==1 and s.count(key)==1 and (i==0 or u<i) and (j==len(c) or v>j):
    pos=s.index(key)+i-u;return pos,pos+j-i
  raise ValueError('修改重叠或位置不唯一，请打开对应两版对照后手动合并')
 changes=[]
 for op,i,j,k,l in difflib.SequenceMatcher(None,c,a,autojunk=False).get_opcodes():
  if op!='equal':
   x,y=span(i,j);changes.append((x,y,a[k:l]))
 end=len(s)
 for x,y,t in reversed(changes):
  require(y<=end,'修改重叠');s=s[:x]+t+s[y:];end=x
 return s.encode(enc)
def microsteps(before,after,ops,encode):
 # Web controls address the text in UTF-16 code units, including astral symbols.
 if not ops:return []
 require(isinstance(ops,list) and len(ops)<=20000,'操作记录无效，请拆分保存')
 raw=before.encode('utf-16-le')
 for j,item in enumerate(ops):
  require(isinstance(item,list) and len(item)==4,'编辑信息异常')
  pos,deleted,inserted,kind=item
  require(type(pos)==int and 0<=2*pos<=len(raw) and isinstance(deleted,str) and isinstance(inserted,str),'编辑位置无效')
  i=pos*2;old=deleted.encode('utf-16-le');end=i+len(old)
  require(raw[i:end]==old and '\x00' not in inserted,'撤销记录与原文不一致，未保存')
  raw=raw[:i]+inserted.encode('utf-16-le')+raw[end:]
  text=raw.decode('utf-16-le')
  if j<len(ops)-1:
   yield kind if kind in ('输入','粘贴','删除','剪切','替换','换行','格式','拖放') else '编辑',encode(text)
 require(text==after,'编辑记录不完整，已保留草稿')

class History:
 def __init__(self,paths,home):
  self.paths={str(i):Path(p).resolve() for i,p in enumerate(paths)}
  self.home=Path(home);self.home.mkdir(parents=True,exist_ok=True)
  self.lock=threading.RLock();self.db=self.home/'history.sqlite';self.store=self.home/'objects'
  with self.tx() as c:
   c.executescript('CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, data TEXT);CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,data TEXT);')
   ids=dump(list(map(str,self.paths.values())))
   c.execute('insert or ignore into meta values(?,?)',('files',ids))
   require(c.execute("select data from meta where k='files'").fetchone()[0]==ids,'工作区文件列表变动，请重新打开')
   c.execute('CREATE TABLE IF NOT EXISTS navigation(seq INTEGER PRIMARY KEY,source INTEGER,destination INTEGER,action TEXT,at TEXT)')
   c.execute('create table if not exists milestones(id integer primary key, number integer unique)')
   if not c.execute("select 1 from meta where k='major_schema'").fetchone():
    c.execute('insert or ignore into milestones select id,id from versions')
    c.execute("insert into meta values('major_schema','1')")
   # Old databases have a linear revision log. Keep its raw rows and blobs unchanged.
   if not c.execute("select 1 from meta where k='cursor'").fetchone():
    last=c.execute('select coalesce(max(id),0) from versions').fetchone()[0]
    c.execute("insert into meta values('cursor',?)",(dump(dict(version=last,redo=[],seq=0)),))
  self.recover();self.capture('打开时发现外部改动')
 @contextlib.contextmanager
 def tx(self):
  with self.lock,contextlib.closing(sqlite3.connect(self.db,timeout=20)) as c:
   with c:
    c.execute('begin immediate');yield c
 def meta(self,k,default=None):
  with self.tx() as c:
   row=c.execute('select data from meta where k=?',(k,)).fetchone()
   return json.loads(row[0]) if row else default
 def set(self,k,v):
  with self.tx() as c:c.execute('insert or replace into meta values(?,?)',(k,dump(v)))
 def read(self,k):
  p=self.paths[k];require(p.resolve()==p and p.is_file(),'文件已移动');return p.read_bytes()
 def blob(self,b):
  h=sha(b);p=self.store/h
  if not p.exists():put(p,b)
  return h
 def get(self,h):
  require(re.fullmatch('[0-9a-f]{64}',h),'对象编号无效')
  import zlib
  p=self.store/h
  b=p.read_bytes() if p.is_file() else zlib.decompress((self.store/(h+'.z')).read_bytes());require(sha(b)==h,'存档校验失败');return b
 def _cursor(self,c):
  return json.loads(c.execute("select data from meta where k='cursor'").fetchone()[0])
 def _advance(self,c,cur,dest,action,redo):
  seq=cur['seq']+1
  c.execute('insert into navigation values(?,?,?,?,?)',(seq,cur['version'],dest,action,stamp()))
  c.execute("update meta set data=? where k='cursor'",(dump(dict(version=dest,redo=redo,seq=seq)),))
 def _rows(self,c):
  rows=[];seen={};pins=dict(c.execute('select id,number from milestones'))
  for (raw,) in c.execute('select data from versions order by id'):
   v=json.loads(raw);i=v['id']
   require(i==len(rows)+1,'历史索引不连续，已停止写入')
   if 'parent' not in v:
    v['parent']=i-1 or None
    # An old undo-of-undo may repeat an already saved state. Skip the alias on the active path.
    key=tuple(sorted(v['files'].items()))
    if (v.get('origin') or {}).get('action') in ('undo','redo') and key in seen:
     v['parent']=seen[key]['parent'];v['legacyOf']=seen[key]['id']
    else:seen[key]=v
   v['major']=pins.get(i)
   ancestor=v['parent']
   v['priorMajor']=(ancestor if rows[ancestor-1]['major'] else rows[ancestor-1]['priorMajor']) if ancestor else None
   v['tag']='V'+str(v['major']) if v['major'] else '草稿 #'+str(i)
   rows.append(v)
  return rows
 def versions(self):
  with self.tx() as c:return self._rows(c)
 def current(self):
  with self.tx() as c:
   cur=self._cursor(c)
   return self._rows(c)[cur['version']-1]
 def snapshot(self):
  with self.tx() as c:
   vs=self._rows(c);cur=self._cursor(c);i=cur['version']
   return vs,dict(version=i,seq=cur['seq'],undo=vs[i-1]['parent'],redo=cur['redo'][-1] if cur['redo'] else None,total=len(vs),major=vs[i-1]['major'],tag=vs[i-1]['tag'],count=sum(bool(v['major']) for v in vs),
       undoLabel=self._describe(vs[i-1]),redoLabel=self._describe(vs[cur['redo'][-1]-1]) if cur['redo'] else None)
 def _describe(self,v):
  o=v.get('origin') or {}
  if o.get('action')=='accept' or o.get('option'):return '采纳 AI 建议'
  if o.get('action')=='restore':return '恢复整版'
  return o.get('operation') or v['label']
 def controls(self):return self.snapshot()[1]
 def _pin(self,c,i):
  c.execute('insert or ignore into milestones select ?,coalesce(max(number),0)+1 from milestones',(i,))
 def mark(self,base,seq):
  with self.lock:
   with self.tx() as c:
    cur=self._cursor(c)
    require(cur['version']==base and cur['seq']==seq,'当前内容已变化，请刷新后再存为版本')
    require(not c.execute("select 1 from meta where k='pending'").fetchone(),'存在未完成写入')
    v=self._rows(c)[base-1]
    require(all(sha(self.read(k))==h for k,h in v['files'].items()),'其他窗口已修改文件，请刷新后重试')
    if not v['major']:
     self._pin(c,base)
     self._advance(c,cur,base,'mark',cur['redo'])
   return dict(controls=self.controls())
 def prepare_steps(self,k,steps):
  import zlib
  out=[]
  for name,b in steps:
   if b is None:continue
   h=sha(b);z=self.store/(h+'.z')
   if not (self.store/h).exists() and not z.exists():put(z,zlib.compress(b,1))
   out.append((name,k,h))
  return out
 def _path(self,c,prior,start,steps):
  batch=[]
  root=prior['id']
  for label,k,h in steps:
   if prior['files'][k]==h:continue
   v=dict(id=start+len(batch),parent=prior['id'],files=prior['files']|{k:h},change=[k],at=stamp(),label=label,origin=dict(action='step',saveBase=root))
   batch.append(v);prior=v
  return batch,prior['id']
 def capture(self,label,origin=None,steps=()):
  with self.tx() as c:
   require(not c.execute("select 1 from meta where k='pending'").fetchone(),'存在未完成写入，请重开工作区')
   cur=self._cursor(c)
   old=c.execute('select data from versions where id=?',(cur['version'],)).fetchone()
   last=json.loads(old[0]) if old else dict(id=0,files={})
   files={k:self.blob(self.read(k)) for k in self.paths}
   change=[k for k in files if files[k]!=last['files'].get(k)]
   if not change:return last
   i=c.execute('select coalesce(max(id),0)+1 from versions').fetchone()[0]
   batch,parent=self._path(c,last,i,steps)
   for step in batch:c.execute('insert into versions values(?,?)',(step['id'],dump(step)))
   if batch:origin=dict(origin or {},saveBase=last['id'])
   i+=len(batch)
   v=dict(id=i,parent=parent or None,files=files,change=change,label=label if old else '初始版本',origin=origin,at=stamp())
   c.execute('insert into versions values(?,?)',(i,dump(v)))
   if not old:self._pin(c,i)
   self._advance(c,cur,i,(origin or {}).get('action','save' if old else 'initial'),[])
   return v
 def recover(self):
  with self.tx() as c:
   row=c.execute("select data from meta where k='pending'").fetchone()
   if not row:return
   op=json.loads(row[0])
   for k,(a,b) in op.items():
    h=sha(self.read(k));require(h in (a,b),'中断后文件又被外部修改，已保留现场，请手动核对')
    if h==b:put(self.paths[k],self.get(a))
   c.execute("delete from meta where k='pending'")
 def target(self,action,n):
  vs,ctrl=self.snapshot()
  require(type(n) is int and 1<=n<=len(vs),'版本不存在')
  require(action=='restore' or (action in ('undo','redo') and ctrl[action]==n),'历史位置已变，请刷新后重试')
  head=vs[ctrl['version']-1]['files']
  return {k:self.get(h) for k,h in vs[n-1]['files'].items() if h!=head[k]}
 def commit(self,base,changes,label,origin=None,*,writer=None,steps=()):
  with self.lock:
   old=self.capture('外部修改');require(old['id']==base,'当前版本已变化，请刷新后对照')
   op={k:(old['files'][k],self.blob(b)) for k,b in changes.items() if sha(b)!=old['files'][k]}
   action=(origin or {}).get('action','save')
   moving=action in ('undo','redo')
   require(op or moving,'内容没有变化')
   with self.tx() as c:
    cur=self._cursor(c);vs=self._rows(c)
    require(cur['version']==base,'当前版本已变化，请刷新后对照')
    if origin and 'cursorSeq' in origin:require(cur['seq']==origin['cursorSeq'],'历史位置已变，请刷新重试')
    redo=list(cur['redo'])
    files=old['files']|{k:b for k,(a,b) in op.items()}
    if moving:
     dest=origin['n']
     if action=='undo':
      require(vs[base-1]['parent']==dest,'撤销目标已变化');redo.append(base)
     else:
      require(redo and redo.pop()==dest,'重做目标已变化')
     v=vs[dest-1]
     require(files==v['files'],'目标版本不完整，未写入')
    else:
     redo=[]
     batch,parent=self._path(c,old,len(vs)+1,steps)
     if batch:origin=dict(origin or {},saveBase=base)
     v=dict(id=len(vs)+1+len(batch),parent=parent,at=stamp(),label=label,origin=origin,change=list(op),files=files)
    c.execute('insert into meta values(?,?)',('pending',dump(op)))
   try:
    with self.tx() as c:
     require(self._cursor(c)==cur and c.execute("select data from meta where k='pending'").fetchone()==(dump(op),),'历史已被其他窗口更新')
     for k,(a,b) in op.items():
      require(sha(self.read(k))==a,'写入前文件已变化')
      if writer:writer(k,self.get(b))
      else:
       from platform_io import locked_update
       old_bytes=self.get(a)
       locked_update(self.paths[k],old_bytes,self.get(b))
     require(all(sha(self.read(k))==h for k,h in v['files'].items()),'写回核对失败')
     if not moving:
      for row in batch+[v]:c.execute('insert into versions values(?,?)',(row['id'],dump(row)))
      if action=='restore':self._pin(c,v['id'])
     self._advance(c,cur,v['id'],action,redo)
     c.execute("delete from meta where k='pending'")
   except BaseException:
    self.recover();raise
   return v
