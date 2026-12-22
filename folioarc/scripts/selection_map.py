"""Resolve live paragraph ranges against the server snapshot. No generated text becomes a source pointer."""
from __future__ import annotations
from pathlib import Path
import re, hashlib

def ensure(ok,message):
    if not ok:raise ValueError(message)

def digest(b):return hashlib.sha256(b).hexdigest()
def lf(s):return s.replace('\r\n','\n')
def pieces(s):return re.split(r'\n[ \t]*\n(?:[ \t]*\n)*',lf(s))
LIMIT=None
# A formula/citation is indivisible, including its arguments, punctuation and line breaks.
OPAQUE=re.compile(r'\\begin\{equation\}[\s\S]*?\\end\{equation\}|(?<!\\)\$(?:\\.|[^$\\])+(?<!\\)\$|\\(?:cite\w*|ref|eqref|label|begin|end|textbf|emph|textit|texttt)\{[^{}]*\}|\\[A-Za-z]+(?:\{\})?|\\.|--|~')
def boundaries(tex):
    for m in OPAQUE.finditer(tex):yield m.start(),m.end()

def symbols(renderer,blocks):
    """Plain text and trusted local MathML for the same source atoms in the reader and proposal cards."""
    import html
    atoms={}
    for block in blocks:
        if block['kind']!='text':continue
        for m in OPAQUE.finditer(block['tex']):
            v=m[0]
            if v in atoms:continue
            if v.startswith(r'\begin{equation}'):
                atoms[v]=dict(kind='equation',html=renderer.prose(v))
            elif v.startswith('$'):
                atoms[v]=dict(kind='math',html=renderer.inline(v))
            elif v in (r'\begin{enumerate}',r'\end{enumerate}',r'\item'):
                atoms[v]=dict(kind='text',text='• ' if v==r'\item' else '')
            else:
                # This is always inserted as a text node, including any unfamiliar command.
                html_text=renderer.inline(v)
                if '<ra-formula-' in html_text:atoms[v]=dict(kind='math',html=html_text)
                else:atoms[v]=dict(kind='text',text=html.unescape(re.sub('<[^>]+>','',html_text)))
    return atoms

def ranges(review,ms,items,*,mode='latex'):
    from revisions import ALLOW,MAIN
    ensure(isinstance(items,list) and items,'请在正文中选择一句或连续多段。')
    blocks=[(s['id'],idx,p['reading']) for s in ms['sections'] for idx,p in enumerate(s['paragraphs'])
            if p.get('reading',{}).get('kind')=='text']
    order={(s,i):j for j,(s,i,_) in enumerate(blocks)}
    sources={}
    selected=[]; previous=None
    for k,entry in enumerate(items):
        ensure(isinstance(entry,dict),'无法识别选区。')
        key=(entry['sec'],entry['idx'])
        pos=order.get(key)
        ensure(pos is not None and (previous is None or pos==previous+1),'请选择相邻的正文段落。')
        previous=pos
        para=blocks[pos][2]['tex']
        start,end=entry['start'],entry['end']
        ensure(type(start)==type(end)==int and 0<=start<end<=len(para),'选区无效，请重新选择。')
        if mode=='latex':
            ensure(not any(a<start<b or a<end<b for a,b in boundaries(para)),'请完整选取公式或引文。')
        ensure((k==0 or not para[:start].strip()) and (k==len(items)-1 or not para[end:].strip()),'只可在首尾段截取部分文字。')
        # Resolve the entire server-known paragraph first. Repeated phrases within it are unambiguous.
        if not sources:
            allowed=getattr(review,'allowed_files',ALLOW)
            for name in allowed:
                if not (review.root/name).is_file():continue
                raw=review.source(name).read_bytes()
                sources[name]=(raw,raw.decode('utf8'))
        if mode=='markdown':
            # Only trust offsets produced in this server's current snapshot, never client offsets.
            name=review.main_file
            ensure(name in sources and ms.get('curr_rel')==name,'当前文稿与选区不是同一文件。')
            raw,text=sources[name]
            if not selected:
                ensure(digest(raw)==ms.get('source_sha'),'源文件已变化，请重新选择。')
            r=blocks[pos][2]
            at,stop=r.get('source_at'),r.get('source_end')
            ensure(type(at)==type(stop)==int and 0<=at<stop<=len(text),'此段只支持分析。')
            original=text[at:stop]
            ensure(lf(original)==para,'正文与源段不一致，请重新选择。')
        else:
            matches=[]
            pattern=re.compile(r'\r?\n'.join(re.escape(x.rstrip(' \t'))+r'[ \t]*' for x in para.split('\n')[:-1])+
                               (r'\r?\n' if '\n' in para else '')+re.escape(para.split('\n')[-1]))
            for name,(raw,text) in sources.items():
                for match in pattern.finditer(text):
                    if mode=='latex' and name==MAIN and match.start()<text.find(r'\begin{document}'):continue
                    if mode=='latex' and re.search(r'(?<!\\)%',text[text.rfind('\n',0,match.start())+1:match.start()]):continue
                    matches.append((name,match.start(),match[0]))
            ensure(len(matches)==1,'段落未唯一对应当前主源，请刷新后重选。')
            name,at,original=matches[0]
        ensure(not selected or name==selected[0]['file'],'选区跨越不同源文件，请按文件分别发起。')
        raw,text=sources[name]
        def offset(n):
            if mode=='markdown' and '\r' not in original:return at+n
            row=para[:n].count('\n')
            return at+sum(len(x) for x in original.splitlines(True)[:row])+n-para.rfind('\n',0,n)-1
        i,j=offset(start),offset(end)
        quote=text[i:j]
        if mode=='markdown':ensure(lf(quote)==para[start:end],'原文边界无法校验，请改用仅分析。')
        ensure(not selected or i>=selected[-1]['stop'],'选区顺序无效。')
        if mode=='latex':
            ensure(not re.search(r'\\(?:input|include|section|subsection|end\{document\})|(?<!\\)%',quote),'正文选区含结构命令或注释，请缩小范围。')
        selected.append(dict(file=name,offset=len(text[:i].encode()),size=len(quote.encode()),stop=j,
                             line=text.count('\n',0,i)+1,sec=key[0],idx=key[1],start=start,end=end,
                             src=lf(quote),char=i))
    first,last=selected[0],selected[-1]
    before='\n\n'.join(e['src'] for e in selected)
    ensure(len(before)>=1 and (LIMIT is None or len(before)<=LIMIT),'请至少选择一个正文字符。')
    ensure(len(pieces(before))==len(selected),'一段中含特殊空行，请按段选择。')
    start=first['char'];stop=last['stop']
    parts=[{k:x[k] for k in ('offset','size','line','sec','idx','start','end')} for x in selected]
    # Context stops at unselected structures. Figures, their captions and headers are never splice targets.
    left=re.split(r'\n\s*\n',lf(text[:start]))[-1][-40:]
    right=re.split(r'\n\s*\n',lf(text[stop:]))[0][:40]
    return dict(file=name,base=digest(raw),offset=first['offset'],line=first['line'],last_line=text.count('\n',0,stop)+1,
                before=before,prefix=left,suffix=right,parts=parts,content=ms['content_hash'])

