"""Review proposals are separate from comments. Only the interactive confirmation handler merges text."""
from __future__ import annotations
from platform_io import locked_update
import selection_map as sm
from contextlib import contextmanager, closing
from datetime import datetime
from pathlib import Path
import hashlib, json, os, re, secrets, sqlite3, time, uuid

try:
    from bound import MAIN,inputs
except Exception:
    MAIN=''; inputs=lambda: []
class Included:
    def __iter__(self):return iter(inputs())
    def __contains__(self,name):return name in inputs()
ALLOW=Included()
def digest(b): return hashlib.sha256(b).hexdigest()
def ident(): return uuid.uuid4().hex[:16]
def now(): return datetime.now().astimezone().isoformat(timespec='seconds')
def check(ok,err):
    if not ok: raise ValueError(err)
def val(s,n=None,required=True):
    check(isinstance(s,str) and (n is None or len(s)<=n) and not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\u202a-\u202e\u2066-\u2069\ud800-\udfff]',s),'字段格式或长度不符')
    s=s.strip()
    check(s or not required,'必填字段不能为空')
    return s
def dumps(o):return json.dumps(o,ensure_ascii=False,separators=(',',':'))
def safety(before,after):
    errors=[]
    if before==after: errors.append('原句与建议相同')
    before,after=map(sm.lf,(before,after))
    if '\r' in after or '\x00' in after:errors.append('含不支持的控制符')
    parts,opts=sm.pieces(before),sm.pieces(after)
    if len(parts)!=len(opts) or any(not s.strip() for s in opts):return errors+['段落数或空行分隔发生变化']
    if len(parts)>1:
        for n,(a,b) in enumerate(zip(parts,opts),1):
            if a!=b:errors.extend('第 '+str(n)+' 段 · '+e for e in safety(a,b))
        return errors
    if before.count('\n')!=after.count('\n'):errors.append('段内源文件换行变化')
    if sm.OPAQUE.findall(before)!=sm.OPAQUE.findall(after):errors.append('公式、引用或受保护的排版标记变化')
    if re.findall(r'\\(?:begin|end)\{[^{}]*\}|\\item\b',before)!=re.findall(r'\\(?:begin|end)\{[^{}]*\}|\\item\b',after):errors.append('结构变化')
    if any(x in after for x in ('\u2028','\u2029','\u0085')):errors.append('特殊换行符')

    for pattern,msg in [
        (r'\$[^$\n]*\$|\\(?:cite\w*|ref|eqref|label|input|include)\s*\{[^{}]*\}|\\(?:[a-zA-Z@]+|.)|[{}$#%&_^~]|\^\^','LaTeX 命令、公式或特殊符号变化'),
        (r'(?<!\w)[+\-−±]?\d+(?:[.,]\d+)*|[+\-−±]?\d+(?:[.,]\d+)*|[<>≤≥=≈×÷±→↑↓]','数字、比较符或正负号变化'),
        (r'(?<![a-zA-Z])(?:dB|deg|mm|km|Hz|MHz|m|s|ms|pp|AP|mAP|MAE|RMSE|IoU|Bias|Box|Mask|Recall)(?![a-zA-Z])|百分点|百分比|[%％°]','关键指标或单位变化'),
        (r'不|并非|没有|未|无|否|仅|无法|不能|并不|\b(?:not|never|without|no|only)\b','否定或限制词变化')]:
        if re.findall(pattern,before)!=re.findall(pattern,after):errors.append(msg)
    # New code, control sequences and escaped command boundaries must never reach TeX.
    if re.search(r'\\(?:input|include|write|open|read|special|catcode|csname|def|directlua|usepackage)|\^\^|(?<!\\)%',after):
        errors.append('含控制指令或注释')
    return errors

def request_sample(text,limit=60):
    """Shorten the list label only. Keep names like comments.py intact."""
    if len(text)<=limit:return text
    cut=limit-1
    token=r'[A-Za-z0-9_./@:+\\-]'
    if re.fullmatch(token,text[cut-1]) and re.fullmatch(token,text[cut]):
        word=re.search(token+r'+$',text[:cut])
        if word.start()>0:cut=word.start()
    return text[:cut].rstrip()+'…'

