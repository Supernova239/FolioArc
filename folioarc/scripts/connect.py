"""Local MCP + skill registration with an explicit preview and reversible writes."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from settings import HERE, SPACE, require
from platform_io import locked_update

NAMES = ('Codex', 'Antigravity', 'Claude Code', 'Cursor', 'Gemini CLI')
COMMANDS = (('codex',), ('agy', 'antigravity'), ('claude',), ('cursor', 'cursor-agent'), ('gemini',))


def locations(home):
    gemini = home / '.gemini'
    modern = gemini / 'config/mcp_config.json'
    legacy = gemini / 'antigravity/mcp_config.json'
    # An old installation without a current config directory keeps its own entry.
    agy = legacy if legacy.is_file() and not modern.parent.exists() else modern
    codex = Path(os.getenv('CODEX_HOME') or home / '.codex') if home == Path.home() else home / '.codex'
    return {
        'Codex': (codex / 'config.toml', 'mcp_servers'),
        'Antigravity': (agy, 'mcpServers'),
        'Claude Code': (home / '.claude.json', 'mcpServers'),
        'Cursor': (home / '.cursor/mcp.json', 'mcpServers'),
        'Gemini CLI': (gemini / 'settings.json', 'mcpServers'),
    }


def skills(home):
    return dict(zip(NAMES, [home / d / 'skills/folioarc/SKILL.md' for d in
                ('.agents', '.gemini/config', '.claude', '.cursor', '.gemini')]))


def detect(home=None):
    """Presence hints only. Never execute a discovered client or edit settings."""
    home = home or Path.home()
    local = Path(os.getenv('LOCALAPPDATA') or home / 'AppData/Local')
    apps = local / 'Programs'
    paths = {
        'Codex': [apps / 'OpenAI/Codex/bin/codex.exe', home / '.local/bin/codex'],
        'Antigravity': [local / 'agy/bin/agy.exe', apps / 'antigravity/Antigravity.exe',
                        home / '.local/bin/agy', home / '.antigravity/bin/agy', home / '.antigravity/antigravity-cli/bin/agy'],
        'Claude Code': [home / '.local/bin/claude', home / '.local/bin/claude.exe'],
        'Cursor': [apps / 'cursor/Cursor.exe', home / '.cursor/bin/cursor-agent'],
        'Gemini CLI': [home / '.local/bin/gemini'],
    }
    found = {}
    for name, cmds in zip(NAMES, COMMANDS):
        files = paths[name] + [Path(f) for c in cmds if (f := shutil.which(c))]
        exe = next((p for p in files if p.is_file()), None)
        cfg = locations(home)[name][0]
        found[name] = str(exe) if exe else ('发现配置文件' if cfg.is_file() else '')
    return found


def signature(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    require(not path.is_symlink(), '配置文件是链接，请核对路径')
    return path.read_bytes() if path.exists() else None


def change(path, old, new):
    if old == new:
        return
    if old is None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
            f.write(new)
    elif new is None:
        require(read(path) == old, '文件已变化，停止移除')
        path.unlink()
    else:
        locked_update(path, old, new)


def target(path):
    return SPACE / 'connectors' / signature(str(path).encode())


def read_record(path):
    raw = read(path)
    doc = json.loads(raw) if raw else {}
    # v3.2 recorded only the connector object.
    if 'command' in doc:
        doc = {'mcp': doc}
    return raw, doc


def skill_text():
    data = (HERE.parent / 'SKILL.md').read_text('utf-8')
    base = HERE.parents[1]
    launcher = base / ('FolioArc.cmd' if os.name == 'nt' else 'FolioArc.sh')
    data = data.replace('当前目录指本文件所在的 folioarc 文件夹。',
                        f'应用目录为 `{HERE.parent}`。没有 MCP 时使用本机启动器 `{launcher}`。')
    data = data.replace('(../docs/LINUX.md)', '(' + (base/'docs/LINUX.md').as_uri() + ')')
    data = data.replace('(references/使用手册.md)', '(' + (HERE.parent/'references/使用手册.md').as_uri() + ')')
    return data.encode('utf-8')


def project_root(root):
    require(root and str(root).strip(), '请选择项目目录')
    p = Path(root).expanduser().resolve(strict=True)
    require(p.is_dir() and p != p.parent and p != Path.home().resolve(), '请选择具体稿件项目，不能选择整个主目录或磁盘')
    for protected in (SPACE.resolve(), HERE.parent):
        require(not p.is_relative_to(protected) and not protected.is_relative_to(p), '请选择独立于应用和状态目录的稿件文件夹')
    return str(p)


def registration(name, root, remove, home):
    path, key = locations(home)[name]
    marker = target(path)
    saved, record = read_record(marker)
    raw = read(path)
    if key == 'mcp_servers':
        import tomlkit
        doc = tomlkit.parse((raw or b'').decode('utf-8-sig'))
        encode = lambda: tomlkit.dumps(doc).encode()
    else:
        text = (raw or b'').decode('utf-8-sig')
        doc = json.loads(text) if text.strip() else {}
        encode = lambda: (json.dumps(doc, indent=2, ensure_ascii=False) + '\n').encode()
    require(isinstance(doc, dict) and isinstance(doc.get(key, {}), dict), '客户端配置格式不兼容')
    if key not in doc:
        doc[key] = {}
    cfg = doc[key]
    before = cfg.get('folioarc')
    desired = dict(command=sys.executable, args=['-B', '-X', 'utf8', str(HERE/'bridge.py'), '--profile', marker.name])
    if os.environ.get('FOLIOARC_HOME') or os.environ.get('SPVPLUS_HOME'):
        desired['env'] = {'FOLIOARC_HOME': str(SPACE.parent)}
    skill = skills(home)[name]
    package = skill.parent.resolve() == HERE.parent.resolve()
    if not package:
        require(not skill.parent.is_symlink() and not skill.parent.is_junction(), f'{name} 的 Skill 目录已由其他安装管理')
    prior_skill = read(skill)
    current_hash = record.get('skill')
    if remove:
        require(record.get('mcp') and before == record['mcp'], f'{name} 的配置未登记或已由用户修改，已保留')
        del cfg['folioarc']
        next_record = None
        owned = current_hash and prior_skill and signature(prior_skill) == current_hash and not package
        content = None if owned else prior_skill
        action = '移除' if owned else '保留'
    else:
        require(before is None or before == record.get('mcp') or before == desired,
                f'{name} 已存在其他 FolioArc 配置，未覆盖')
        cfg['folioarc'] = desired
        content = prior_skill if package else skill_text()
        require(package or prior_skill in (None, content) or signature(prior_skill) == current_hash,
                f'{name} 的自定义 Skill 已存在，未覆盖')
        action = '复用' if content == prior_skill else ('安装' if prior_skill is None else '更新')
        history = list(dict.fromkeys([root, *record.get('recent', [])]))[:6]
        next_record = json.dumps(dict(mcp=desired, root=root, recent=history,
                                     skill=None if package else signature(content)), ensure_ascii=False).encode()
    cfg_bytes = raw if before == desired and not remove else encode()
    edits = [(path, raw, cfg_bytes), (skill, prior_skill, content), (marker, saved, next_record)]
    note = f'{name}  ·  MCP ' + ('移除' if remove else ('已连接' if before == desired else '登记')) + f'  ·  Skill {action}\n{path}\n{skill}'
    return edits, note


def plan(names, root=None, remove=False, home=None):
    """Prepare all files first. Recheck the entire snapshot before touching any client."""
    home = home or Path.home()
    names = list(dict.fromkeys(names))
    require(names and set(names) <= set(NAMES), '请先选择客户端')
    root = None if remove else project_root(root)
    edits, notes = [], []
    for name in names:
        rows, note = registration(name, root, remove, home)
        edits.extend(rows)
        notes.append(note)
    require(len({p.resolve() for p, _, _ in edits}) == len(edits), '配置目标路径冲突')
    def commit():
        require(all(read(p) == old for p, old, _ in edits), '预览后文件有变化，请重新预览')
        done = []
        try:
            for p, old, new in edits:
                if old == new:
                    continue
                change(p, old, new)
                done.append((p, old, new))
        except Exception as e:
            conflicts = []
            for p, old, new in reversed(done):
                try:
                    change(p, new, old)
                except Exception:
                    conflicts.append(str(p))
            if conflicts:
                raise ValueError('并发写入，以下文件需重新核对\n' + '\n'.join(conflicts)) from e
            raise
        return len(done)
    return '\n\n'.join(notes), commit


def prepare(name, root, remove=False, home=None):
    summary, commit = plan([name], root, remove, home)
    return locations(home or Path.home())[name][0], summary, commit


def recent(home=None):
    values = []
    for path, _ in locations(home or Path.home()).values():
        _, record = read_record(target(path))
        values.extend(record.get('recent', []))
    return list(dict.fromkeys(values))[:12]


def probe(name, home=None):
    """Test the registered stdio entry only if owned, unchanged and local."""
    home = home or Path.home()
    cfg, key = locations(home)[name]
    marker = target(cfg)
    raw, record = read_record(marker)
    require(raw and 'root' in record, '请先接入')
    project_root(record['root'])
    data = read(cfg).decode('utf-8-sig')
    if key == 'mcp_servers':
        import tomlkit
        parsed = tomlkit.parse(data)
    else:
        parsed = json.loads(data)
    entry = parsed[key]['folioarc']
    args = ['-B', '-X', 'utf8', str(HERE/'bridge.py'), '--profile', marker.name]
    require(entry == record['mcp'] and entry.get('command') == sys.executable and entry.get('args') == args, '连接配置已变动')
    skill = skills(home)[name]
    body = read(skill)
    require(body and (skill.parent.resolve() == HERE.parent or signature(body)==record.get('skill')), 'Skill 已变动')
    payload = [dict(jsonrpc='2.0', id=1, method='initialize', params={'protocolVersion':'2025-06-18'}),
               dict(jsonrpc='2.0', method='notifications/initialized'),
               dict(jsonrpc='2.0', id=2, method='tools/list', params={})]
    proc = subprocess.run([sys.executable,*args], input=''.join(json.dumps(d)+'\n' for d in payload).encode(),
                          capture_output=True, timeout=12, check=True, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    info, listed = [json.loads(row)['result'] for row in proc.stdout.splitlines()]
    require(info['serverInfo']['name']=='folioarc' and len(listed['tools'])==6,'MCP 工具清单异常')
    return f"{name}  ·  MCP {info['serverInfo']['version']}  ·  6 项工具  ·  Skill 已核对\n{record['root']}"


def main():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    w = tk.Tk()
    w.title('FolioArc · 接入智能体')
    w.configure(bg='#FAF9F6')
    w.resizable(False, False)
    pane = tk.Frame(w, bg='#FAF9F6', padx=25, pady=21)
    pane.pack()
    def label(text, **kw):
        return tk.Label(pane, text=text, bg='#FAF9F6', **kw)
    label('接入智能体', fg='#234E70', font=('TkDefaultFont', 16, 'bold')).grid(row=0,column=0,sticky='w')
    label('MCP  +  Skill', fg='#58616A').grid(row=0,column=1,columnspan=2,sticky='e')
    label('勾选客户端，共用下方授权项目。未勾选的客户端保持原设置。').grid(row=1,column=0,columnspan=3,sticky='w',pady=(6,14))
    found, checked = detect(), {}
    for n, name in enumerate(NAMES,2):
        cfg = locations(Path.home())[name][0]
        registered = target(cfg).is_file()
        checked[name] = tk.BooleanVar(value=registered)
        tk.Checkbutton(pane,text=name,variable=checked[name],bg='#FAF9F6',activebackground='#FAF9F6',
                       anchor='w',width=18).grid(row=n,column=0,sticky='w',pady=2)
        status='已接入' if registered else ('已检测' if found[name] else '可手动勾选')
        label(status, fg='#234E70' if found[name] else '#676767').grid(row=n,column=1,sticky='w')
        label(Path(found[name]).name if found[name] else '', fg='#555').grid(row=n,column=2,sticky='e')
    ttk.Separator(pane).grid(row=7,column=0,columnspan=3,sticky='ew',pady=14)
    label('授权项目', fg='#234E70').grid(row=8,column=0,sticky='w')
    paths = recent()
    selected = ttk.Combobox(pane, values=paths, width=48)
    if paths:
        selected.set(paths[0])
    selected.grid(row=9,column=0,columnspan=2,sticky='ew',pady=8,padx=(0,6))
    def choose():
        folder = filedialog.askdirectory(title='仅授权此项目内的文件',parent=w)
        if folder:
            selected.set(folder)
    ttk.Button(pane,text='选择目录',command=choose).grid(row=9,column=2,sticky='ew')
    def names():
        return [name for name, value in checked.items() if value.get()]
    def apply(remove=False):
        try:
            if not remove and not selected.get().strip():
                choose()
                if not selected.get().strip():return
            note, commit = plan(names(),selected.get(),remove)
            scope = '' if remove else '本次授权项目\n'+project_root(selected.get())+'\n\n运行程序\n'+sys.executable+'\n'+str(HERE/'bridge.py')+'\n\n'
            if not messagebox.askokcancel('确认移除' if remove else '确认接入或切换',scope+note,parent=w):return
            commit()
            if remove:
                messagebox.showinfo('已移除','已移除所选连接，保留项目、历史和用户自管的 Skill。',parent=w)
            else:
                paths = recent()
                selected.configure(values=paths)
                messagebox.showinfo('已保存','\n'.join(probe(name) for name in names())+
                    '\n\n首次接入或应用迁移后请重启所选客户端。切换项目后下一次调用生效。',parent=w)
            for n, name in enumerate(NAMES,2):
                cfg = locations(Path.home())[name][0]
                pane.grid_slaves(row=n,column=1)[0].configure(text='已接入' if target(cfg).is_file() else ('已检测' if found[name] else '可手动勾选'))
        except Exception as e:
            messagebox.showerror('请核对连接',str(e),parent=w)
    def check():
        lines=[]
        for name in names():
            try:lines.append(probe(name))
            except Exception as e:lines.append(f'{name} · {e}')
        messagebox.showinfo('本机连接自检','\n\n'.join(lines) or '请先勾选客户端。',parent=w)
    bar = tk.Frame(pane,bg='#FAF9F6')
    bar.grid(row=10,column=0,columnspan=3,sticky='ew',pady=(10,0))
    ttk.Button(bar,text='连接自检',command=check).pack(side='left')
    ttk.Button(bar,text='移除接入',command=lambda:apply(True)).pack(side='left',padx=8)
    tk.Button(bar,text='一键接入 / 切换项目',command=apply,bg='#234E70',fg='white',relief='flat',padx=15,pady=6).pack(side='right')
    w.mainloop()


if __name__ == '__main__':
    main()
