"""Build a live reading layer, keeping upstream source identity and annotation indices intact."""
from __future__ import annotations
import functools, html, json, re, shutil, subprocess, traceback
from pathlib import Path
from projection import HOME, read

from bound import MAIN,AUX,BBL,PDF
esc=html.escape
def inside(root,name):
    path=root/name
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):raise ValueError(name)
    return path
def grouped(s,cmd):
    hit=re.search(r'\\'+cmd+r'\s*\{',s)
    if not hit:raise ValueError('Missing '+cmd)
    depth=1
    for pos in range(hit.end(),len(s)):
        if s[pos-1]=='\\':continue
        depth+=(s[pos]=='{')-(s[pos]=='}')
        if depth==0:return s[hit.end():pos]
    raise ValueError('Unclosed '+cmd)
@functools.lru_cache(maxsize=4)
def mathml(values):
    """Pass only math nodes, never TeX files, paths or documents, to a sandboxed writer."""
    exe=shutil.which('pandoc') or str(Path.home()/'AppData/Local/Pandoc/pandoc.exe')
    def convert(flags,data):
        return subprocess.run([exe,'--sandbox',*flags],input=data,capture_output=True,check=True,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),timeout=16).stdout
    try:
        return _pandoc_math(values,convert)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return [_local_math(tex, display) for display,tex in values]


def _local_math(tex, display):
    # Only re-emit a small MathML vocabulary, never markup embedded in the input.
    import xml.etree.ElementTree as ET
    from latex2mathml.converter import convert
    fallback='<code class="ra-unresolved">'+esc(tex)+'</code>'
    if len(tex)>4096 or re.search(r'\\(?:href|url|style|html|class|include|input|def|newcommand)', tex):
        return fallback
    try:
        root=ET.fromstring(convert(tex,display='block' if display else 'inline'))
        for node in root.iter():
            node.tag=node.tag.removeprefix('{http://www.w3.org/1998/Math/MathML}')
            if node.tag not in {'math','mrow','mi','mo','mn','ms','mtext','mspace','msub','msup','msubsup',
                               'mover','munder','munderover','mfrac','mroot','msqrt','mstyle','mpadded',
                               'mphantom','mtable','mtr','mtd','mmultiscripts','mprescripts','none','menclose'}:
                return fallback
            node.attrib={k:v for k,v in node.attrib.items() if k in
                         {'display','displaystyle','mathvariant','stretchy','accent','width','linethickness',
                          'columnalign','rowalign','scriptlevel','fence','separator','largeop','movablelimits'}}
        root.set('xmlns','http://www.w3.org/1998/Math/MathML')
        return ET.tostring(root,encoding='unicode',short_empty_elements=False)
    except Exception:
        return fallback


def _pandoc_math(values,convert):
    version=json.loads(convert(['-f','markdown','-t','json'],b''))['pandoc-api-version']
    nodes=[]
    for display,s in values:
        for old,new in [('vct',r'\boldsymbol'),('mat',r'\mathbf'),('argmin',r'\operatorname*{arg\,min}')]:
            s=re.sub(r'\\'+old+r'(?![A-Za-z])',lambda _:new,s)
        s=re.sub(r'\\rm\s+([a-zA-Z0-9]+)',r'\\mathrm{\1}',s)
        nodes.append(dict(t='Para',c=[dict(t='Math',c=[{'t':'DisplayMath' if display else 'InlineMath'},s])]))
    doc={'pandoc-api-version':version,'meta':{},'blocks':nodes}
    h=convert(['-f','json','-t','html5','--mathml','--wrap=none'],json.dumps(doc).encode()).decode('utf8')
    frags=re.findall(r'<p>(.*?)</p>',h,re.S)
    if len(frags)!=len(values):raise ValueError('MathML conversion incomplete')
    result=[]
    for (display,tex),frag in zip(values,frags):
        frag=re.sub(r'<annotation\b[^>]*>.*?</annotation>', '',frag, flags=re.S)
        frag=re.sub(r' style="[^"]*"','',frag)
        if not frag.startswith('<math ') or re.search(r'<(?!/?(?:math|m[a-z]+|semantics)\b)|\s(?:[\w:]*href|on\w+|src|style)\s*=',frag,re.I):
            frag='<code class="ra-unresolved">'+esc(tex)+'</code>'
        result.append(frag)
    return result

