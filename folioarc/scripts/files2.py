"""Native object readers and narrowly scoped editors. No macros, scripts or external relationships are run."""
import io,os,re,zipfile,base64,time,copy,csv,math,html,contextlib,subprocess,sys
from pathlib import Path
from timeline import *
from io import BytesIO
TEXT='md markdown tex txt bib ris csv tsv html htm svg py r yaml json xml qmd rst typ js'.split()
IMAGE='png jpeg jpg svg'.split()
OFFICE='docx xlsx pptx'.split()
TEX_EXTRAS='cls sty bst bbl aux'.split()
TYPES=TEXT+OFFICE+IMAGE+TEX_EXTRAS+['pdf','doc','rtf','odt','zip']
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
X='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
P='{http://schemas.openxmlformats.org/presentationml/2006/main}'
def ext(p):return p.suffix[1:].lower()
def data(b,t):return 'data:'+t+';base64,'+base64.b64encode(b).decode()
def safezip(b):
 z=zipfile.ZipFile(BytesIO(b))
 require(len(z.infolist())<=10000 and sum(x.file_size for x in z.infolist())<=512*1024**2,'压缩包超过安全读取上限')
 seen=set()
 for x in z.infolist():
  path=x.filename.replace('\\','/').rstrip('/')
  require(path and all(s and s not in ('.','..') and not re.search(r'[:*?"<>|]|[. ]$|^(?:con|prn|aux|nul|com\d|lpt\d)(?:\.|$)',s,re.I) for s in path.split('/')) and path.casefold() not in seen and not x.flag_bits&1 and x.external_attr>>28!=10,'不支持的压缩包条目或重名文件')
  seen.add(path.casefold())
 return z
def xml(b):
 from lxml import etree as et
 require(b'<!DOCTYPE' not in b.upper(),'不支持 DTD')
 return et.fromstring(b,et.XMLParser(resolve_entities=False,no_network=True))
def packed(b,patch):
 out=BytesIO()
 with safezip(b) as z,zipfile.ZipFile(out,'w') as w:
  for n in z.namelist():w.writestr(n,patch[n] if n in patch else z.read(n),compress_type=zipfile.ZIP_DEFLATED)
 return out.getvalue()
def row(i,s,label='',**kw):return dict(id=str(i),s=s,label=label,**kw)
def image(b,e):
 if e=='svg':
  xml(b);return data(b,'image/svg+xml')
 from PIL import Image
 im=Image.open(BytesIO(b));require(im.width*im.height<40000000,'图片像素过多');im.thumbnail((1200,1000))
 out=BytesIO();im.save(out,'PNG');return data(out.getvalue(),'image/png')
