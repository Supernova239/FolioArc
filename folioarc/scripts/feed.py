"""Expose only assistant output. No tool arguments, private events or reasoning."""
import sys,json,subprocess,time,os,re,threading,queue
from pathlib import Path
def decode_fragment(s):
 # Decode complete JSON escapes even when a delta ends within a surrogate pair.
 s=re.sub(r'\\u[0-9a-fA-F]{0,3}$|\\$','',s)
 try:return json.loads('"'+s+'"').encode('utf8','ignore').decode()
 except ValueError:return ''
def preview(s):
 out=[]
 for m in re.finditer(r'(?:^|[{,])\s*"(after|title|analysis)"\s*:\s*"((?:[^"\\]|\\.)*)',s,re.S):
  if m[1]=='analysis':continue
  v=decode_fragment(m[2])
  if v:out.append(v)
 return '\n\n'.join(out)[:32000]
class Stream:
 def __init__(self,kind,callback):
  self.kind=kind;self.write=callback;self.s='';self.old=''
 def line(self,raw):
  try:x=json.loads(raw)
  except Exception:return
  if not isinstance(x,dict):return
  if x.get('type')=='stream_event' and isinstance(x.get('event'),dict):x=x['event']
  if self.kind=='Codex':
   if x.get('method')!='item/agentMessage/delta':return
   value=x.get('params',{}).get('delta')
  else:
   tag=x.get('event',x.get('type',''))
   if tag=='step_update':
    u=x.get('step_update')
    if not isinstance(u,dict) or str(u.get('step_type','')).upper() not in ('AGENT_RESPONSE','ASSISTANT_MESSAGE','MODEL_RESPONSE','RESPONSE','ASSISTANT','MODEL_MESSAGE'):return
    tag='text_delta';x={'delta':u.get('text_delta')}
   if tag not in ('message','assistant','text_delta','assistant_message','message_delta','content_block_delta','assistant_delta','message_chunk'):return
   msg=x.get('message') or x
   if not isinstance(msg,dict) or msg.get('role','assistant')!='assistant':return
   value=msg.get('delta',msg.get('content',msg.get('text')))
   if isinstance(value,dict):value=value.get('text') if value.get('type','text_delta') in ('text','text_delta') else value.get('partial_json') if value.get('type')=='input_json_delta' else None
   if isinstance(value,list):value=''.join(t.get('text','') for t in value if isinstance(t,dict) and t.get('type')=='text')
   if value is True:value=msg.get('content',msg.get('text'))
  if not isinstance(value,str) or not value:return
  if self.kind!='Codex' and self.s and value.startswith(self.s):self.s=value
  else:self.s+=value
  if len(self.s)>250000:self.s=self.s[:250000]
  body=preview(self.s)
  if body and body!=self.old:self.old=body;self.write(body)
def rpc_args(exe):
 return [exe,'app-server','--stdio','--disable','shell_tool','--disable','apps','--disable','plugins','--disable','image_generation','-c','web_search="disabled"','-c','mcp_servers={}']
def rpc(exe,profile,prompt,folder,emit,probe=False):
 p=subprocess.Popen(rpc_args(exe),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),cwd=folder)
 def send(method,params=None,id=None):
  obj={'method':method}
  if params is not None:obj['params']=params
  if id is not None:obj['id']=id
  p.stdin.write((json.dumps(obj)+'\n').encode());p.stdin.flush()
 def read():
  while True:
   raw=p.stdout.readline()
   if not raw:raise ValueError('客户端未返回完整结果')
   e=json.loads(raw)
   if e.get('method') and 'id' in e:raise ValueError('已停止需要额外工具或权限的任务')
   if e.get('error'):raise ValueError('客户端拒绝请求')
   yield e
 events=read()
 try:
  send('initialize',{'clientInfo':{'name':'review_desk','title':'Review Desk','version':'2.1.0'},'capabilities':{'experimentalApi':False}},1)
  for e in events:
   if e.get('id')==1:break
  send('initialized')
  if probe:return True
  opts=dict(cwd=str(folder),approvalPolicy='never',sandbox='read-only',model=profile['slug'],ephemeral=True,config={'mcp_servers':{},'web_search':'disabled'})
  send('thread/start',opts,2)
  for e in events:
   if e.get('id')==2:break
  tid=e['result']['thread']['id']
  params=dict(threadId=tid,input=[{'type':'text','text':prompt,'text_elements':[]}],outputSchema=json.loads((folder/'schema.json').read_bytes()),approvalPolicy='never',sandboxPolicy={'type':'readOnly','networkAccess':False})
  if profile['effort']!='default':params['effort']=profile['effort']
  send('turn/start',params,3)
  final='';turn=None
  for e in events:
   if e.get('id')==3:turn=e['result']['turn']['id']
   method=e.get('method');a=e.get('params',{})
   if a.get('threadId')!=tid:continue
   if turn and a.get('turnId',turn)!=turn:continue
   if method=='item/agentMessage/delta':emit(e)
   if method=='item/completed' and a.get('item',{}).get('type')=='agentMessage':final=a['item']['text']
   if method=='turn/completed' and a['turn']['id']==turn:
    if a['turn']['status']!='completed' or not final:raise ValueError('生成不完整')
    json.loads(final);(folder/'reply.json').write_text(final,'utf8');return True
 finally:
  p.stdin.close()
  try:p.wait(timeout=2)
  except subprocess.TimeoutExpired:p.terminate();p.wait(3)
def framed(args,profile):
 return [sys.executable,'-B','-I','-X','utf8',str(Path(__file__).resolve()),args[0],profile['slug'],profile['effort']]
if __name__=='__main__':
 exe,slug,effort=sys.argv[1:];rpc(exe,dict(slug=slug,effort=effort),sys.stdin.buffer.read().decode(),Path.cwd(),lambda e:print(json.dumps(e),flush=True))
