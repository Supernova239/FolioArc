"""Read-only source snapshots and local reference previews for the integrated reader."""
import difflib,html,re,tempfile,uuid,threading
from pathlib import Path
from timeline import decode,require,sha,dump
def bibliography(renderer,source,main):
    meta={}
    root=renderer.root.resolve()
    for group in re.findall(r'\\bibliography\{([^}]+)\}',source):
        for raw in group.split(','):
            name=raw.strip()
            if not re.fullmatch(r'[\w./ -]+',name) or Path(name).anchor or '..' in Path(name).parts:continue
            if not name.endswith('.bib'):name+='.bib'
            for f in ((root/main).parent/name,root/name):
                if not f.resolve().is_relative_to(root) or f.is_symlink() or not f.is_file() or f.stat().st_size>16000000:continue
                for rec in re.split(r'(?m)(?=^\s*@\w+\s*[{(])',f.read_text('utf-8-sig',errors='replace')):
                    m=re.search(r'@\w+\s*[{(]\s*([^,]+),',rec)
                    if not m:continue
                    key=m[1].strip()
                    doi=re.search(r'(?i)\bdoi\s*=\s*[{"\s]*(?:https?://(?:dx\.)?doi.org/)?(10\.\d{4,9}/[-a-z0-9._;()/+:]+)',rec)
                    title=re.search(r'(?im)^\s*title\s*=\s*(.+?)(?:,\s*$|$)',rec)
                    row=dict(key=key,doi=doi[1].rstrip('.,;').lower() if doi else '',title=title[1].replace('{','').replace('}','').strip('" ') if title else '')
                    year=re.search(r'(?i)\byear\s*=\s*[{"]?(\d{4})',rec)
                    import open24
                    loc=re.search(r'(?im)\burl\s*=\s*[{"](https://[^}"\s]+)',rec)
                    if loc and (url:=open24.source(loc[1])):row['openURL']=url
                    row.update(year=year[1] if year else '',kind=rec.lstrip().split('{')[0].lower())
                    if key in meta and meta[key]!=row:row.update(ambiguous=True,doi='',openURL='')
                    meta[key]=row
                break
    return {str(n):meta.get(key,dict(key=key)) for key,n in renderer.refs.items()}

def baseline(desk):
    from projection import BASELINE
    if not BASELINE or desk.service.mode!='latex':return {}
    root=Path(BASELINE).resolve()
    if not root.is_dir() or root==desk.service.root:return {}
    paths={k:root/p.relative_to(desk.service.root) for k,p in desk.h.paths.items()}
    if any(not f.is_file() or f.resolve()!=f or f.stat().st_size>8000000 for f in paths.values()):return {}
    return {k:p.read_bytes() for k,p in paths.items()}
def lookup(desk,ident):
    h=desk.h;vs=h.versions();files={};part=None
    if str(ident)=='frozen':
        data=baseline(desk);require(data,'对照基线不可用');return data
    if str(ident).isdigit():base=int(ident)
    else:
        o=next((o for o in desk.foreign()+desk.legacy()+desk.options if o['id']==ident),None)
        require(o,'候选已更新，请重新选择')
        base=o['base'];k=o['k'];files[k]=desk.view(k,ident,0)[1]
        if o.get('partial'):part=k
    require(0<base<=len(vs),'未知版本')
    if part is not None:base=h.current()['id']
    for k,digest in vs[base-1]['files'].items():
        if k not in files:files[k]=h.get(digest)
    return files
def current_sections(desk,files):
    """Inline only registered bytes. No path supplied in a TeX document is opened."""
    import scan_project as scan
    svc=desk.service
    main=Path(svc.main_file)
    if main.suffix.lower()!='.tex':return disk_sections(desk,files)
    try:
        texts={}
        for k,p in desk.h.paths.items():
            b=files[k]
            if len(b)>scan.MAX_TEXT_READ_BYTES or b'\x00' in b[:4096]:return disk_sections(desk,files)
            texts[p.relative_to(svc.root)]=b.decode('utf8')
        def inline(p,seen):
            if p in seen or len(seen)>3 or p not in texts:return None
            out=[]
            for line in texts[p].splitlines():
                hit=scan.TEX_INCLUDE_RE.match(line)
                if hit:
                    name=hit[1].strip()
                    if Path(name).anchor or '..' in Path(name).parts:raise ValueError('non-local include')
                    choices=[name] if name.lower().endswith('.tex') else [name+'.tex',name]
                    sub=next((s for n in choices for q in (p.parent/n,Path(n))
                              if (s:=inline(q,seen|{p})) is not None),None)
                    if sub is not None:
                        out.extend(('',sub,''));continue
                out.append(line)
            return '\n'.join(out)
        raw=inline(main,set())
        if raw:return raw,scan.split_into_sections(raw)
    except (UnicodeError,ValueError,AttributeError):pass
    return disk_sections(desk,files)
