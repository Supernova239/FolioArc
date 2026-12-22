"""Read-only citation/evidence and cross-reference resolution."""
from files2 import *
import urllib.request,urllib.parse,sqlite3
def doi_of(s):
 m=re.search(r'10\.\d{4,9}/[-A-Za-z0-9._;()/+:]+',s)
 return m[0].rstrip('.,;').lower() if m else ''
def title_of(s):
 m=re.search(r'(?im)(?:^\s*(?:TI|T1)  - |(?:^|[,\n])\s*title\s*=\s*[{"])([^"}\n]+)',s)
 return m[1].strip() if m else ''
def refs(h,v):
 found=[];order={};local=[];bykey={}
 for k,p in h.paths.items():
  extn=ext(p)
  if extn=='docx':
   try:
    for r in blocks(h.get(v['files'][k]),extn):
     m=re.match(r'\s*\[(\d+)\]\s+(.{6,})',r['s'])
     if m and (doi_of(m[2]) or re.search(r'\b(?:19|20)\d\d\b',m[2])):
      local.append((k,m[2],m[1]));bykey[k,m[1]]=r['id']
   except Exception:pass
  if extn not in ('tex','bib','ris','md','markdown','txt','bbl','aux'):continue
  s=decode(h.get(v['files'][k]))[0]
  for pos,chunk in enumerate(re.split(r'((?:\r?\n[ \t]*){2,})',s)):
   for num in re.findall(r'(?m)^\s*\[(\d+)\]\s+|@\w+\s*\{\s*([^,\s]+)|\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}',chunk):
    bykey[k,''.join(num)]=str(pos)
  if extn in ('bib','ris'):
   for rec in re.split(r'(?m)(?=^\s*@\w+\s*\{|^TY  - )',s):
    if not rec.strip():continue
    m=re.search(r'@\w+\s*\{\s*([^,\s]+)',rec)
    found.append((k,rec.strip(),m[1] if m else ''))
  else:
   order.update(dict(re.findall(r'\\bibcite\{([^}]+)\}\{\{?(\d+)',s)))
   for idx,m in enumerate(re.finditer(r'\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}([\s\S]*?)(?=\\bibitem|\\end\{thebibliography\}|\Z)',s),1):
    order.setdefault(m[1],str(idx));found.append((k,m[2],m[1]))
   for m in re.finditer(r'(?m)^\s*\[(\d+)\]\s+([^\n]{6,})',s):
    if doi_of(m[2]) or re.search(r'\b(?:19|20)\d\d\b',m[2]):local.append((k,m[2],m[1]))
 for k,s,n in local:order[n]=n
 result={}
 for k,s,key in local+found:
  doi=doi_of(s);identity=doi or ' '.join(s.lower().split())
  r=result.setdefault(identity,dict(key=key or str(len(result)+1),s=s[:3500],k=k,block='0' if ext(h.paths[k]) in TEX_EXTRAS else bykey.get((k,key),''),doi=doi,title=title_of(s),keys=[],numbers=[],ambiguous=False))
  if key and key not in r['keys']:r['keys'].append(key)
  if key in order and order[key] not in r['numbers']:r['numbers'].append(order[key])
  if title_of(s) and r['title'] and title_of(s).casefold()!=r['title'].casefold():r['ambiguous']=True
  if not r['title']:r['title']=title_of(s)
 return list(result.values())
def terms(s):
 s=re.sub(r'https?://\S+|\\cite\w*\{[^}]+\}|\[[\d, –-]+\]','',s.lower())
 tokens=set(re.findall(r'[a-z][a-z0-9_-]{2,}',s))-set('this that and was not the for have from with its were these are can only all'.split())
 for m in re.findall(r'[\u3400-\u9fff]+',s):tokens.update(m[i:i+2] for i in range(len(m)-1))
 return tokens
# Cross-language retrieval hints only. A hit is not evidence of entailment.
facets=[('雷达',r'雷达|\bradar\b'),('距离方位',r'距离[-–—\s]*方位|\brange[\s-]*azimuth|\bramaps?\b'),('检测',r'检测|\bdetect\w*'),('跟踪',r'跟踪|\btrack\w*'),('海面',r'海面|海上|\b(?:sea|maritime|marine)\b'),('分割',r'分割|\bsegment\w*'),('监督',r'监督|\bsupervis\w*'),('交并比',r'交并比|\b(?:g?iou|intersection over union)\b'),('边界框',r'边界框|外接框|\bbounding box\w*'),('卷积',r'卷积|\bconvol\w*')]
def concepts(s):return {key for key,pat in facets if re.search(pat,s,re.I)}
def identifiers(s):
 # Locate specific method names within mixed-language sentences. Exclude raw numbers.
 names=set()
 for token in re.findall(r'(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9_-]{2,}',s):
  if not re.search('[A-Z]',token[1:]):continue
  name=token.strip('-_').casefold()
  if re.fullmatch(r'[a-z]{3,}(?:19|20)\d{2}',name):names.add(name[:-4])
  if name not in {'the','and','for','pdf','http','https','doi','fig','etc'}:names.add(name)
 return names