def fenced_code(text):
    """Keep each fenced block together, even inside quotes or an unfinished document."""
    blocks=[]
    fence=None
    for line in text.removeprefix('\ufeff').splitlines():
        body=re.sub(r'^(?:[ \t]*>[ \t]?)*[ \t]*','',line)
        if fence is None:
            opener=re.match(r'(`{3,}|~{3,})(.*)$',body)
            if not opener:continue
            mark,info=opener.groups()
            if mark[0]=='`' and '`' in info:continue
            fence=mark
            blocks.append([line])
        else:
            blocks[-1].append(line)
            tail=body.rstrip(' \t')
            if len(tail)>=len(fence) and not tail.strip(fence[0]):fence=None
    return blocks

def markdown_option_risks(t,after,source):
    """Compare the actual before/after documents, including fences outside the selected text."""
    hard,soft=safety_markdown(t['before'],after)
    updated=sm.markdown_splice(t,source,after)
    if fenced_code(source.decode('utf8'))!=fenced_code(updated.decode('utf8')):
        if not any('代码' in label for label in soft):soft.append('代码块内容或边界变化')
    return hard,soft

@contextmanager
def revision_log(path):
    check(path.resolve()==path and (not path.exists() or path.stat().st_nlink==1),'回执路径不安全')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('ab+') as log:
        log.seek(0,2)
        if log.tell():
            log.seek(-1,2)
            check(log.read(1)==b'\n','回执末行不完整，请核对修订记录')
        yield log

def append_events(log,events):
    payload=''.join(dumps(e)+'\n' for e in events).encode()
    if log.write(payload)!=len(payload):raise OSError('修订记录未完整写入')
    log.flush()
    os.fsync(log.fileno())

def receipt_state(backup,info,status,**extra):
    info.update(status=status,**extra)
    tmp=backup/('receipt-'+ident()+'.tmp')
    try:
        durable(tmp,dumps(info).encode())
        os.replace(tmp,backup/'receipt.json')
    finally:
        tmp.unlink(missing_ok=True)



def safety_markdown(before,after):
    """Return (hard_errors, soft_risks) for general Markdown editing."""
    hard=[];soft=[]
    if before==after: hard.append('原句与建议相同')
    before,after=map(sm.lf,(before,after))
    if '\r' in after or '\x00' in after: hard.append('含不支持的控制符')
    if any(x in after for x in ('\u2028','\u2029','\u0085')): hard.append('特殊换行符')
    parts,opts=sm.pieces(before),sm.pieces(after)
    if len(parts)!=len(opts) or any(not s.strip() for s in opts):
        soft.append('段落数或空行分隔发生变化')
    for pattern,msg in [
        (r'\$\$[\s\S]*?\$\$|\$[^$\n]+\$','数学公式变化'),
        (r'```[\s\S]*?```|`[^`\n]+`','代码块或行内代码变化'),
        (r'!?\[[^\]]*\]\([^)]+\)','链接或图片引用变化'),
        (r'(?m)^#{1,6}\s+','标题层级变化'),
        (r'(?<!\w)[+\-−±]?\d+(?:[.,]\d+)*|[+\-−±]?\d+(?:[.,]\d+)*|[<>≤≥=≈×÷±→↑↓]','数字、比较符或正负号变化'),
        (r'(?<![a-zA-Z])(?:dB|deg|mm|km|Hz|MHz|m|s|ms|pp|AP|mAP|MAE|RMSE|IoU|Bias|Box|Mask|Recall)(?![a-zA-Z])|百分点|百分比|[%％°]','关键指标或单位变化'),
        (r'不|并非|没有|未|无|否|仅|无法|不能|并不|\b(?:not|never|without|no|only)\b','否定或限制词变化'),
    ]:
        if re.findall(pattern,before)!=re.findall(pattern,after):
            soft.append(msg)
    if fenced_code(before)!=fenced_code(after) and not any('代码' in label for label in soft):
        soft.append('代码块内容或边界变化')
    return hard,soft