class Prose:
    def __init__(self,root,source,figures):
        self.root=root
        self.math={}
        self.images={f['name']:f['label'] for f in figures if f['previewable']}
        self.macros=dict(re.findall(r'\\newcommand\{\\([A-Za-z]+)\}\{([^{}\n]*)\}',source.split(r'\begin{document}')[0]))
        aux=read(inside(root,AUX)) if AUX and (root/AUX).is_file() else ''
        self.refs=dict(re.findall(r'\\bibcite\{([^}]+)\}\{(\d+)\}',aux))
        self.labels=dict(re.findall(r'\\newlabel\{([^}]+)\}\{\{([^}]+)\}',aux))
        import reader22
        self.metadata=reader22.bibliography(self,source,MAIN)
        self.bbl=''
        if (root/BBL).exists():self.bbl=read(inside(root,BBL))
    def formula(self,tex,display=False):
        key=(display,tex.strip())
        return '<ra-formula-'+str(self.math.setdefault(key,len(self.math)))+'>'
    def number(self,raw):
        try:name=grouped(raw,'label')
        except ValueError:return '?'
        return self.labels.get(name,'?')
    def inline(self,s):
        s=re.sub(r'\\([a-zA-Z]+)\{\}',lambda m:self.macros.get(m[1],m[0]),s)
        parts=re.split(r'((?<!\\)\$(?:\\.|[^$\\])+(?<!\\)\$)',s)
        slots=[]
        for i in range(1,len(parts),2):
            slots.append(self.formula(parts[i][1:-1]))
            parts[i]='⟪M'+str(len(slots)-1)+'⟫'
        out=self.words(''.join(parts))
        return re.sub(r'⟪M(\d+)⟫',lambda m:slots[int(m[1])] if int(m[1])<len(slots) else '',out)
    def words(self,s):
        s=re.sub(r'\\label\{[^{}]+\}|\\(?:noindent|centering|clearpage)\b','',s)
        s=re.sub(r'\\(ref|eqref)\{([^}]+)\}',lambda m:('('+self.labels.get(m[2],m[2])+')') if m[1]=='eqref' else self.labels.get(m[2],m[2]),s)
        s=re.sub(r'\\cite\{([^}]+)\}',lambda m:'['+', '.join(self.refs.get(k.strip(),k.strip()) for k in m[1].split(','))+']',s)
        s=s.replace(r'\ ',' ').replace(r'\,',' ').replace('~',' ').replace('--','–').replace(r'\%','%').replace(r'\&','&').replace(r'\_','_')
        s=re.sub(r'\\(?:quad|qquad)\b','　',s)
        s=esc(s)
        s=re.sub(r'\\(textit|textbf|texttt|emph|url)\{([^{}]*)\}',lambda m:'<'+{'textit':'em','emph':'em','textbf':'strong','texttt':'code','url':'span'}[m[1]]+'>'+m[2]+'</'+{'textit':'em','emph':'em','textbf':'strong','texttt':'code','url':'span'}[m[1]]+'>',s)
        return s
    def prose(self,s):
        chunks=re.split(r'(\\begin\{(?:equation|enumerate)\}[\s\S]*?\\end\{(?:equation|enumerate)\})',s)
        out=[]
        for c in chunks:
            if c.startswith(r'\begin{equation}'):
                eq=re.sub(r'\\(?:begin|end)\{equation\}|\\label\{[^{}]+\}','',c)
                out.append('<div class="ra-equation"><div>'+self.formula(eq,True)+'</div><span>('+esc(self.number(c))+')</span></div>')
            elif c.startswith(r'\begin{enumerate}'):
                rows=c.split(r'\end{enumerate}')[0].split(r'\item')[1:]
                out.append('<ol class="ra-items">'+''.join('<li>'+self.inline(item.strip())+'</li>' for item in rows)+'</ol>')
            else:
                text=self.inline(c.strip()).strip()
                if text:out.append('<p>'+text+'</p>')
        return ''.join(out)
    def table(self,s):
        num=self.number(s)
        head='<div class="ra-caption" data-ref-label="'+esc(grouped(s,'label') if r'\label{' in s else '')+'"><b>表 '+esc(num)+'</b>'+self.inline(grouped(s,'caption'))+'</div>'
        grid=s.split(r'\begin{tabular}',1)[1].split(r'\end{tabular}',1)[0]
        rows=[];header=True;divider=False
        for line in grid.splitlines():
            line=line.strip()
            if line.startswith(r'\midrule'):
                if header:rows.append('</thead><tbody>')
                header=False;divider=True;continue
            if not line.endswith(r'\\'):continue
            cells=[]
            for raw in re.split(r'(?<!\\)&',line[:-2]):
                raw=raw.strip()
                m=re.fullmatch(r'\\multicolumn\{(\d+)\}\{[^}]+\}\{(.*)\}',raw)
                attr='' if not m else ' colspan="'+m[1]+'"'
                tag='th' if header else 'td'
                cells.append('<'+tag+attr+'>'+self.inline(m[2] if m else raw)+'</'+tag+'>')
            rows.append(('<tr class="rule">' if divider else '<tr>')+''.join(cells)+'</tr>')
            divider=False
        note=self.inline(grouped(s,'tablenote')) if r'\tablenote' in s else ''
        return head+'<div class="ra-paper-table" tabindex="0"><table><thead>'+''.join(rows)+'</tbody></table></div><p class="ra-table-note">注　'+note+'</p>'
    def references(self):
        lines=[]
        for m in re.finditer(r'\\bibitem\{([^}]+)\}([\s\S]*?)(?=\\bibitem|\\end\{thebibliography\})',self.bbl):
            s=' '.join(m[2].replace(r'\newblock',' ').split())
            s=re.sub(r'\{\\em\s+([^{}]*)\}',lambda hit:r'\textit{'+hit[1]+'}',s)
            s=s.replace(r"{\'a}",'á')
            ordinal=esc(self.refs.get(m[1],'?'))
            plain=self.inline(s).replace('{','').replace('}','')
            lines.append('<li><span>['+ordinal+']</span><div>'+plain+'</div></li>')
        return '<h2>参考文献</h2><ol class="ra-refs">'+''.join(lines)+'</ol>' if lines else ''
    def block(self,section,raw):
        kind,fig='text',''
        s=raw
        title=''
        if r'\title{' in s:
            t=grouped(s,'title')
            if t.startswith(r'\textbf{'):t=grouped(t,'textbf')
            title='<h1>'+self.inline(t)+'</h1>'
        if r'\begin{document}' in s:s=s.split(r'\begin{document}',1)[1]
        elif re.match(r'\\(?:documentclass|usepackage|title|author|date|newcommand|graphicspath|hypersetup)\b',s):
            s=''
        s=re.sub(r'\\(?:maketitle|end\{document\}|bibliographystyle\{[^}]*\})','',s).strip()
        if re.search(r'\\includegraphics|\\begin\{figure\*?\}',s):
            kind='figure'
            img=re.search(r'\\includegraphics(?:\[[^\]]*\])?\{([^{}]+)\}',s)
            if img:
                p=Path(img[1])
                for n in (p.name,p.stem+'.png',p.stem+'.jpg',p.stem+'.jpeg'):
                    if n in self.images:fig=self.images[n];break
            h='<div class="ra-caption"><b>图 '+esc(self.number(s))+'</b>'+(self.inline(grouped(s,'caption')) if r'\caption' in s else '')+'</div>'
            if not fig:h='<div class="ra-unresolved">请核对图件目录或 PDF 校样。</div>'+h
        elif r'\begin{tabular}' in s and r'\caption' in s:
            kind='table';h=self.table(s)
        elif r'\bibliography{' in s:
            kind='refs';h=self.references() or '<p>参考文献待载入，请核对 BBL 文件。</p>'
        else:
            h=title+self.prose(s)
            if title:kind='title'
        return {'html':h,'kind':kind if h else 'skip','fig':fig}

    def build(self,ms,raw_sections):
        if len(raw_sections)!=len(ms['sections']):raise ValueError('Section mismatch')
        blocks=[]
        count=0;sub=0
        for i,((heading,paras),sec) in enumerate(zip(raw_sections,ms['sections'])):
            if len(paras)!=len(sec['paragraphs']):raise ValueError('Paragraph mismatch')
            sec['reading_heading']=heading
            for raw,p in zip(paras,sec['paragraphs']):
                try: block=self.block(i,raw)
                except (OSError,ValueError,IndexError):
                    block={'html':'<p class="ra-unresolved">此处暂无法渲染，请切换到 TeX 核对。</p>','kind':'fallback'}
                block['tex']=raw
                blocks.append(block);p['reading']=block
        import selection_map
        symbols=selection_map.symbols(self,blocks)
        try:rendered=mathml(tuple(self.math))
        except (OSError,ValueError,subprocess.SubprocessError):
            rendered=['<code class="ra-unresolved">'+esc(tex)+'</code>' for _,tex in self.math]
        ms['reader_symbols']=symbols
        for b in blocks+[v for v in symbols.values() if 'html' in v]:
            b['html']=re.sub(r'<ra-formula-(\d+)>',lambda m:rendered[int(m[1])],b['html'])
        ms['ref_index']=self.metadata
        ms['label_index']=self.labels
        ms['reading_ready']=True
        ms['reading_pdf']=(self.root/PDF).is_file()