def office(b,e,change=None,author=None):
 from lxml import etree as E
 z=safezip(b);rows=[];patch={}
 def add(key,nodes,lab,para=None):
  s=''.join(t.text or '' for t in nodes)
  if not s:return
  rows.append(row(key,s,lab))
  if not change or change[0]!=key:return
  new=change[1];require('\n' not in new and '\r' not in new and new,'原生段落请逐段修改')
  require(not any(a.tag in (W+'ins',W+'del',W+'moveTo',W+'moveFrom') for t in nodes for a in t.iterancestors()),'该段含其他作者未决修订，请先在 Word 处理')
  if e=='docx':
   require(para.find('.//'+W+'fldChar') is None and all(t.getparent().getparent() is para for t in nodes),'含域或嵌套对象，请在 Word 编辑')
   require(all(len([q for q in t.getparent() if q.tag!=W+'rPr'])==1 for t in nodes),'复杂混合文本请在 Word 编辑')
  import difflib
  spans=[];start=0
  for t in nodes:spans.append((start,start+len(t.text or '')));start=spans[-1][1]
  pieces=[[] for t in nodes]
  for op,i,j,k,l in difflib.SequenceMatcher(None,s,new,autojunk=False).get_opcodes():
   for h,(a,c) in enumerate(spans):
    if min(c,j)>max(a,i):pieces[h].append(('same' if op=='equal' else 'del',s[max(i,a):min(c,j)]))
    if k<l and op in ('replace','insert') and (a<=i<c or i==c==len(s) and h==len(nodes)-1):pieces[h].append(('ins',new[k:l]))
  for node,parts in zip(nodes,pieces):
   if not author or e!='docx':
    node.text=''.join(t for op,t in parts if op!='del');node.set('{http://www.w3.org/XML/1998/namespace}space','preserve');continue
   r=node.getparent()
   for op,t in parts:
    q=copy.deepcopy(r);n=q.find(W+'t');n.text=t;n.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    if op=='same':r.addprevious(q);continue
    if op=='del':n.tag=W+'delText'
    rev=E.Element(W+op,{W+'author':author,W+'id':str(uuid.uuid4().int%2000000000),W+'date':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())})
    rev.append(q);r.addprevious(rev)
   para.remove(r)
 if e=='docx':
  name='word/document.xml';doc=xml(z.read(name))
  for i,p in enumerate(doc.iter(W+'p')):
   ids=','.join(x.get(W+'id','') for x in p.iter(W+'commentRangeStart'))
   add(str(i),[x for x in p.iter(W+'t') if next(x.iterancestors(W+'p')) is p],('表格 · ' if next(p.iterancestors(W+'tc'),None) is not None else '')+'段落 '+str(i+1)+(' · 批注 '+ids if ids else ''),p)
  if 'word/comments.xml' in z.namelist():
   for n in xml(z.read('word/comments.xml')).iter(W+'comment'):rows.append(row('note'+n.get(W+'id'),''.join(t.text or '' for t in n.iter(W+'t')),'批注 '+n.get(W+'id')+' · '+n.get(W+'author',''),ro=True))
  patch[name]=E.tostring(doc,encoding='UTF-8',xml_declaration=True)
 elif e=='pptx':
  for name in sorted(z.namelist()):
   if not re.fullmatch('ppt/slides/slide[0-9]+.xml',name):continue
   doc=xml(z.read(name))
   for i,p in enumerate(doc.iter(A+'p')):
    shape=next((a for a in p.iterancestors() if a.tag in (P+'sp',P+'graphicFrame')),None)
    obj=shape.find('.//'+P+'cNvPr') if shape is not None else None
    add(name+'#'+str(i),list(p.iter(A+'t')),Path(name).stem+' · '+(obj.get('name') if obj is not None else '')+' · '+str(i+1))
   if change and change[0].startswith(name+'#'):patch[name]=E.tostring(doc,encoding='UTF-8',xml_declaration=True)
 else:
  strings=[''.join(t.text or '' for t in s.iter(X+'t')) for s in xml(z.read('xl/sharedStrings.xml')).iter(X+'si')] if 'xl/sharedStrings.xml' in z.namelist() else []
  wb=xml(z.read('xl/workbook.xml'))
  rels={r.get('Id'):r.get('Target') for r in xml(z.read('xl/_rels/workbook.xml.rels'))}
  for sheet in wb.iter(X+'sheet'):
   path=rels[sheet.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')];name=path.lstrip('/') if path.startswith('/') else 'xl/'+path
   doc=xml(z.read(name))
   for c in doc.iter(X+'c'):
    addr=sheet.get('name')+'!'+c.get('r');t=c.get('t','n');v=c.findtext(X+'v','');f=c.find(X+'f')
    if f is not None:v='='+(f.text or '')
    elif t=='s':v=strings[int(v)]
    elif t=='inlineStr':v=''.join(a.text or '' for a in c.iter(X+'t'))
    rows.append(row(addr,v,addr,ro=f is not None or t not in ('n','s','inlineStr')))
    if change and change[0]==addr:
     require(not rows[-1]['ro'],'公式请在 Excel 内修改')
     v=change[1]
     if t=='n':
      require(math.isfinite(float(v)),'数值无效');c.find(X+'v').text=v
     else:
      for q in list(c):
       if q.tag in (X+'v',X+'is'):c.remove(q)
      c.set('t','inlineStr');E.SubElement(E.SubElement(c,X+'is'),X+'t').text=v
     patch[name]=E.tostring(doc,encoding='UTF-8',xml_declaration=True)
     calc=wb.find(X+'calcPr')
     if calc is None:calc=E.SubElement(wb,X+'calcPr')
     calc.set('fullCalcOnLoad','1');patch['xl/workbook.xml']=E.tostring(wb,encoding='UTF-8',xml_declaration=True)
 if change:
  require(any(x['id']==change[0] and not x.get('ro') for x in rows),'对象不可写')
  result=packed(b,patch);require(safezip(result).testzip() is None,'文件验证失败');return result
 for n in z.namelist():
  if re.match(r'^(?:word|ppt|xl)/media/',n) and ext(Path(n)) in IMAGE:
   rows.append(row(n,'',n,img=image(z.read(n),ext(Path(n))),ro=True))
  if re.search('/charts/chart[0-9]+.xml$',n):rows.append(row(n,' · '.join(x.text for x in xml(z.read(n)).iter() if x.tag.endswith('}f') and x.text),n,ro=True))
 return rows
def pdf(b,page=0,ocr=False,scale=2.6):
 import pdf_backend as fitz
 with fitz.open(stream=b,filetype='pdf') as doc:
  p=doc[page];pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale))
  rows=[row('page'+str(page),'',f'第 {page+1} / {len(doc)} 页',img=data(pix.tobytes(),'image/png'),pages=len(doc),ro=True)]
  for i,(x,y,r,s,t,*rest) in enumerate(p.get_text('blocks',sort=True)):
   if t.strip():rows.append(row(str(page)+'#'+str(i),t.strip(),f'P{page+1} · {int(x)}, {int(y)}',box=[x,y,r,s],ro=True))
  if ocr:
   from rapidocr_onnxruntime import RapidOCR
   if not hasattr(pdf,'reader'):pdf.reader=RapidOCR()
   result,_=pdf.reader(pix.tobytes())
   for i,(box,t,conf) in enumerate(result or []):
    rows.append(row(str(page)+'ocr'+str(i),t,f'OCR · {conf:.1%} 请核对',box=[[u/scale for u in pt] for pt in box],ro=True))
  return rows