def verified_slices(t,b):
    if not t.get('parts'):
        i=t['offset'];return [(i,i+len(t['before'].encode()),t['before'])]
    result=[]
    for p in t['parts']:
        i=p['offset'];j=i+p['size']
        ensure(0<=i<j<=len(b) and (not result or result[-1][1]<=i),'选区边界无效。')
        result.append((i,j,b[i:j].decode('utf8')))
    ensure('\n\n'.join(lf(x) for i,j,x in result)==t['before'],'主源与选区不一致。')
    return result

def splice(t,b,after):
    if not t.get('parts'):
        i=t['offset'];return b[:i]+after.encode()+b[i+len(t['before'].encode()):]
    slices=verified_slices(t,b);replacements=pieces(after)
    ensure(len(slices)==len(replacements),'候选段落数量变化。')
    result=[];cursor=0
    for (i,j,old),new in zip(slices,replacements):
        breaks=re.findall(r'\r?\n',old)
        ensure(len(breaks)==new.count('\n'),'候选改变原始换行。')
        it=iter(breaks)
        restored=re.sub(r'\n',lambda m:next(it),new)
        result.extend((b[cursor:i],restored.encode()));cursor=j
    result.append(b[cursor:])
    return b''.join(result)

def restore_breaks(new,old,document):
    breaks=iter(re.findall(r'\r?\n',old))
    default='\r\n' if document.count('\r\n')*2>=max(1,document.count('\n')) else '\n'
    return re.sub('\n',lambda m:next(breaks,default),lf(new))

def markdown_splice(t,b,after):
    if not t.get('parts'):return splice(t,b,after)
    slices=verified_slices(t,b)
    edited=pieces(after)
    doc=b.decode('utf8')
    if len(edited)!=len(slices):
        # Reflow prose, but never silently discard intervening headings, tables or hidden comments.
        for (_,j,_),(i,_,_) in zip(slices,slices[1:]):
            ensure(not b[j:i].strip(),'中间含未选内容，请复制结果后在「编辑」中粘贴。')
        i,j=slices[0][0],slices[-1][1]
        return b[:i]+restore_breaks(after,b[i:j].decode(),doc).encode()+b[j:]
    result=[];cursor=0
    for (i,j,old),new in zip(slices,edited):
        result.extend((b[cursor:i],restore_breaks(new,old,doc).encode()))
        cursor=j
    return b''.join(result)+b[cursor:]
