"""Word edit sessions use isolated OOXML copies; import is an explicit reviewed version."""
from files2 import *
import difflib,hashlib,shutil,uuid
from lxml import etree as E
def summary(b):
 z=safezip(b);x=xml(z.read('word/document.xml'))
 count=lambda n:len(list(x.iter(W+n)))
 result=dict(bookmarks=count('bookmarkStart'),fields=count('fldChar')+count('fldSimple'),math=len(x.findall('.//{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath')),images=count('drawing'),tables=count('tbl'),comments=0,authors={},revisions=[])
 if 'word/comments.xml' in z.namelist():result['comments']=len(list(xml(z.read('word/comments.xml')).iter(W+'comment')))
 for n in x.iter():
  if n.tag not in [W+'del',W+'ins',W+'moveFrom',W+'moveTo']:continue
  author=n.get(W+'author','');result['authors'][author]=result['authors'].get(author,0)+1
  result['revisions'].append(dict(type=E.QName(n).localname,author=author,at=n.get(W+'date'),s=''.join(t.text or '' for t in n.iter() if t.tag in (W+'t',W+'delText'))[:300]))
 return result
def tracked(b):
 z=safezip(b)
 require('word/settings.xml' in z.namelist(),'缺少 Word 设置')
 require(not any(s.lower().endswith('vbaproject.bin') for s in z.namelist()),'宏文档须先另存无宏副本')
 doc=xml(z.read('word/settings.xml'))
 t=doc.find(W+'trackRevisions')
 if t is None:t=E.SubElement(doc,W+'trackRevisions')
 t.set(W+'val','true')
 return packed(b,{'word/settings.xml':E.tostring(doc,encoding='UTF-8',xml_declaration=True)})
def protect(p):
 require(p.exists() and p.resolve()==p and p.stat().st_nlink==1,'编辑副本路径发生变化')
def compare(a,b,e):
 rows1=blocks(a,e);rows2=blocks(b,e)
 def label(r):return r['s'] if not r.get('img') else '[图件 '+sha(r['img'].encode())[:10]+']'
 lines=list(difflib.unified_diff([label(x) for x in rows1],[label(x) for x in rows2],lineterm='',n=1))
 out=dict(diff='\n'.join(lines)[:18000],count=len(lines),warnings=[])
 if e=='docx':
  old=summary(a);now=summary(b);out.update(old=old,current=now)
  for f in ('bookmarks','fields','math','images','tables','comments'):
   if now[f]!=old[f]:out['warnings'].append(f+' · '+str(old[f])+' → '+str(now[f]))
  from collections import Counter
  if Counter(map(dump,old['revisions']))-Counter(map(dump,now['revisions'])):out['warnings'].append('旧作者修订已变更，需在 Word 中复核。')
 return out
def word_pdf(p,dest):
 require(os.name=='nt','Word 校样需要 Windows 桌面 Word')
 import pythoncom,win32com.client
 protect(p);z=safezip(p.read_bytes())
 require(not any(b'TargetMode="External"' in z.read(x) and b'oleObject' in z.read(x) for x in z.namelist() if x.endswith('.rels')),'含外部 OLE 对象，须人工导出')
 pythoncom.CoInitialize()
 try:
  app=win32com.client.DispatchEx('Word.Application')
  try:
   app.AutomationSecurity=3;app.Visible=False;app.DisplayAlerts=0
   prev=app.Options.UpdateLinksAtOpen;app.Options.UpdateLinksAtOpen=False
   doc=app.Documents.Open(str(p),Visible=False,ReadOnly=True,AddToRecentFiles=False,ConfirmConversions=False)
   try:
    doc.ExportAsFixedFormat(str(dest),17)
    return [dict(idx=i,page=int(para.Range.Information(3))-1,text=para.Range.Text.strip('\r\x07\t ')) for i,para in enumerate(doc.Paragraphs)]
   finally:doc.Close(False)
  finally:
   if 'prev' in locals():app.Options.UpdateLinksAtOpen=prev
   app.Quit(False)
 finally:pythoncom.CoUninitialize()
