"""CLI clients receive the user-approved fragment through stdin, never a command string."""
import json
import shutil
from client_setup import NAMES,client,verify

def invocation(profile,folder,prompt):
    k=next(k for k,v in NAMES.items() if v==profile["provider"])
    path=verify(k,client(k))
    args=[str(path)]
    if path.suffix=='.js':
        node=str(path.with_name("node.exe")) if k=="cursor" else shutil.which("node")
        if not node:raise ValueError("此客户端需要 Node.js")
        args.insert(0,node)
    if k=="claude":
        args+=["-p","--tools","","--disable-slash-commands","--strict-mcp-config",
               "--output-format","stream-json","--verbose","--include-partial-messages",
               "--json-schema",(folder/"schema.json").read_text("utf8")]
        if not profile.get("session"):args+=["--no-session-persistence"]
    elif k=="gemini":
        args+=["--approval-mode","plan","--output-format","stream-json","--prompt","Review the supplied text only. Return JSON."]
    elif k=="cursor":
        args+=["--print","--mode","ask","--output-format","stream-json","--stream-partial-output"]
    else:raise ValueError("未知客户端")
    if k!="claude":
        prompt+="\nOutput JSON schema:\n"+(folder/"schema.json").read_text("utf8")
    if profile.get("session"):args.extend(["--resume",profile["session"]])
    return args,prompt.encode("utf8")

def result(raw):
    last=None
    text=[]
    for line in raw.decode("utf-8","replace").splitlines():
        try:e=json.loads(line)
        except ValueError:continue
        if not isinstance(e,dict): continue
        if e.get("type")=="result":
            if e.get("is_error") or e.get("status")=="error":raise ValueError("客户端未完成，请检查登录与授权")
            last=e.get("structured_output") or e.get("result") or last
        elif e.get("type")=="message" and e.get("role")=="assistant" and isinstance(e.get("content"),str):
            text.append(e["content"])
        elif isinstance(e.get("options"),list):last=e
    last=last or "".join(text)
    if isinstance(last,str):
        last=last.strip().removeprefix("```json").removesuffix("```").strip()
        try:last=json.loads(last)
        except ValueError:raise ValueError("客户端没有返回完整的 JSON 候选") from None
    if not isinstance(last,dict) or not isinstance(last.get("options"),list):
        raise ValueError("候选格式错误")
    return last
