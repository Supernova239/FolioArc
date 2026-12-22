"""Preview and apply only FolioArc's local MCP entry, with conflict checks."""
import json, os, sys, time, hashlib
from pathlib import Path
from settings import HERE,SPACE,require,save
from platform_io import locked_update

def locations(home):
    return {
        "Codex": (Path(os.getenv('CODEX_HOME',home/'.codex'))/'config.toml','mcp_servers'),
        "Claude Code":(home/'.claude.json','mcpServers'),
        "Antigravity":(home/'.gemini/antigravity/mcp_config.json','mcpServers'),
        "Cursor":(home/'.cursor/mcp.json','mcpServers'),
        "Gemini CLI":(home/'.gemini/settings.json','mcpServers')
    }

def prepare(name,root,remove=False,home=None):
    path,key=locations(home or Path.home())[name]
    require(not path.is_symlink(),'配置文件为链接，请核对实际路径')
    raw=path.read_bytes() if path.exists() else None
    if key=='mcp_servers':
        import tomlkit
        doc=tomlkit.parse((raw or b'').decode('utf-8-sig'))
        encode=lambda:tomlkit.dumps(doc).encode()
    else:
        doc=json.loads((raw or b'{}').decode('utf-8-sig'))
        encode=lambda:(json.dumps(doc,indent=2,ensure_ascii=False)+'\n').encode()
    if key not in doc:doc[key]={}
    cfg=doc[key]
    desired={'command':sys.executable,'args':['-B','-X','utf8',str(HERE/'bridge.py'),'--root',str(root)]}
    before=cfg.get('folioarc')
    marker=SPACE/'connectors'/hashlib.sha256(str(path).encode()).hexdigest()
    known=json.loads(marker.read_bytes()) if marker.exists() else None
    if remove:
        require(known and known==before,'配置未由本安装登记或已变化，保留原值')
        del cfg['folioarc']
    else:
        require(before is None or before==known or before==desired,'同名配置已存在，未覆盖')
        cfg['folioarc']=desired
    content=encode()
    def commit():
        if raw is not None:
            require(path.read_bytes()==raw,'配置已改变，请重新预览')
            if before==desired and not remove:return
            backup=SPACE/'config-backups'/str(time.time_ns())/path.name
            save(backup,json.dumps({'folioarc':before},ensure_ascii=False).encode())
            if os.name!='nt':backup.chmod(0o600)
            locked_update(path,raw,content)
        else:
            path.parent.mkdir(exist_ok=True,parents=True)
            with os.fdopen(os.open(path,os.O_CREAT|os.O_WRONLY|os.O_EXCL,0o600),'wb') as f:f.write(content)
        if remove:marker.unlink(missing_ok=True)
        else:save(marker,json.dumps(desired).encode())
    return path,('移除 folioarc' if remove else json.dumps(desired,ensure_ascii=False,indent=2)),commit

def main():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    window=tk.Tk(); window.title('FolioArc · 接入智能体')
    frame=ttk.Frame(window,padding=22);frame.pack()
    ttk.Label(frame,text="选择客户端，为调用范围指定项目目录").pack(anchor='w')
    name=ttk.Combobox(frame,values=list(locations(Path.home())),state='readonly',width=39)
    name.current(0);name.pack(pady=12)
    def apply(remove):
        folder=None if remove else filedialog.askdirectory(title="仅授权本项目内打开文档")
        if not remove and not folder:return
        try:
            if folder:require(Path(folder).parent!=Path(folder),'请选择具体项目目录')
            path,preview,commit=prepare(name.get(),folder,remove)
            if messagebox.askokcancel("仅变更 FolioArc 配置",str(path)+'\n\n'+preview):
                commit()
                messagebox.showinfo("完成","重新启动所选客户端后刷新工具列表。")
        except Exception as e:messagebox.showerror("操作未完成",str(e))
    ttk.Button(frame,text="选择项目并预览",command=lambda:apply(False)).pack(fill='x')
    ttk.Button(frame,text="移除 FolioArc 接入",command=lambda:apply(True)).pack(fill='x',pady=6)
    window.mainloop()
if __name__=='__main__':main()