def api(desk,d):
 h=desk.h;act=d['act'];k=d['k'];base=int(d['base']);p=h.paths[k];e=ext(p);v=h.versions()[base-1]
 require(not desk.service and e in OFFICE,'请在「文件」中添加 Office 文档并打开其副本')
 state='office-session-'+k;session=h.meta(state);original=h.get(v['files'][k])
 if act=='native-status':return dict(active=session,summary=summary(original) if e=='docx' else {})
 if act=='native-start' or act=='native-resume':
  if act=='native-start':
   require(not session,'已有编辑副本，请先取回或保留后结束该轮')
   key=uuid.uuid4().hex;path=h.home/'office'/key/p.name
   blob=tracked(original) if e=='docx' else original
   put(path,blob);session=dict(id=key,path=str(path),base=base,hash=sha(blob),at=stamp());h.set(state,session)
  require(session,'未找到编辑会话')
  path=Path(session['path']);protect(path)
  require(path==h.home/'office'/session['id']/p.name,'工作副本路径异常')
  if d.get('launch') is True:
   if os.name=='nt':os.startfile(str(path))
   else:
    opener=shutil.which('open' if sys.platform=='darwin' else 'xdg-open')
    require(opener,'请在本机使用兼容的 Office 打开该副本')
    subprocess.Popen([opener,str(path)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  return session
 require(session and session['id']==d['session'] and d.get('confirm') is True,'请确认本次编辑会话')
 if act=='native-keep':
  h.set('office-archive-'+session['id'],session);h.set(state,None);return session
 require(session['base']==base and h.current()['id']==base,'基准版本已变化。请保留该副本，作为对照稿重新打开。')
 path=h.home/'office'/session['id']/p.name;protect(path);edited=path.read_bytes()
 require(sha(edited)!=session['hash'],'未发现已保存的改动，请在 Office 保存并关闭副本')
 if act=='native-preview':
  res=compare(original,edited,e);key=sha(edited);h.set('office-preview-'+session['id'],key)
  return dict(res,digest=key)
 require(act=='native-adopt' and sha(edited)==d.get('digest')==h.meta('office-preview-'+session['id']),'预览后文件已变化，请重新核对')
 v=desk.write(base,{k:edited},'原生编辑 · '+p.name,dict(native=session['id'],base=base))
 h.set('office-archive-'+session['id'],session);h.set(state,None)
 return v

def clean_session(original,edited):
 from collections import Counter
 a,b=map(safezip,(original,edited))
 changes={}
 msg='包含结构性修订、移动或原修订变化，请用普通导出保留原生审阅文件，并在 Word 中选择性接受改动。'
 def sig(n):
  return (n.tag,n.get(W+'author'),n.get(W+'date'),''.join(n.itertext()))
 def changeset(x):
  return [r for r in x.iter() if isinstance(r.tag,str) and r.tag.startswith(W) and (r.tag in [W+t for t in ('ins','del','moveFrom','moveTo')] or r.tag.endswith('Change'))]
 old=[f for f in a.namelist() if f.startswith('word/') and f.endswith('.xml')]
 for f in old:
  if f not in b.namelist():require(not changeset(xml(a.read(f))),msg)
 for f in b.namelist():
  if not f.startswith('word/') or not f.endswith('.xml'):continue
  if f in old and a.read(f)==b.read(f):continue
  prev=Counter(map(sig,changeset(xml(a.read(f))))) if f in old else Counter()
  tree=xml(b.read(f));allnodes=changeset(tree)
  require(not prev-Counter(map(sig,allnodes)),msg)
  newnodes=[]
  for n in allnodes:
   key=sig(n)
   if prev[key]:prev[key]-=1;continue
   par=n.getparent()
   require(n.tag in (W+'ins',W+'del') and par.tag in (W+'p',W+'hyperlink') and len(n)>0 and all(t.tag==W+'r' for t in n) and not any(t.tag in (W+'fldChar',W+'instrText',W+'drawing') for t in n.iter()) and len(changeset(n))==1,msg)
   newnodes.append(n)
  if not newnodes:continue
  for n in newnodes:
   par=n.getparent();i=par.index(n)
   if n.tag==W+'ins':
    for r in list(n):par.insert(i,r);i+=1
   par.remove(n)
  changes[f]=E.tostring(tree,encoding='UTF-8',xml_declaration=True)
 return packed(edited,changes) if changes else edited
