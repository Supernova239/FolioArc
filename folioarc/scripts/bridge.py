"""FolioArc stdio MCP. Only user-issued, workspace-scoped grants can disclose text."""
import json, sys, os, re, time, secrets, subprocess, threading, hashlib
from pathlib import Path
from settings import SPACE, HERE, require, save
from version import VERSION
from urllib.request import Request,build_opener,ProxyHandler

ROOT=SPACE/"handoffs"
def grant_path(ticket):
    require(re.fullmatch(r'[0-9a-f]{48}',ticket or ''),'请从看板复制本轮授权码')
    return ROOT/(hashlib.sha256(ticket.encode()).hexdigest()+'.json')

def scope_for(t,keys):
    require(isinstance(keys,list) and all(x in ('neighbors','previous') for x in keys),'上下文选项无效')
    result={}
    if not t.get('note_only') and 'neighbors' in keys:
        result.update(prefix=t.get('prefix','')[-40:],suffix=t.get('suffix','')[:40])
    if not t.get('note_only') and 'previous' in keys:
        result['previous']=[o['after'] for o in t.get('options',[]) if o.get('round')==len(t['rounds'])-1][:2]
    return result

class Grants:
    def __init__(self,service,validate):
        self.service=service
        self.validate=validate
        self.items={}
        self.lock=threading.RLock()
    def issue(self,d,url):
        t=self.service.read(d["id"])
        require(t["status"]=="open" and not t["stale"] and t["rev"]==d["rev"],"选区已变更")
        self.validate(t)
        ticket=secrets.token_hex(24)
        record={'id':t['id'],'base':t['base'],'round':len(t['rounds']),'until':time.time()+1800}
        record['context']=scope_for(t,d.get('scope',[]))
        with self.lock:
            for k,v in list(self.items.items()):
                if v['until']<time.time():
                    self.items.pop(k)
                    grant_path(k).unlink(missing_ok=True)
            self.items[ticket]=record
            save(grant_path(ticket),json.dumps({'url':url,'until':record['until'],'project':str(self.service.root)}).encode())
        return {'ticket':ticket}
    def access(self,d):
        with self.lock:
            a=self.items.get(d["ticket"])
            require(a and a['until']>time.time(),"授权已失效，请重新交接")
            t=self.service.read(a['id'])
            require(a['base']==t['base'] and len(t['rounds'])==a['round'],"请求已换轮")
            if d['action']=='cancel':
                self.items.pop(d['ticket'])
                grant_path(d['ticket']).unlink(missing_ok=True)
                return {'cancelled':True}
            if d['action']=='status':
                return dict(status=t['status'],count=len(t['options']),stale=t['stale'],
                            read=bool(a.get('read')),submitted='receipt' in a,
                            remaining=max(0,int(a['until']-time.time())))
            if d['action']=='submit':
                fingerprint=hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
                if a.get("receipt")==fingerprint:return {"saved":True,"duplicate":True}
                require('receipt' not in a,'本次交接已经提交')
            require(t["status"]=="open" and not t['stale'],'正文或处理状态已变化')
            self.validate(t)
            if d['action']=='comments':
                return {'comments':[{'id':t['comment_id'],'text':t.get('comment_body','')}] if t.get('comment_id') else []}
            if d['action']=='read':
                a['read']=True
                return dict(id=t['id'],context=a['context'],before=t['before'],request=t['rounds'][-1],comment=t.get('comment_body',''),
                            base=t['base'],round=a['round'],analysis_only=bool(t.get('note_only')))
            require(d['action']=='submit','无此操作')
            self.service.submit(t['id'],dict(base=a['base'],round=a['round'],agent=d['agent'],
                      options=d['options'],analysis=d.get('analysis','')))
            a['receipt']=fingerprint
            return {"saved":True}

def schema(**props):
    return dict(type='object',properties=props,required=list(props),additionalProperties=False)

string={'type':'string'}
opt=schema(title=string,after=string,why=string,recommended={'type':'boolean'})
TOOLS={
 'open':('Open a user-named manuscript under the configured project root. No edits.',schema(file=string)),
 'comments':('List only the comment authorized by this ticket.',schema(ticket=string)),
 'cancel':('Revoke this handoff only. Other tasks and submitted candidates are kept.',schema(ticket=string)),
 'read':('Read the exact selection and comment authorized by a board ticket.',schema(ticket=string)),
 'submit':('Submit candidates for author review. Never applies a change.',schema(ticket=string,agent=string,options={'type':'array','items':opt,'minItems':1,'maxItems':6})),
 'status':('Read the ticket status and number of candidates.',schema(ticket=string))
}

