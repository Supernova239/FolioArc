"""Public PDF retrieval. Only public identifiers leave this machine; verify the first-page title."""
import urllib.request,urllib.parse,re,hashlib,threading,collections
from audit23 import norm
from timeline import require
allowed=('arxiv.org','openaccess.thecvf.com','proceedings.iclr.cc','www.mdpi.com','mdpi-res.com')
def safe(url):
    s=urllib.parse.urlsplit(url)
    return s.scheme=='https' and s.netloc in allowed and re.fullmatch('/[a-zA-Z0-9_.~/-]+',s.path) and '..' not in s.path and not s.query and not s.fragment
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        require(safe(newurl),'未跟随未登记来源的跳转')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def source(url):
    if not isinstance(url,str) or len(url)>1500:return ''
    try:
        if not url or not safe(url):return ''
    except ValueError:return ''
    if re.fullmatch(r'https://arxiv.org/(abs|pdf)/\d{4}\.\d{4,5}(v\d+)?(\.pdf)?',url):return url.replace('/abs/','/pdf/')
    if url.startswith('https://openaccess.thecvf.com/content') and url.endswith(('.html','.pdf')):return url.replace('/html/','/papers/').replace('.html','.pdf')
    if url.startswith('https://proceedings.iclr.cc/paper_files/paper/') and url.endswith('-Abstract-Conference.html'):return url.replace('/hash/','/file/').replace('-Abstract-Conference.html','-Paper-Conference.pdf')
    if url.startswith('https://proceedings.iclr.cc/paper_files/paper/') and url.endswith('-Paper-Conference.pdf'):return url
    if url.startswith(('https://www.mdpi.com/','https://mdpi-res.com/')) and url.endswith(('.pdf','/pdf')):return url
    return ''
def fetch(url):
    require(safe(url),'仅处理已登记的学术站点')
    req=urllib.request.Request(url,headers={'User-Agent':'SPV-Review/2.4 (open research fulltext)','Accept':'application/pdf'})
    with urllib.request.build_opener(Redirect()).open(req,timeout=14) as f:
        require(safe(f.url),'重定向待核')
        raw=f.read(24000001)
        require(raw.startswith(b'%PDF-') and len(raw)<=24000000,'未取得可用公开 PDF')
    return raw
def title_ok(title,text):
    a=norm(title)
    return len(a)>=8 and a in norm(text[:min(1400,500+len(str(title)))])
def extract(raw,title):
    import pdf_backend as pymupdf
    with pymupdf.open(stream=raw,filetype='pdf') as doc:
        require(not doc.needs_pass and 1<=len(doc)<=160,'PDF 不可核验')
        first=doc[0].get_text()
        require(title_ok(title,first),'题名未精确匹配，请核对首页 · '+ ' '.join(first[:165].split()))
        rows=[]
        for i,page in enumerate(doc):
            require(0<page.rect.width*page.rect.height<6000000 and max(page.rect.width,page.rect.height)<6000,'页面尺寸异常')
            for block in page.get_text('blocks'):
                s=' '.join(block[4].replace('-\n','').split())
                if i and re.fullmatch(r'(?i)(?:\d+\.?\s*)?(references|bibliography)',s):return rows
                if len(s)>=60:rows.append((i+1,s[:3600]))
                if len(rows)>=2400:return rows
        return rows
def match(rows,claim):
    import research
    out=[]
    claims=list(dict.fromkeys(x.strip() for x in claim.splitlines() if x.strip()))
    for j,s in enumerate(claims[:12]):
        hits=[]
        for p,txt in rows:
            m=research.judge(s,txt)
            if m:hits.append(dict(**m,label='引句 '+str(j+1)+' · PDF 第 '+str(p)+' 页',pdfPage=p,claimIndex=j+1))
        out.extend(sorted(hits,key=lambda x:-x['score'])[:max(1,6//len(claims))])
    return out
def resolve(result,d,desk=None):
    import research
    claim=d.get('claim','')[:3200];doi=result.get('doi','')
    if len(d.get('claim',''))>3200:result['partial']=True
    title=d.get('title','')
    if not title and isinstance(result.get('Crossref'),dict):title=(result['Crossref'].get('title') or [''])[0]
    if not title and isinstance(result.get('OpenAlex'),dict):title=result['OpenAlex'].get('title')
    oa=(result['OpenAlex'].get('open_access') or {}).get('oa_url') if isinstance(result.get('OpenAlex'),dict) else ''
    attempts=[]
    for u in dict.fromkeys([source(d.get('openURL','')),source(oa)]):
        if not u or not title:continue
        try:
            b=fetch(u);rows=extract(b,title)
            require(len(rows)>=3,'正文过少')
            if desk is not None:save(desk,b)
            result.update(fulltext=u,items=match(rows,claim),pdfDigest=hashlib.sha256(b).hexdigest(),status=('预印本' if 'arxiv.org' in u else '开放论文')+' · PDF 首页题名匹配，须核实版本',checkedBlocks=len(rows))
            claims=list(dict.fromkeys(x.strip() for x in claim.splitlines() if x.strip()))
            result['unmatched']=[n for n in range(1,len(claims)+1) if not any(m['claimIndex']==n for m in result['items'])]
            return
        except ImportError:attempts.append('请先安装文档扩展 Readers.cmd')
        except (OSError,ValueError,RuntimeError) as ex:attempts.append(str(ex)[:90] if isinstance(ex,ValueError) else type(ex).__name__)
    if doi:
        try:result.update(research.public_fulltext(doi,claim))
        except Exception:result['status']='未取得开放全文'
    if not result.get('fulltext'):
        result['status']=(result.get('status') or '未取得已验证全文')+' · '+('、'.join(attempts) if attempts else '需本地 PDF 或其他公开来源')

lock=threading.Lock()
def save(desk,b):
    with lock:
        if not hasattr(desk,'open_papers'):desk.open_papers=collections.OrderedDict()
        cache=desk.open_papers;k=hashlib.sha256(b).hexdigest()
        cache[k]=b;cache.move_to_end(k)
        while len(cache)>3:cache.popitem(last=False)
def page(desk,d):
    import files2
    with lock:data=getattr(desk,'open_papers',{}).get(d.get('digest'))
    require(data,'原页缓存已释放，请重新核对这篇文献')
    idx=int(d['page'])
    require(0<=idx<160,'无效页码')
    import pdf_backend as pymupdf
    with pymupdf.open(stream=data,filetype='pdf') as doc:
        require(idx<len(doc),'无效页码')
        rect=doc[idx].rect
        require(0<rect.width*rect.height<6000000 and max(rect.width,rect.height)<6000,'页面尺寸异常')
    return files2.pdf(data,idx)[0]