def blocks(b,e,page=0,ocr=False):
 if e in OFFICE:return office(b,e)
 if e=='pdf':return pdf(b,page,ocr)
 if e in IMAGE:return [row(0,decode(b)[0] if e=='svg' else '',e.upper(),img=image(b,e),ro=e!='svg')]
 if e in TEX_EXTRAS:return [row(0,decode(b)[0],'编译依赖 · '+e,ro=True)]
 if e not in TEXT:return [row(0,'请转换到独立 DOCX 副本，核对格式与域。',e.upper(),ro=True)]
 s,enc=decode(b)
 if e in ('html','htm'):
  return [row(i,html.unescape(t),'HTML 文本') for i,t in enumerate(re.split('(<[^>]*>)',s)) if i%2==0 and t.strip() and not re.search(r'<(?:script|style)\b',s,re.I)]
 if e in ('csv','tsv'):
  return [row(f'{i}:{j}',t,f'R{i+1} C{j+1}') for i,r in enumerate(csv.reader(io.StringIO(s),delimiter='\t' if e=='tsv' else ',')) for j,t in enumerate(r)]
 return [row(i,v) for i,v in enumerate(re.split(r'((?:\r?\n[ \t]*){2,})',s)) if i%2==0 and v.strip()]
def replace(b,e,key,new,author=None):
 require(isinstance(new,str) and '\x00' not in new,'文本无效')
 if e in OFFICE:return office(b,e,(key,new),author)
 require(e in TEXT,'请修改源文件或导出副本')
 s,enc=decode(b);nl='\r\n' if '\r\n' in s else '\n'
 new=new.replace('\r\n','\n').replace('\n',nl)
 if key=='*' or e=='svg':s=new
 elif e in ('html','htm'):
  parts=re.split('(<[^>]*>)',s);require(int(key)%2==0,'不是文本');parts[int(key)]=html.escape(new);s=''.join(parts)
 elif e in ('csv','tsv'):
  sep='\t' if e=='tsv' else ',';a=list(csv.reader(io.StringIO(s),delimiter=sep));i,j=map(int,key.split(':'))
  require(not re.match(r'^\s*[=+@]',new),'不插入可执行公式')
  a[i][j]=new;r=io.StringIO();csv.writer(r,delimiter=sep,lineterminator=nl).writerows(a);s=r.getvalue()
 else:
  parts=re.split(r'((?:\r?\n[ \t]*){2,})',s);parts[int(key)]=new;s=''.join(parts)
 if e=='svg':xml(s.encode())
 return s.encode(enc)