def tool(name,d,root):
    require(name in TOOLS and set(d)==set(TOOLS[name][1]['properties']),'参数不匹配')
    if name=='open':
        require(root and root.is_dir() and root.parent!=root,'请为连接器限定论文根目录')
        path=(root/d['file']).resolve(strict=True)
        require(path.is_file() and path.is_relative_to(root),'文件超出所选项目范围')
        entry=[sys.executable,'-B','-X','utf8',str(HERE/'run.py')]
        env=os.environ.copy()
        env.pop('SPVPLUS_ID',None)
        quiet=['--no-open'] if env.get('FOLIOARC_NO_OPEN')=='1' else []
        def call(*args):
            p=subprocess.run(entry+list(args),env=env,cwd=HERE,stdin=subprocess.DEVNULL,capture_output=True,timeout=55)
            require(p.returncode==0,'未能在当前项目打开稿件')
            return p.stdout.decode('utf8')
        if path.suffix.lower() in ('.tex','.md'):
            output=call('bind','--root',str(root),'--main',path.relative_to(root).as_posix())
            keys=re.findall(r'(?m)^FOLIOARC_PROJECT_ID=([0-9a-f]{24})\r?$',output)
            require(len(keys)==1,'无法确定项目')
            key=keys[0]
            c=json.loads((SPACE/'projects'/key/'binding.json').read_bytes())
            require(Path(c['root'])==root and root/c['main']==path,'项目已切换')
            env['SPVPLUS_ID']=key
            text=call('open',*quiet)
        else:text=call('studio',str(path),*quiet)
        urls=re.findall(r'(?:LIVE|FILES)_URL=(http://127\.0\.0\.1:\d+/[^\s]*)',text)
        require(urls,'看板没有返回地址')
        return {'url':urls[-1]}
    ref=json.loads(grant_path(d['ticket']).read_bytes())
    require(ref['until']>time.time() and re.fullmatch(r'http://127\.0\.0\.1:\d+/',ref['url']),'授权过期')
    require(root and root.is_dir() and root.parent!=root and Path(ref['project']).resolve().is_relative_to(root),'交接来自另一项目')
    req=Request(ref['url']+'api/ai/bridge',data=json.dumps(dict(action=name,**d)).encode(),
                headers={'Content-Type':'application/json','Origin':ref['url'][:-1]})
    with build_opener(ProxyHandler({})).open(req,timeout=15) as response:
        return json.load(response)

def rpc(request,root):
    method=request.get('method')
    if 'id' not in request:return
    reply={'id':request['id'],'jsonrpc':'2.0'}
    if method=='initialize':
        ver=request.get('params',{}).get('protocolVersion')
        result=dict(protocolVersion=ver if ver in ('2024-11-05','2025-03-26','2025-06-18','2025-11-25') else '2025-11-25',
                    capabilities={'tools':{'listChanged':False}},serverInfo={'name':'folioarc','version':VERSION})
    elif method=='ping':result={}
    elif method=='tools/list':
        result={'tools':[dict(name='folioarc_'+k,description=v[0],inputSchema=v[1]) for k,v in TOOLS.items()]}
    elif method=='tools/call':
        try:
            m=request['params']
            require(m['name'].startswith('folioarc_'),'未知工具')
            value=tool(m['name'][9:],m.get('arguments',{}),root)
            result=dict(content=[dict(type='text',text=json.dumps(value,ensure_ascii=False))])
        except Exception as e:
            result=dict(isError=True,content=[dict(type='text',text=str(e) if type(e)==ValueError else '连接不可用、授权过期或源文已变化')])
    else:return dict(reply,error={'code':-32601,'message':'Unknown method'})
    return dict(reply,result=result)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    source=parser.add_mutually_exclusive_group()
    source.add_argument('--root',type=Path)
    source.add_argument('--profile')
    args=parser.parse_args()
    root=args.root.resolve() if args.root else None
    for raw in sys.stdin.buffer:
        try:
            request=json.loads(raw)
            if args.profile and request.get('method')=='tools/call':
                # Resolve each invocation against the current grant, including long-lived hosts.
                root=None
                try:
                    require(re.fullmatch('[0-9a-f]{64}',args.profile),'无效配置')
                    profile=json.loads((SPACE/'connectors'/args.profile).read_bytes())
                    p=Path(profile['root'])
                    if p.is_absolute() and p.is_dir() and p.resolve()==p:
                        root=p
                except (OSError,ValueError,KeyError,TypeError):
                    pass
            data=rpc(request,root)
            if data is None:continue
        except Exception:data={'jsonrpc':'2.0','id':None,'error':{'code':-32600,'message':'Invalid request'}}
        print(json.dumps(data),flush=True)