def judge(claim,line):
 a,b=terms(claim),terms(line);score=len(a&b)/max(1,len(a))
 wanted=concepts(claim);found=concepts(line[:900])
 if wanted and len(wanted&found)>=2 and re.search(r'[\u3400-\u9fff]',claim):
  score=max(score,.75*len(wanted&found)/len(wanted))
 keys=identifiers(claim)
 named=[t for t in sorted(keys) if re.search(r'(?<![a-z0-9])'+re.escape(t)+r'(?![a-z0-9])',line[:900].casefold())]
 if named:score=max(score,min(.65,.32+.3*len(named)/len(keys)))
 if score<.12:return None
 neg=lambda s:bool(re.search(r'\b(?:no|not|without|never|failed|fails|cannot)\b|不|未|无|否定',s.lower()))
 nums=lambda s:set(re.findall(r'(?<![A-Za-z])[-+−]?\d+(?:\.\d+)?%?',re.sub(r'\[[\d, –-]+\]|\\cite\w*\{[^}]+\}','',s)))
 flags=[]
 if named:flags.append('术语命中 '+', '.join(named[:4])+'，另核论断')
 if wanted-found:flags.append('候选段未命中：'+'、'.join(sorted(wanted-found)))
 if neg(claim)!=neg(line):flags.append('否定词差异，核对其作用范围')
 if nums(claim) and nums(line) and not nums(claim)<=nums(line):flags.append('数值或单位需核对')
 if nums(claim) and not nums(line):flags.append('此处未找到对应数值')
 return dict(score=round(score,3),flags=flags,excerpt=line[:900])
def evidence(h,v,d):
 import pdf_backend as pymupdf
 items=[];claim=d['claim'].strip()[:3000];require(claim,'缺少待核原句')
 for k,p in h.paths.items():
  if ext(p)!='pdf' or d.get('source') and d['source']!=k:continue
  with pymupdf.open(stream=h.get(v['files'][k]),filetype='pdf') as doc:
   for j,pg in enumerate(doc):
    chunks=pg.get_text('blocks',sort=True)
    for idx,block in enumerate(chunks):
     t=' '.join(block[4].split())
     if idx+1<len(chunks) and len(t)<230 and re.search(r'\d',chunks[idx+1][4]) and chunks[idx+1][1]-block[3]<60:t+=' '+' '.join(chunks[idx+1][4].split())
     m=judge(claim,t)
     if m:items.append(dict(**m,k=k,page=j,label=f'{p.name} · P{j+1}',rect=block[:4],digest=v['files'][k]))
 items.sort(key=lambda x:-x['score'])
 return dict(items=items[:16],status='命中内容存在需核对项' if any(i['flags'] for i in items[:16]) else '候选原文，待人工判读' if items else '未找到可支持的片段',at=stamp())
