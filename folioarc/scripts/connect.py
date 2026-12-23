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
    # Earlier records stored only the connector object.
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
    return f"{name}  ·  MCP 已就绪  ·  6 项工具  ·  Skill 已核对\n{record['root']}"


def main():
    import hub
    return hub.serve(initial_tab='connect')


if __name__ == '__main__':
    sys.exit(main())