def disk_sections(desk,files):
    import scan_project as scan
    svc=desk.service
    with tempfile.TemporaryDirectory(prefix='reader-snapshot-') as td:
        root=Path(td)
        for k,p in desk.h.paths.items():
            to=root/p.relative_to(svc.root);to.parent.mkdir(parents=True,exist_ok=True);to.write_bytes(files[k])
        main=root/svc.main_file
        require(main.is_file(),'主文件未登记')
        raw=scan.read_manuscript_text(root,main)
        require(raw,'不能还原正文')
        return raw,scan.split_into_sections(raw)
def catalog(desk):
    h=desk.h;v=h.capture('其他应用修改')
    labels={k:p.relative_to(desk.service.root).as_posix() for k,p in h.paths.items()}
    opts=[{k:o.get(k) for k in ('id','base','title','k','partial','external')} for o in desk.foreign()+desk.legacy()+desk.options]
    records,controls=h.snapshot()
    versions=[{k:r.get(k) for k in ('id','label','at','change','origin','parent','legacyOf','tag','major','priorMajor')} for r in records]
    if baseline(desk):
        from projection import BASELINE
        opts.insert(0,dict(id='frozen',title=Path(BASELINE).name,reference=True))
    return dict(version=controls['version'],files=labels,versions=versions,options=opts,controls=controls)
def sync_rows(cur,other):
    key=lambda item:(item[0],item[1])
    result={}
    for op,i,j,k,l in difflib.SequenceMatcher(None,list(map(key,cur)),list(map(key,other)),autojunk=False).get_opcodes():
        for step,item in enumerate(other[k:l]):
            slot=i+step if i+step<j else i if i==j else j-1
            result.setdefault(min(len(cur)-1,slot),[]).append(item)
    return result
def compare(desk,d):
    h=desk.h;v=h.capture('其他应用修改')
    require(v['id']==d['base'],'版本已变化，请重新选择')
    cf=lookup(desk,v['id']);a=lookup(desk,d['left']);b=lookup(desk,d['right'])
    if a==b and 'frozen' not in (d['left'],d['right']):return dict(rows=[],same=True)
    def lines(files):
        raw,sections=current_sections(desk,files)
        return raw,[(head,item,si,pi) for si,(head,ps) in enumerate(sections) for pi,item in enumerate(ps)]
    raw,cur=lines(cf)
    la=(raw,cur) if a==cf else lines(a)
    lb=(raw,cur) if b==cf else la if a==b else lines(b)
    require(cur,'缺少可对照正文')
    x=sync_rows(cur,la[1]);y=sync_rows(cur,lb[1])
    tex=desk.service.mode=='latex'
    if tex:
        from paper_reader import Prose,mathml
        renderer=Prose(desk.service.root,raw,getattr(desk,'reader_figures',[]))
    if tex and 'frozen' in [d['left'],d['right']]:
        from projection import BASELINE
        try:previous=Prose(Path(BASELINE),(lb if d['right']=='frozen' else la)[0],getattr(desk,'reader_figures',[]))
        except (ValueError,OSError):previous=None
    else:previous=None
    def rich(items,ident):
        if not tex:return []
        rendered=[]
        for head,s,si,pi in items:
            try:
                proc=previous if previous and ident=='frozen' else renderer
                proc.math=renderer.math
                rendered.append(proc.block(si,s)['html'])
            except (OSError,ValueError,IndexError):rendered.append('')
        return rendered
    rows=[]
    for i,(head,s,si,pi) in enumerate(cur):
        l=x.get(i,[]);r=y.get(i,[])
        if l==r==[cur[i]]:continue
        pair=dict(sec=si,idx=pi,cur=s)
        for side,values in [('a',l),('b',r)]:
            pair[side]='\n\n'.join(q[1] for q in values)
            pair[side+'Html']=''.join(rich(values,d['left' if side=='a' else 'right']))
            if values and values[0][0]!=head:pair[side+'Heading']=values[0][0]
        pair['changed']=pair['a']!=pair['b'] or pair.get('aHeading')!=pair.get('bHeading')
        rows.append(pair)
    if tex and renderer.math:
        converted=mathml(tuple(renderer.math))
        for r in rows:
            for f in ['aHtml','bHtml']:
                r[f]=re.sub(r'<ra-formula-(\d+)>',lambda m:converted[int(m[1])],r[f])
    # Preserve changes to preambles, invisible includes and appendices in the source disclosure.
    patches=[]
    for k,p in h.paths.items():
        if a[k]==b[k]:continue
        patch='\n'.join(difflib.unified_diff(decode(a[k])[0].splitlines(),decode(b[k])[0].splitlines(),n=1,lineterm=''))
        patches.append(dict(name=p.name,patch=patch or '编码或行尾有变更'))
    pictures=[]
    if previous and getattr(desk,'reader_figures',None):
        from projection import BASELINE
        import base64
        for fig in desk.reader_figures:
            name=fig.get('name','')
            if not re.match(r'(?i)^fig(?:ure)?[ _.-]*\d+.*\.png$',name):continue
            rel=Path(fig['rel_path'])
            if rel.is_absolute() or '..' in rel.parts or rel.name!=name:continue
            prior=Path(BASELINE).resolve()/rel;now=desk.service.root/rel
            if not all(f.is_file() and f.resolve()==f and f.stat().st_size<5000000 for f in (prior,now)):continue
            old=prior.read_bytes()
            if old==now.read_bytes() or not old.startswith(b'\x89PNG\r\n'):continue
            pictures.append(dict(name=name,label=fig.get('label'),src='data:image/png;base64,'+base64.b64encode(old).decode()))
            if len(pictures)>=15 or sum(len(z['src']) for z in pictures)>18000000:break
    oldrefs={}
    if previous:
        for hit in re.finditer(r'\\bibitem\{([^}]+)\}([\s\S]*?)(?=\\bibitem|\\end\{thebibliography\})',previous.bbl):
            key=hit[1];num=previous.refs.get(key)
            if num:
                v=' '.join(hit[2].replace(r'\newblock',' ').replace(r'\em ','').replace('{','').replace('}','').split())
                oldrefs[num]=dict(previous.metadata.get(num,{}),text=v,key=key)
    return dict(rows=rows,same=a==b and not pictures,patches=patches,pictures=pictures,oldrefs=oldrefs,
                oldlabels=previous.labels if previous else {})