def durable(p,b):
    with p.open('xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())

class Review:
    def __init__(self,root,folder,comment_check=None,*,mode='latex',main_file=MAIN,allowed_files=None,on_merge=None):
        self.root=Path(root).resolve()
        self.dir=Path(folder).resolve()
        self.mode=mode
        self.main_file=main_file
        self.allowed_files=list(allowed_files) if allowed_files is not None else list(ALLOW)
        self.on_merge=on_merge
        check(not self.dir.is_relative_to(self.root),'建议库必须在主稿目录外')
        self.dir.mkdir(parents=True,exist_ok=True)
        self.db=self.dir/'suggestions.sqlite3'
        self.comment_check=comment_check
        with closing(sqlite3.connect(self.db,timeout=10)) as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS requests(
                seq INTEGER PRIMARY KEY, id TEXT UNIQUE, data TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS pending(id TEXT PRIMARY KEY, data TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS identity(path TEXT PRIMARY KEY);""")
            db.execute('INSERT OR IGNORE INTO identity VALUES (?)',(str(self.root),))
            check(db.execute('SELECT COUNT(*) FROM identity').fetchone()[0]==1,'项目不匹配')
            db.commit()

    @contextmanager
    def tx(self,write=False):
        with closing(sqlite3.connect(self.db,timeout=12)) as db,db:
            if write: db.execute('BEGIN IMMEDIATE')
            yield db

    def source(self,f):
        check(f in self.allowed_files,'不支持修改此文件')
        p=self.root/f
        check(p.is_file() and p.resolve()==p and p.stat().st_nlink==1,'文件缺失或为链接，停止写入')
        return p
    def anchor(self,before,file='',prefix='',suffix=''):
        q=val(before,None)
        check(len(q)>=2,'请至少选择两个字符')
        if self.mode=='latex':
            check(not re.search(r'\\(?:section|subsection|input|include|begin\{paperfigure\})|(?<!\\)%',q),'请只选正文，避开结构命令和注释')
        found=[]
        for f in ([file] if file else self.allowed_files):
            if not file and not (self.root/f).exists():continue
            p=self.source(f)
            raw=p.read_bytes()
            s=raw.decode('utf8')
            i=0
            while (i:=s.find(q,i))>=0:
                end=i+len(q)
                line=s[s.rfind('\n',0,i)+1:i]
                ok_tex = self.mode!='latex' or ((f!=MAIN or i>=s.find(r'\begin{document}')>=0) and not re.search(r'(?<!\\)%',line))
                if ok_tex:
                    left=s[max(0,i-40):i];right=s[end:end+40]
                    found.append((f,digest(raw),len(s[:i].encode()),s[:i].count('\n')+1,left,right))
                i+=1
        if len(found)>1 and (prefix or suffix):
            found=[a for a in found if a[4].endswith(prefix) and a[5].startswith(suffix)]
        check(len(found)==1,'原句未唯一定位。请选取同一段内更长的纯正文，或在正文直接划选后重试。也可由助手用源文件原句提交。')
        f,h,pos,line,left,right=found[0]
        return dict(file=f,base=h,offset=pos,line=line,before=q,prefix=left,suffix=right)

    def get(self,db,rid):
        row=db.execute('SELECT data FROM requests WHERE id=?',(val(rid,32),)).fetchone()
        check(row,'找不到这条建议')
        return json.loads(row[0])
    def save(self,db,t):
        t['updated']=now()
        t['rev']+=1
        db.execute('INSERT INTO requests(id,data) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',(t['id'],dumps(t)))
    def current(self,t):
        if t.get('note_only'):return None
        p=self.source(t['file']);b=p.read_bytes()
        i=t['offset'];q=t['before'].encode()
        check(digest(b)==t['base'],'源文件已变化，请在新版本重新选择')
        if t.get('parts'):
            slices=sm.verified_slices(t,b)
            return p,b,slices[0][0],slices[-1][1]
        check(b[i:i+len(q)]==q,'源文件已变化，请在新版本重新选句')
        return p,b,i,i+len(q)
    def public(self,t):
        t=dict(t)
        try:self.current(t); stale=False
        except (OSError,ValueError):stale=True
        t['stale']=stale and t['status']=='open'
        return t
    def read(self,rid):
        with self.tx() as db:return self.public(self.get(db,rid))
    def listing(self):
        with self.tx() as db:
            items=[]
            for row, in db.execute('SELECT data FROM requests ORDER BY seq DESC'):
                t=self.public(json.loads(row))
                items.append({k:t[k] for k in ('id','file','line','rev','updated','status','stale','job')}|
                             {'comment_id':t.get('comment_id'),'batch':t.get('batch'),'note_only':bool(t.get('note_only')),'error':t.get('error',''),'sample':request_sample(t['before']),'count':len(t['options'])})
            return items
    def create(self,d,*,selection=None):
        a=selection if selection is not None else self.anchor(d.get('before'),d.get('file',''),val(d.get('prefix',''),None,False),val(d.get('suffix',''),None,False))
        check(not d.get('base') or a['base']==d['base'],'原文版本已变化')
        t=dict(**a,id=ident(),rev=0,created=now(),status='open',job='',options=[],
               rounds=[val(d.get('request',''),None,False) or '比较两种写法，保持原意和证据边界。'])
        if d.get('comment_id'):
            t.update(comment_id=val(d['comment_id'],128),comment_revision=int(d['comment_revision']))
            check(self.comment_check is not None,'须从正式批注入口核验 ID')
            self.comment_check(t)
        with self.tx(True) as db:self.current(t);self.save(db,t)
        return t
    def active(self,t,rev=None):
        check(t['status']=='open','本条已结束')
        if rev is not None:check(rev==t['rev'],'方案已更新，请查看最新版')
        return self.current(t)
    def submit(self,rid,d,job=None):
        with self.tx(True) as db:
            t=self.get(db,rid)
            late=bool(job and t['status']=='applied')
            current=None if late else self.active(t)
            check(d.get('base')==t['base'] and d.get('round')==len(t['rounds']),'版本或轮次不匹配，请重新读取请求')
            if job:check(t['job']==job,'任务已过期')
            agent=val(d.get('agent'),165)
            opts=d.get('options')
            check(isinstance(opts,list) and len(opts)>=1,'至少需要提交 1 个方案')
            for item in opts:
                check(isinstance(item,dict),'方案格式不符')
                after=val(item.get('after'),None)
                if t.get('parts'):after=sm.lf(after)
                elif '\r\n' in t['before']:after=sm.lf(after).replace('\n','\r\n')
                check(not any(o['agent']==agent and o['after']==after and o['round']==d['round'] for o in t['options']),'此智能体已提交同一方案')
                if late:
                    blocked=['原轮次已采纳，仅供对比'];soft_risks=[]
                elif t.get('note_only'):
                    blocked=['审阅建议，仅供参考'];soft_risks=[]
                elif self.mode=='markdown':
                    try:blocked,soft_risks=markdown_option_risks(t,after,current[1])
                    except ValueError as error:
                        # Preserve a non-applicable candidate for comparison and copying.
                        blocked,soft_risks=[str(error)],[]
                else:
                    blocked=safety(t['before'],after);soft_risks=[]
                t['options'].append(dict(id=ident(),title=val(item.get('title'),128),agent=agent,after=after,
                    why=val(item.get('why'),None),analysis=val(d.get('analysis',''),None,False),
                    recommended=item.get('recommended') is True,round=d['round'],blocked=blocked,soft_risks=soft_risks))
            if job: t.pop('error',None)
            self.save(db,t)
            return t
    def action(self,cmd,d):
        with self.tx(True) as db:
            t=self.get(db,d['id'])
            check(t['status']=='open' and t['rev']==d['rev'],'状态已变化，请刷新后再试')
            check(not t.get('batch') or cmd=='keep','批注请通过待办重新分配，核对并确认上下文')
            if cmd=='keep':
                check(not t['job'],'生成尚未完成');t.update(status='kept',job='')
            else:
                self.active(t)
                check(not t['job'],'正在生成方案，请稍候')
                if cmd=='refine':
                    t['runs']=[];t['rounds'].append(val(d.get('request'),None));t.pop('error',None)
                elif cmd=='generate':
                    status_label=d.get('initial_status','生成中')
                    t.update(job=ident(),runs=[dict(**s,status=status_label) for s in d['profiles']]);t.pop('error',None)
                else:raise ValueError('操作不支持')
            self.save(db,t)
            return t
    def result(self,rid,job,index,message):
        with self.tx(True) as db:
            t=self.get(db,rid)
            if t['job']!=job:return
            t['runs'][index]['status']=message
            if not any(r['status'] in ('生成中','排队中') for r in t['runs']):t['job']=''
            self.save(db,t)
    def failure(self,rid,job,error):
        with self.tx(True) as db:
            t=self.get(db,rid)
            if t['job']==job:
                t.update(job='',runs=[],error=error)
                self.save(db,t)
    def restart(self):
        for t in self.listing():
            if t['job']:self.failure(t['id'],t['job'],'上一次生成已中断，请重新发起')
    def markdown_text(self):
        check(self.mode=='markdown' and self.main_file.lower().endswith('.md'),'此操作仅用于 Markdown 主源')
        blob=self.source(self.main_file).read_bytes()
        text=blob.decode('utf-8-sig')
        return dict(base=digest(blob),file=self.main_file,text=sm.lf(text))

    @staticmethod
    def markdown_bytes(original,snap,value,details=False):
        raw=original.decode('utf-8-sig')
        # Restore the source line endings. Keep the existing BOM, final newline and untouched regions.
        old=snap['text']
        left=0
        while left<min(len(old),len(value)) and old[left]==value[left]:left+=1
        right=0
        while right<min(len(old),len(value))-left and old[-right-1]==value[-right-1]:right+=1
        def raw_offset(pos):
            return pos+sum(1 for j,m in enumerate(re.finditer(r'\r\n',raw)) if m.start()-j<pos)
        i,j=raw_offset(left),raw_offset(len(old)-right)
        changed=sm.restore_breaks(value[left:len(value)-right],raw[i:j],raw)
        result=raw[:i]+changed+raw[j:]
        check(sm.lf(result)==value,'换行转换失败，原文未改动。')
        saved=(b'\xef\xbb\xbf' if original.startswith(b'\xef\xbb\xbf') else b'')+result.encode()
        return (saved,raw,i,j,changed) if details else saved

    def save_markdown(self,d,*,snapshot=None,reason=None):
        """Save exactly the active Markdown document. Never accept a path from the client."""
        snap=self.markdown_text()
        check(snap['base']==d.get('base'),'文件已在其他窗口更改。当前内容仍在，请复制后再重新打开。')
        value=d.get('text')
        check(isinstance(value,str) and not re.search(r'[\x00\r\ud800-\udfff]',value),'内容包含无法保存的字符。')
        if value==snap['text'] and (snapshot is None or digest(snapshot)==snap['base']):return dict(base=snap['base'])
        p=self.source(self.main_file)
        original=p.read_bytes()
        check(digest(original)==snap['base'],'文件已变化，当前编辑保留在窗口中。')
        saved,raw,i,j,changed=self.markdown_bytes(original,snap,value,True)
        if snapshot is not None:
            check(sm.lf(snapshot.decode('utf-8-sig'))==value,'历史内容校验失败')
            saved=snapshot
        key='edit-'+ident()
        backup=self.dir/'backups'/key
        check(backup.resolve()==backup,'备份路径异常')
        backup.mkdir(parents=True,exist_ok=False)
        durable(backup/p.name,original)
        info=dict(file=self.main_file,base=snap['base'],after_hash=digest(saved),event=key,at=now())
        receipt_state(backup,info,'pending',file_saved=False)
        event=dict(event_type='revision',event_id=key,date=info['at'][:10],actor='author',
                   target_type='document',file=self.main_file,source_file=self.main_file,
                   section=self.main_file,from_version=info['base'],to_version=info['after_hash'],
                   anchor=dict(quote=changed[:160],prefix=raw[:i][-24:],suffix=raw[j:j+24]),
                   before_snippet=raw[i:j][:240],after_snippet=changed[:240],
                   reason_tag=reason or '手动保存',trigger=reason or '作者保存 Markdown',why=reason or '作者直接编辑全文')
        written=False
        try:
            with revision_log(self.dir/'revision_ledger.jsonl') as log:
                locked_update(self.source(self.main_file),original,saved)
                written=True
                append_events(log,[event])
            receipt_state(backup,info,'success',file_saved=True)
        except Exception as exc:
            if not written:
                # A write failure can itself be followed by a failed rollback. Check the bytes.
                try:observed=digest(self.source(self.main_file).read_bytes())
                except (ValueError,OSError):observed=None
                if observed==info['base']:
                    receipt_state(backup,info,'failed',file_saved=False,error=type(exc).__name__)
                    raise
                if observed!=info['after_hash'] or isinstance(exc,ValueError):
                    try:receipt_state(backup,info,'pending',file_saved=None,observed=observed,error=type(exc).__name__)
                    except OSError:pass
                    raise ValueError('磁盘内容待核对，编辑内容仍在本窗口。备份编号 '+key) from exc
            # Report the new base even if the audit disk failed. Do not repeat a completed save.
            try:receipt_state(backup,info,'pending',file_saved=True,error=type(exc).__name__)
            except OSError:pass
            return dict(base=info['after_hash'],warning='文件已保存，修订记录待核对。备份编号 '+key)
        return dict(base=info['after_hash'])


    def preview(self,d):
        with self.tx() as db:
            t=self.get(db,d['id']);current=self.active(t,None if d.get('_confirmed') else d['rev'])
            check(not t.get('note_only'),'仅分析的意见不能直接写入')
            opt=next((o for o in t['options'] if o['id']==d['option']),None)
            check(opt,'候选不存在')
            if self.mode=='markdown':
                hard,soft=markdown_option_risks(t,opt['after'],current[1])
                check(not opt['blocked'] and not hard,'候选包含不支持的控制符或与原句相同')
                opt=dict(opt,soft_risks=soft)
            else:
                check(not opt['blocked'] and not safety(t['before'],opt['after']),'候选不存在或有受保护内容变化')
            check(opt['round']==len(t['rounds']),'仅可采纳当前轮次方案')

            check(not t.get('note_only'),'分析建议不能写入')
            if t.get('comment_id'):self.comment_check(t)
            return t,opt
    def merge(self,d,force_risk=False):
        """Called only with a server-side challenge after the author's second click."""
        t,o=self.preview(d)
        if self.mode=='markdown' and o.get('soft_risks') and not force_risk:
            raise ValueError('检测到数值、公式、代码或结构变动，请勾选风险确认后再写入')
        with self.tx(True) as db:
            self.active(self.get(db,t['id']))
            check(not db.execute('SELECT 1 FROM pending').fetchone(),'检测到未完成的写入，请先核对备份和回执')
            p,b,i,j=self.current(t)
            new=(sm.markdown_splice if self.mode=='markdown' else sm.splice)(t,b,o['after'])
            key='ai-'+ident()
            backup=self.dir/'backups'/key
            backup.mkdir(parents=True,exist_ok=False)
            durable(backup/p.name,b)
            info=dict(id=t['id'],option=o['id'],file=t['file'],base=t['base'],after_hash=digest(new),event=key,at=now(),force_risk=bool(force_risk))
            receipt_state(backup,info,'pending',file_saved=False)
            db.execute('INSERT INTO pending VALUES (?,?)',(key,dumps(info)))
        write_began=False
        saved=None
        try:
            with self.tx(True) as db:
                fresh=self.get(db,t['id'])
                self.active(fresh)
                check(fresh['rounds']==t['rounds'] and o in fresh['options'],'请重新预览本轮方案')
                # Check the allowlisted destination and bytes again immediately before replacement.
                ledger=(self.root/'outputs'/'revision_ledger.jsonl') if self.mode=='latex' else (self.dir/'revision_ledger.jsonl')
                with revision_log(ledger) as log:
                    self.current(t)
                    try:
                        write_began=True
                        locked_update(p,b,new)
                    except ValueError:
                        write_began=False;raise
                    check(p.read_bytes()==new,'保存后文件不匹配，请核对备份')
                    event=dict(event_type='revision',event_id=key,date=now()[:10],actor=o['agent'],target_type='paragraph',
                        file=self.main_file,source_file=t['file'],from_version=t['base'],to_version=info['after_hash'],
                        section=t['file'],anchor=dict(quote=o['after'][:160],prefix=t['prefix'][-24:],suffix=t['suffix'][:24]),
                        before_snippet=t['before'],after_snippet=o['after'],reason_tag='作者确认',trigger=t['rounds'][-1],
                        comment_id=t.get('comment_id'),why=o['why'],force_risk=bool(force_risk))
                    events=[event]
                    if t.get('comment_id'):
                        events.append(dict(event_type='comment_result',event_id=key+'-comment',actor=o['agent'],date=now()[:10],
                            to_version=info['after_hash'],comment_id=t['comment_id'],ref_revision_id=key,
                            resolution='applied',why=o['why']))
                    append_events(log,events)
                receipt_state(backup,info,'success',file_saved=True)
                fresh.update(status='applied',chosen=o['id'],receipt=info)
                self.save(db,fresh)
                db.execute('DELETE FROM pending WHERE id=?',(key,))
                saved=fresh
        except Exception as exc:
            if p.exists() and (not write_began or digest(p.read_bytes())==t['base']):
                with self.tx(True) as db:db.execute('DELETE FROM pending WHERE id=?',(key,))
                receipt_state(backup,info,'failed',file_saved=False,error=type(exc).__name__)
                raise
            try:receipt_state(backup,info,'pending',file_saved=p.exists() and digest(p.read_bytes())==info['after_hash'],error=type(exc).__name__)
            except OSError:pass
            raise ValueError('文件状态已变，请核对备份和回执，禁止重复采纳。编号 '+key) from exc
        if saved and self.on_merge:
            try:self.on_merge(saved)
            except Exception:pass
        return saved