def install(state):
    import scan_project as scan
    original=state.payload_fn
    def payload(*args,**kwargs):
        data=original(*args,**kwargs)
        ms=data['manuscripts'][0]
        try:
            raw=scan.read_manuscript_text(state.root,state.root/MAIN)
            if ms['curr_rel']!=MAIN or not raw or scan.short_hash(raw)!=ms['content_hash']:
                raise ValueError('Manuscript changed during render')
            Prose(state.root,raw,data['figures']).build(ms,scan.split_into_sections(raw))
        except Exception:traceback.print_exc()
        return data
    state.payload_fn=payload

def inject(page):
    """Attach format switching to the live-only template, never to shared HTML."""
    replacements=[
      ('var STORAGE_KEY = ',read(HOME/'reader_ui.js')+'\n      var STORAGE_KEY = '),
      ('var leftBits = [];',"""var leftBits = [];
        document.getElementById("view-review").classList.toggle("ra-body-view",raReading(ms));
        if (!hasDiff && !state.bilingual) leftBits.push(raModeBar(ms));"""),
      ('leftBits.push(\'<span class="pair-tag">\' + esc(ms.curr_name) + " · 首版</span>");',
       'if(!ms.reading_ready) leftBits.push(\'<span class="pair-tag">\' + esc(ms.curr_name) + " · 首版</span>");'),
      ('esc(s.heading) + "</span>"','esc(raHeading(ms,s)) + "</span>"'),
      ('esc(sec.heading) + "</h2>"','esc(raHeading(ms,sec)) + "</h2>"'),
      ('var cls = "para-wrap";',"""var cls = "para-wrap";
              var rp = raReading(ms) ? p.reading : null;
              if (rp && rp.kind==='skip') return;"""),
      ('if (p.embed_fig && figByLabel[p.embed_fig]) {','var raFig=rp?rp.fig:p.embed_fig; if (raFig && figByLabel[raFig]) {'),
      ('var ef = figByLabel[p.embed_fig];','var ef = figByLabel[raFig];'),
      ('if (state.mode === "compare" && p.kind !== "equal") {',"""if (rp) {
                inner='<div class="para-body ra-reading ra-part-'+esc(rp.kind)+'">'+rp.html+'</div>';
              } else if (raSourceView && p.reading && state.mode==='clean') {
                inner='<div class="para-body ra-tex">'+esc(p.reading.tex)+'</div>';
              } else if (state.mode === "compare" && p.kind !== "equal") {"""),
      ("""'<article class="sec-block' + isRefSecCls""","""'<article class="sec-block' + (raReading(ms)?(sec.subheading?' ra-sub':sec.heading==='题头'?' ra-front':''):'') + isRefSecCls"""),
      ('if (first) target.quote = first.plain.slice(0,512);',"""if (first) target.quote = first.plain.slice(0,512);
          if (raReading(ms)) target.quote=document.querySelector('.ra-reading h1')?.innerText || target.quote;"""),
      ('target.quote = para.plain.slice(0, 140);',"""target.quote = para.plain.slice(0, 140);
          if (raReading(ms) && para.reading) {
            const fragment=document.createElement('div');fragment.innerHTML=para.reading.html;
            target.quote=fragment.textContent.trim().slice(0,140);
          }""")]
    for old,new in replacements:
        if old not in page:raise RuntimeError('Changed viewer template: '+old[:42])
        page=page.replace(old,new,1)
    return page.replace('</head>','<style>'+read(HOME/'reader.css')+'</style></head>',1)