def public_fulltext(doi,claim):
 require(doi and doi==doi_of(doi),'请输入有效 DOI')
 def get(url):
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'SPV/2.1'}),timeout=12) as f:
   b=f.read(12582913);require(len(b)<=12582912,'公开全文过大');return b
 path='https://www.ebi.ac.uk/europepmc/webservices/rest/'
 from lxml import etree as E
 sites={'pmed':'plosmedicine','pone':'plosone','pbio':'plosbiology','pgen':'plosgenetics','pcbi':'ploscompbiol','ppat':'plospathogens','pntd':'plosntds'}
 direct=re.fullmatch(r'10\.1371/journal\.(\w+)\.\d+',doi)
 if direct and direct[1] in sites:
  prefix='https://journals.plos.org/'+sites[direct[1]]+'/article'
  url=prefix+'?id='+doi;source=prefix+'/file?id='+doi+'&type=manuscript';pid='PLOS'
 else:
  result=json.loads(get(path+'search?query=DOI:'+urllib.parse.quote(doi,safe='/')+'&format=json'))['resultList']['result']
  records=[r for r in result if r.get('doi','').lower()==doi]
  if not records:return dict(status='没有匹配的公开全文题录')
  rec=records[0];pid=rec.get('pmcid','')
  if rec.get('isOpenAccess')!='Y' or not re.fullmatch(r'PMC\d+',pid):return dict(status='没有可读取的开放全文')
  source=path+pid+'/fullTextXML';url='https://pmc.ncbi.nlm.nih.gov/articles/'+pid+'/'
 root=E.fromstring(get(source),E.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
 require(any((n.text or '').strip().lower()==doi for n in root.findall('.//article-id')),'全文 DOI 不匹配')
 hits=[]
 for i,par in enumerate(root.findall('.//body//p')):
  s=' '.join(''.join(par.itertext()).split());m=judge(claim,s)
  if m:hits.append(dict(**m,label='正文段 '+str(i+1)))
 return dict(status='开放正文 · '+pid,fulltext=url,items=sorted(hits,key=lambda x:-x['score'])[:8])
def zotero(doi):
 require(doi and doi==doi_of(doi),'缺少 DOI')
 path=Path.home()/'Zotero'/'zotero.sqlite'
 require(path.is_file(),'没有找到本机默认 Zotero 数据库，可导入 RIS 或 BibTeX')
 with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
  db.execute('PRAGMA query_only=ON')
  rows=db.execute("""SELECT f2.fieldName,v2.value FROM itemData d JOIN fields f ON d.fieldID=f.fieldID JOIN itemDataValues v ON d.valueID=v.valueID JOIN itemData d2 ON d.itemID=d2.itemID JOIN fields f2 ON d2.fieldID=f2.fieldID JOIN itemDataValues v2 ON d2.valueID=v2.valueID WHERE f.fieldName='DOI' AND lower(v.value)=? AND f2.fieldName IN ('title','date','publicationTitle','DOI','abstractNote') LIMIT 30""",(doi,)).fetchall()
 return dict(items=rows,status='本地题录命中' if rows else '本地库未找到 DOI')
def resolve_asset(desk,d):
 h=desk.h;v=h.versions()[int(d['base'])-1];target=d['target'];kind=d['kind']
 files=[];direct=[];tables=[];n=int(d.get('number',0));label=d.get('label','')
 if ext(h.paths[d['k']])=='docx' and n>0:
  k=d['k'];blob=h.get(v['files'][k]);z=safezip(blob);doc=xml(z.read('word/document.xml'))
  if kind=='table':
   items=list(doc.iter(W+'tbl'))
   if n<=len(items):
    table=items[n-1];lines=['| '+' | '.join(''.join(t.text or '' for t in c.iter(W+'t')) for c in tr.findall(W+'tc'))+' |' for tr in table.findall(W+'tr')[:100]]
    key=next((str(i) for i,r in enumerate(doc.iter(W+'p')) if table in r.iterancestors()),'')
    return [dict(k=k,key=key,name='Word 表格 · 按顺序',s='\n'.join(lines)[:10000],table=True)]
  elif 'word/_rels/document.xml.rels' in z.namelist():
   rel={x.get('Id'):x.get('Target','') for x in xml(z.read('word/_rels/document.xml.rels')) if x.get('TargetMode')!='External'}
   ids=[x.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed') for x in doc.iter(A+'blip')]
   if n<=len(ids):
    name='word/'+rel.get(ids[n-1],'')
    if name in z.namelist() and name.startswith('word/media/') and ext(Path(name)) in IMAGE:
     return [dict(k=k,key=name,img=image(z.read(name),ext(Path(name))),name='Word 内嵌图 · 按顺序')]
 for k,p in h.paths.items():
  e=ext(p)
  if e in IMAGE or (e=='pdf' and target and p.name==target):
   files.append(k)
   if target and p.name.casefold()==Path(target).name.casefold():direct.append(k)
   elif n and re.search(r'(?:fig(?:ure)?|图)[ _.-]*0*'+str(n)+r'(?!\d)',p.stem,re.I):direct.append(k)
  if e in ('csv','tsv','xlsx') and kind=='table':tables.append(k)
  if e in ('md','tex','markdown','txt'):
   s=decode(h.get(v['files'][k]))[0]
   for m in re.finditer(r'\\begin\{(figure\*?|table\*?)\}([\s\S]*?)\\end\{\1\}',s):
    text=m[2]
    if label and '\\label{'+label+'}' in text:
     img=re.search(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}',text)
     if img:target=img[1];direct=[j for j,f in h.paths.items() if f.name==Path(target).name or f.stem==Path(target).stem]
     elif 'table' in m[1]:return [dict(k=k,key='',s=text[:4200],name=p.name,table=True)]
   if kind=='table' and k==d['k']:
    for i,m in enumerate(re.finditer(r'(?m)(?:^\s*\|.*\|\s*$\n?){2,}',s),1):
     if i==n:return [dict(k=k,key=next((r['id'] for r in blocks(h.get(v['files'][k]),e) if m[0].strip() in r['s']),''),s=m[0].strip()[:4200],name=p.name,table=True)]
   if n and k==d['k'] and kind=='image' and not target:
    pinned=re.findall(r'!\[(?:图|Fig(?:ure)?\.?)\s*0*'+str(n)+r'(?!\d)[^\]]*\]\(([^)]+)\)',s,re.I)
    if len(pinned)==1:target=pinned[0]
   if n and k==d['k'] and kind=='image' and not direct and not target:
    imgs=re.findall(r'!\[[^\]]*\]\(([^)]+)\)|\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}',s)
    if n<=len(imgs):target=next(t for t in imgs[n-1] if t)
 if kind=='table':files=tables
 if target:direct=[k for k in files if h.paths[k].name==Path(target).name or not Path(target).suffix and h.paths[k].stem==Path(target).stem]
 out=[]
 for k in (direct or files)[:24]:
  p=h.paths[k];item=dict(k=k,name=p.name,exact=len(direct)==1,table=kind=='table')
  if len(direct or files)==1 or k==d.get('select'):
   rows=blocks(h.get(v['files'][k]),ext(p))
   if kind=='table':item['s']='\n'.join(r['label']+'  '+r['s'] for r in rows[:160])
   else:item['img']=rows[0].get('img','')
  out.append(item)
 return out
