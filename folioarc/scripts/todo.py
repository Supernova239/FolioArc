"""Saved comments only. Author gates both disclosure and the independent manuscript edit."""
from __future__ import annotations
import hashlib, json, re, time, threading
from html.parser import HTMLParser
from pathlib import Path
import read_comments, scan_project, selection_map
from revisions import MAIN,check,val,dumps,ident,now,Review
from projection import store

def sig(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

class Text(HTMLParser):
    def __init__(self,html):
        super().__init__()
        self.words=[]
        self.feed(html)
    def handle_data(self,v):self.words.append(v)
def rendered(p):
    return ''.join(Text(p.get('reading',{}).get('html','')).words).strip()
def anchor(ms,a):
    for j,s in enumerate(ms['sections']):
        if a.get('section_id')!=s['id']:continue
        if a.get('section_heading') and a['section_heading']!=s['heading'][:256]:return None
        for k,p in enumerate(s['paragraphs']):
            if p.get('target_idx')==a.get('para_index') and p.get('kind')!='delete':
                return j,k,p
    return None
def paragraph(p):
    r=p.get('reading',{})
    if r.get('kind') not in ('text','title','figure','table'):return ''
    text=r.get('tex','') if r['kind']=='text' else rendered(p)
    # Never include source comments, preambles, hidden instructions or file contents.
    lines=[re.split(r'(?<!\\)%',z,1)[0] for z in text.splitlines()]
    return '\n'.join(x for x in lines if not re.search(r'\\(?:input|include|newcommand|renewcommand|usepackage|documentclass|author|thanks)\b',x)).strip()
def context(ms,c,kind):
    if kind=='selection':return ''
    positions=[anchor(ms,a) for a in c.get('points') or [c]]
    positions=[a for a in positions if a]
    pieces=[]
    for j,s in enumerate(ms['sections']):
        focus=[k for i,k,_ in positions if i==j]
        if kind!='paper' and not focus and c.get('section_id')!=s['id']:continue
        items=[]
        for k,p in enumerate(s['paragraphs']):
            if kind=='near' and not any(abs(k-x)<=1 for x in focus):continue
            text=paragraph(p)
            if text:items.append(text)
        if items:pieces.append('【'+s['heading']+'】\n'+'\n\n'.join(items))
    value='\n\n'.join(pieces)
    return value
def identify(review,ms,c):
    check(not c.get('body','').startswith('【视图选文 · 仅分析】'),'对照、修订和译文批注仅分析')
    # Selection offsets in the browser are UTF-16 and may include MathML. Do not guess
    # an offset: use a unique exact raw quote or the validated whole paragraph.
    check(c.get('content_hash')==ms['content_hash'] and c.get('file')==review.main_file,'缺少当前主稿锚点')
    check(c['target_type']=='paragraph','跨位置或结构批注只提供分析')
    hit=anchor(ms,c)
    check(hit is not None,'段落定位需复核')
    j,k,p=hit
    read=p.get('reading',{})
    check(read.get('kind')=='text','非正文批注只提供分析')
    tex=read['tex']; quote=c.get('quote','').strip()
    start,end=0,len(tex)
    if c.get('char_end',0)>c.get('char_start',0):
        check(quote and tex.count(quote)==1 and len(quote.encode('utf-16-le'))//2==c['char_end']-c['char_start'],'选句跨公式或原句不唯一，请核对全文')
        rendered_text=rendered(p)
        def match(view):
            i=view.find(quote)
            return (i>=0 and view.count(quote)==1 and len(view[:i].encode('utf-16-le'))//2==c['char_start']
                    and view[:i].endswith(c.get('prefix','')) and view[i+len(quote):].startswith(c.get('suffix','')))
        # Prove that the literal source interval also corresponds to the selected rendered
        # interval, including cases where a macro expands into a duplicate visible word.
        check(rendered_text.count(quote)==1 and match(rendered_text),'显示选句与原文位置不能唯一对应，仅分析')
        start=tex.index(quote);end=start+len(quote)
        check(sum(1 for f in selection_map.OPAQUE.finditer(tex) if f.start()<end and f.end()>start)==0,'选区含结构标记，请在正文重新选段')
        check(rendered_text[:rendered_text.index(quote)].endswith(c.get('prefix','')),'选句前文已变化')
    elif quote:
        check(any(x.strip().startswith(quote) for x in (tex,rendered(p),p.get('plain',''))),'批注摘录和原段不符')
    a=selection_map.ranges(review,ms,[dict(sec=ms['sections'][j]['id'],idx=k,start=start,end=end)],mode=review.mode)
    a.update(para_sig=sig(tex),section_id=ms['sections'][j]['id'],para_index=c.get('para_index'))
    return a
def target_note(ms,c):
    if c.get('body','').startswith('【视图选文 · 仅分析】'):return c['body'].split('\n\n',1)[-1]
    if c['target_type']=='range':
        # Legacy ranges store paragraph anchors and a short selection, not exact endpoint
        # offsets. Show the enclosing paragraphs explicitly, never claim exact boundaries.
        ends=[anchor(ms,a) for a in c.get('points',[])]
        check(len(ends)==2 and all(ends) and ends[0][:2]<ends[1][:2],'范围锚点异常，请在当前稿重新选择')
        blocks=[paragraph(p) for j,s in enumerate(ms['sections']) for k,p in enumerate(s['paragraphs'])
                if ends[0][:2]<=(j,k)<=ends[1][:2]]
        check(all(blocks),'跨段选区含无法解析的结构，请在正文分段选择')
        text='原始选文摘录：'+c.get('quote','')+'\n以下为首尾所在段及全部中间段，首尾可能超出选区，仅供参考。\n\n'+'\n\n'.join(blocks)
        return text
    texts=[]
    for a in c.get('points') or [c]:
        label=a.get('section_heading','')
        text=a.get('quote','')
        if not text and (hit:=anchor(ms,a)):text=paragraph(hit[2])
        if label or text:texts.append((label+'  '+text).strip())
    if c.get('figure'):texts.append('图件 '+c['figure']+' '+str(c.get('region') or '')+'（仅文字与区域坐标，未附图像）')
    return '\n\n'.join(texts) or '整篇文稿意见，请按所附材料分析。'

def payload(t):
    return dict(任务='仅提供审阅意见，给出两份处理建议，不执行写入' if t.get('note_only') else '改写原文，返回两份可直接替换的正文',
                原文=t['before'],批注=t['comment_body'],意图=t.get('intent',''),附加要求=t['rounds'][-1],
                上下文=t.get('_context',''))
def request_data(a,c,revision,scope,extra,batch):
    return dict(**a,id=ident(),rev=0,created=now(),status='open',job='',options=[],
                rounds=[extra or '按所选批注处理，保留证据范围、公式及引用。'],comment_id=c['comment_id'],
                comment_revision=revision,comment_body=c['body'],intent=c.get('intent',''),
                comment_sig=sig(c),scope=scope,batch=batch)

class Queue:
    def __init__(self,state,service,working,generate_one,profiles,preferences):
        self.state,self.service,self.working=state,service,working
        self.generate_one,self.profiles,self.preferences=generate_one,profiles,preferences
        self.closed=threading.Event()
    def source(self,force=False):
        data=self.state.get_snapshot(force=False)[1]
        ms=next((m for m in data['manuscripts'] if m['curr_rel']==self.service.main_file),data['manuscripts'][0])
        check(ms['curr_rel']==self.service.main_file and ms.get('reading_ready') and not ms.get('is_readonly'),'正式主稿未就绪，请刷新')
        status,packet=self.state.read_comments()
        check(status==200,'批注收件箱不可用，请检查保存状态')
        if force:
            check(scan_project.short_hash(scan_project.read_manuscript_text(self.state.root,self.state.root/self.service.main_file) or '')==ms['content_hash'],'源稿已变化，请刷新')
        return data,ms,packet
    def listing(self):
        data,ms,packet=self.source()
        group=read_comments.select_comments(data,packet['comments'])
        byid={x['comment_id']:x for x in packet['comments']}
        history={}
        for item in self.service.listing():
            if item.get('comment_id'):history.setdefault(item['comment_id'],item)
        rows=[]
        for state,cs in [('pending',group['comments']),('review',group['review_required'])]:
            for meta in cs:
                c=byid[meta['comment_id']]
                rows.append(dict(c=c,state=state,reason=meta.get('reason',''),task=history.get(c['comment_id'])))
        results=data.get('comment_results') or {}
        return dict(revision=packet['revision'],content=ms['content_hash'],rows=rows,
                    done=sum(results.get(k,{}).get('resolution')=='applied' for k in byid),
                    inactive=len(group['inactive_comments']))
    def verify(self,t):
        data,ms,packet=self.source(True)
        check(not t.get('note_only'),'仅分析的意见不能直接写入')
        group=read_comments.select_comments(data,packet['comments'],ids=[t['comment_id']])
        check(len(group['comments'])==1,'批注位置或状态已变化，请返回待办重新核对')
        c=next(c for c in packet['comments'] if c['comment_id']==t['comment_id'])
        check(sig(c)==t['comment_sig'] and ms['content_hash']==t['content'],'原稿或批注有变化，请重新核对')
        a=identify(self.service,ms,c)
        check(all(t[k]==a[k] for k in ['file','base','offset','parts','before','para_sig']),'原句已变化，不能采纳')
    def prepare(self,d):
        data,ms,packet=self.source(True)
        check(packet['revision']==d.get('revision') and d.get('content')==ms['content_hash'],'批注或稿件已更新，请重新选择')
        ids=d.get('ids');scope=d.get('scope')
        check(isinstance(ids,list) and len(ids)>=1 and all(type(x)==str for x in ids) and len(set(ids))==len(ids),'请至少选择 1 条批注')
        check(scope in ('selection','near','section','paper'),'请选择上下文范围')
        extra=val(d.get('extra',''),None,False)
        check(len(read_comments.select_comments(data,packet['comments'],ids=ids)['comments'])==len(ids),'存在已完成、非当前或需核对的意见，请重选')
        byid={c['comment_id']:c for c in packet['comments']}
        batch=ident();items=[];preview=[];cache={}
        for cid in ids:
            c=byid[cid]
            reason=''
            try:a=identify(self.service,ms,c)
            except (ValueError,OSError) as e:
                reason=str(e) if isinstance(e,ValueError) else '源文暂不可用'
                if c['target_type']=='range':reason='含首尾完整段落与中间段，请核对发送范围'
                text=target_note(ms,c)
                a=dict(file=self.service.main_file,line=0,offset=0,before=text,prefix='',suffix='',base=sig(text),
                       content=ms['content_hash'],note_only=True)
            t=request_data(a,c,packet['revision'],scope,extra,batch)
            key='paper' if scope=='paper' else cid
            if key not in cache:cache[key]=context(ms,c,scope)
            t['_context']=cache[key]
            items.append(t)
            preview.append(dict(id=cid,reason=reason,source=t['file'],line=t['line'],base=t['base'],
                                note=bool(t.get('note_only')),sig=t['comment_sig'],data=payload(t)))
        return items,dict(token=sig(preview),items=preview)
    def dispatch(self,d,job_queue=None):
        manual=d.get('manual') is True
        check(manual or d.get('approved') is True,'请先核对发送范围和模型')
        rows,plan=self.prepare(d)
        check(plan['token']==d.get('token'),'预览内容已变化，请重新核对')
        if not manual:
            clients=self.profiles(d['profiles'])
            for client in clients:client['stream']=d.get('stream') is True
            routes=d.get('routes')
            check(isinstance(routes,list) and len(routes)==len(rows) and all(type(v)==int and -1<=v<len(clients) for v in routes),'分配有变，请核对')
            if job_queue is None:
                check(self.working.acquire(blocking=False),'已有模型任务运行，请稍后提交')
        try:
            with self.service.tx(True) as db:
                for i,t in enumerate(rows):
                    if not t.get('note_only'):self.service.current(t)
                    if not manual:
                        chosen=clients if routes[i]==-1 else [clients[routes[i]]]
                        t.update(job=ident(),runs=[dict(**p,status='排队中') for p in chosen])
                    # No extra paper context is persisted in the suggestion store.
                    local={k:v for k,v in t.items() if k!='_context'}
                    self.service.save(db,local)
            if not manual:
                if job_queue is not None:
                    job_queue.enqueue(lambda:self.run(rows,routes,len(clients),owns_semaphore=False))
                else:
                    threading.Thread(target=self.run,args=(rows,routes,len(clients)),daemon=True).start()
        except Exception:
            if not manual and job_queue is None:self.working.release()
            raise
        return dict(ids=[t['id'] for t in rows],batch=rows[0]['batch'])
    def run(self,rows,routes,n,owns_semaphore=True):
        def lane(index):
            for t,r in zip(rows,routes):
                if r not in (-1,index):continue
                i=index if r==-1 else 0
                try:
                    check(not self.closed.is_set(),'看板已关闭')
                    data,ms,p=self.source(True)
                    check(ms['content_hash']==t['content'],'文稿更新，本条未发送')
                    c=next((x for x in p['comments'] if x['comment_id']==t['comment_id']),None)
                    check(c and sig(c)==t['comment_sig'] and read_comments.select_comments(data,p['comments'],ids=[t['comment_id']])['comments'],'批注变化，本条未发送')
                    if not t.get('note_only'):self.service.current(t)
                    with self.service.tx(True) as db:
                        fresh=self.service.get(db,t['id'])
                        check(fresh['job']==t['job'],'任务状态更新')
                        fresh['runs'][i]['status']='生成中'
                        self.service.save(db,fresh)
                    self.generate_one(t,i)
                except Exception as exc:
                    self.service.result(t['id'],t['job'],i,str(exc) if isinstance(exc,ValueError) else '本条未发送，请重新核对')
        try:
            jobs=[threading.Thread(target=lane,args=(i,),daemon=True) for i in range(n)]
            for worker in jobs:worker.start()
            for worker in jobs:worker.join()
        finally:
            if owns_semaphore:self.working.release()

    def recheck(self,d):
        # Explicit re-authorization only. Never infer a new paragraph from fuzzy text.
        data,ms,p=self.source(True)
        check(d['revision']==p['revision'] and d['content']==ms['content_hash'],'版本变化，请刷新')
        t=self.service.read(d['id'])
        check(t.get('batch') and not t.get('note_only') and not t['job'] and t['status']=='open','无法重关联当前建议')
        c=next((v for v in p['comments'] if v['comment_id']==t['comment_id']),None)
        check(c and sig(c)==t['comment_sig'] and c['content_hash']!=ms['content_hash'],'批注已变化，请重新选取')
        check((data.get('comment_results') or {}).get(t['comment_id'],{}).get('resolution') in (None,'partial'),'已有处理结果，请复核')
        fresh=dict(c,content_hash=ms['content_hash'])
        selection=identify(self.service,ms,fresh)
        check(all(selection[k]==t[k] for k in ('para_sig','section_id','para_index','file','before')),'原段内容、文件或位置已改变，请在正式稿重新批注')
        hit=anchor(ms,fresh)
        proof=sig([d['revision'],d['content'],selection,t['id'],t['rev']])
        if not d.get('approved'):
            return dict(token=proof,paragraph=hit[2]['reading']['tex'],line=selection['line'],file=selection['file'])
        check(d['approved'] is True and d['token']==proof,'请重新核对原段')
        with self.service.tx(True) as db:
            task=self.service.get(db,t['id'])
            check(task['rev']==t['rev'],'请求变化，请重新核对')
            task.update(**selection)
            self.service.current(task)
            comments=[fresh if v['comment_id']==c['comment_id'] else v for v in p['comments']]
            meta={k:data.get(k,'') for k in ('project_id','project_name','version_tag')}
            status,saved=self.state.write_comments(comments,d['revision'],meta)
            check(status==200,'批注保存冲突，请刷新')
            task.update(comment_sig=sig(fresh),comment_revision=saved['revision'],rechecked=now())
            self.service.save(db,task)
        return task