def attached(desk,d):
    from files2 import pdf
    import research
    if d['act']=='reader-attach':
        import tkinter as tk
        from tkinter import filedialog
        ui=tk.Tk();ui.withdraw()
        try:name=filedialog.askopenfilename(parent=ui,title='选择要核对的本地文献 PDF',filetypes=[('PDF','*.pdf')])
        finally:ui.destroy()
        if not name:return {}
        p=Path(name)
        require(p.suffix.lower()=='.pdf' and p.stat().st_size<128*1024**2,'请选择小于 128 MiB 的 PDF')
        data=p.read_bytes()
        import pdf_backend as pymupdf
        with pymupdf.open(stream=data,filetype='pdf') as doc:require(doc.page_count and not doc.needs_pass,'无法读取文献')
        desk.reader_pdf=(sha(data),p.name,data)
    digest,name,data=getattr(desk,'reader_pdf',('','',None))
    if not data:return {}
    if d['act']=='reader-page':
        require(digest==d['digest'],'文献已切换，请重新核对')
        return pdf(data,int(d['page']))[0]
    if d['act']=='reader-evidence':
        from types import SimpleNamespace
        holder=SimpleNamespace(paths={'paper':Path(name)},get=lambda _:data)
        result=research.evidence(holder,{'files':{'paper':digest}},d)
        result['status']='已选文献 · '+name+' · '+result['status']
        return result
    return dict(name=name)
def handle(desk,d):
    act=d['act']
    if act=='reader-proof':
        import paper_reader
        from files2 import pdf
        page=d.get('page',0)
        require(type(page) is int and page>=0,'请输入有效页码')
        with desk.h.lock:
            path=paper_reader.inside(desk.service.root,paper_reader.PDF)
            data=path.read_bytes()
            digest=sha(data)
            last=getattr(desk,'proof_page',None)
            if last and last[:2]==(digest,page):return last[2]
            row=pdf(data,page)[0]
            result=dict(img=row['img'],pages=row['pages'],digest=digest)
            desk.proof_page=digest,page,result
            return result
    if act in ('reader-attach','reader-evidence','reader-page','reader-local'):return attached(desk,d)
    with desk.h.lock:
        if act=='reader-catalog':return catalog(desk)
        if act=='reader-diff':
            result=compare(desk,d)
            stamp=sha(dump(result).encode('utf8'))
            if d.get('seen')==stamp:return dict(unchanged=True,stamp=stamp)
            return dict(result,stamp=stamp)
        if act=='reader-pairs':
            v=desk.h.capture('其他应用修改')
            # Version, glossary and actual translation records determine every displayed row.
            with desk.h.tx() as c:tr=c.execute("select k,data from meta where k like 'tr%' order by k").fetchall()
            cachekey=sha(dump([v['id'],v['files'],desk.h.meta('terms',''),[list(r) for r in tr]]).encode('utf8'))
            saved=getattr(desk,'pair_cache',None)
            if saved and saved[0]==cachekey:return saved[1]
            rows=[]
            for k,p in desk.h.paths.items():
                if p.suffix.lower() not in ('.tex','.md','.markdown'):continue
                for row in desk.view(k,v['id'],0)[0]:
                    rows.append({**{f:row.get(f) for f in ['tid','id','s','translation','reused']},'k':k})
            result=dict(rows=rows,base=v['id'],terms=desk.h.meta('terms',''))
            desk.pair_cache=cachekey,result
            return result
    raise ValueError('未知阅读操作')
