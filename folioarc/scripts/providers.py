"""Discover supported model/effort pairs. Never substitute a different provider or effort."""
import re, subprocess, json, hashlib, threading
from pathlib import Path
from projection import HOME, read, store
from revisions import check,now,dumps

from client_setup import NAMES,AGLIST,MODEL_CACHE,LEGACY,client,verify,record
_refresh=threading.Lock()
def refresh():
    AGY=client("agy")
    if not AGY.is_file():
        if record("agy"):raise ValueError("请在「配置本机」中重新选择 agy 命令行程序")
        return
    with _refresh:
        verify('agy',AGY)
        p=subprocess.run([str(AGY),'models'],capture_output=True,stdin=subprocess.DEVNULL,timeout=50,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        check(p.returncode==0,'Antigravity 模型目录获取失败，请检查登录和网络')
        ag={}
        for line in p.stdout.decode('utf8','replace').splitlines():
            slug,tab,label=line.partition('\t')
            if not tab or not re.fullmatch('[A-Za-z0-9._-]{1,100}',slug):continue
            m=re.fullmatch(r'(.+)-(none|low|medium|high|xhigh|max|ultra)',slug)
            name,e=m.groups() if m else (slug,'default')
            title=re.sub(r'\s+\((none|low|medium|high|xhigh|max|ultra)\)$','',label,flags=re.I) if m else label
            ag.setdefault(name,dict(label=title,levels={}))['levels'][e]=slug
        check(ag,'未识别 Antigravity 模型，原有目录保持不变')
        verify('agy',AGY)
        store(AGLIST,dict(fetched=now(),models=ag,client_sha512=record('agy').get('sha512')))
def client_status():
    return dict(packaged=not LEGACY,codex=client('codex').is_file(),agy=client('agy').is_file(),cache=MODEL_CACHE.is_file())
def catalog():
    out={}
    CODEX,AGY=client("codex"),client("agy")
    cache=MODEL_CACHE
    if CODEX.is_file() and cache.is_file():
        try:data=json.loads(read(cache))
        except (OSError,ValueError):data={}
        cm={}
        for m in (data.get('models') or []) if isinstance(data,dict) else []:
            if not isinstance(m,dict) or not m.get('slug'):continue
            if m.get('visibility')!='list' or not m.get('supported_in_api'):continue
            slug=m['slug']
            levels={e['effort']:slug for e in m.get('supported_reasoning_levels',[]) if e.get('effort')}
            cm[slug]=dict(label=slug,levels=levels or {'default':slug},default=m.get('default_reasoning_level'))
        if cm:out['Codex']=dict(fetched=data.get('fetched_at'),models=cm)
    if AGY.is_file() and AGLIST.is_file():
        try:
            ag=json.loads(read(AGLIST))
            if ag.get('models') and (not ag.get('client_sha512') or ag['client_sha512']==record('agy').get('sha512')):out['Antigravity']={k:v for k,v in ag.items() if k!='client_sha512'}
        except (OSError,ValueError,AttributeError):pass
    for k,label in NAMES.items():
        if label not in out and client(k).is_file() and k!='agy':
            out[label]=dict(models={'default':dict(label='客户端默认模型',levels={'default':'default'},default='default')})
    return out

def profiles(rows):
    cat=catalog()
    check(isinstance(rows,list) and 1<=len(rows)<=3,'可选 1 至 3 个智能体')
    selected=[]
    for row in rows:
        check(isinstance(row,dict),'请选择智能体')
        provider,model,effort=[row.get(k) for k in ('provider','model','effort')]
        try:slug=cat[provider]['models'][model]['levels'][effort]
        except (KeyError,TypeError):raise ValueError('当前模型或推理强度不可用，请刷新目录')
        selected.append(dict(provider=provider,model=model,effort=effort,slug=slug))
    return selected

def command(profile,folder,prompt):
    schema=folder/'schema.json'
    level=profile['effort']
    if profile['provider']=='Codex':
        CODEX=verify('codex',client('codex'))
        args=[str(CODEX),'exec','--ignore-user-config','--ephemeral','--skip-git-repo-check','--sandbox','read-only',
              '--disable','shell_tool','--disable','apps','--disable','plugins','--disable','image_generation',
              '-c','web_search="disabled"','--color','never','--output-schema',str(schema),
              '-o',str(folder/'reply.json')]
        if profile['slug']!='default':args.extend(['--model',profile['slug']])
        if level!='default':args+=['-c','model_reasoning_effort="'+level+'"']
        return args+['-'],prompt.encode('utf8')
    if profile['provider'] in ('Claude Code','Cursor','Gemini CLI'):
        from adapters import invocation
        return invocation(profile,folder,prompt)
    check(profile['provider']=='Antigravity','未知智能体')
    AGY=verify('agy',client('agy'))
    args=[str(AGY),'--no-server','--disable-slash-commands','--sandbox','--mode','plan',
          '--input-format','stream-json','--output-format','stream-json','--json-schema',str(schema),
          '--model',profile['slug']]
    if level!='default':args+=['--effort',level]
    return args,(dumps(dict(event='user',message=dict(content=prompt)))+'\n').encode('utf8')

import re
def response(profile,folder,p):
    if p.returncode:
        msg=p.stderr.decode('utf8','replace').lower()
        if '401' in msg or 'login' in msg:raise ValueError('请核对该平台的登录状态')
        if 'quota' in msg or 'rate limit' in msg:raise ValueError('额度或速率受限')
        raise ValueError('调用失败，请核对网络和模型权限。退出码 '+str(p.returncode))
    if profile['provider'] in ('Claude Code','Cursor','Gemini CLI'):
        from adapters import result
        return result(p.stdout)
    if profile['provider']=='Codex':return json.loads(read(folder/'reply.json'))
    for line in p.stdout.decode('utf8','replace').splitlines():
        if not line.startswith('{'):continue
        event=json.loads(line)
        if event.get('event')=='result':
            result=event['result']
            check(result.get('status')=='SUCCESS','Antigravity 未成功生成，检查账号或额度')
            for s in (result.get('structured_output'),result.get('response')):
                if isinstance(s,str):
                    if len(s)>800000:continue
                    # Only accept a complete final object, possibly preceded by prose.
                    text=s.strip().removesuffix(chr(96)*3).rstrip()
                    for m in list(re.finditer(r'\{\s*"(?:options|analysis)"\s*:',text))[-8:]:
                        try:s=json.loads(text[m.start():]);break
                        except ValueError:continue
                if not isinstance(s,dict) or not isinstance(s.get('analysis'),str):continue
                opts=s.get('options')
                if isinstance(opts,list) and len(opts)==2 and all(isinstance(o,dict) and all(isinstance(o.get(k),str) for k in ('after','title','why')) and o['after'].strip() and isinstance(o.get('recommended'),bool) for o in opts):return s
            raise ValueError('Antigravity 返回的两份候选不完整，请查看客户端状态')
    raise ValueError('Antigravity 没有返回结构化结果')
if __name__=='__main__':
    refresh()
    print({k:len(v['models']) for k,v in catalog().items()})
