"""Unified local web hub for launching reviews, connecting MCP clients, extensions and migration."""
import http.server
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path

import connect
import migrate
from settings import HERE, SPACE, require

ROOT = HERE.parents[1]
EXT_MODULES = ('lxml', 'PIL', 'pypdfium2', 'pdfminer', 'pypdf', 'latex2mathml', 'matplotlib')
EXT_PACKAGES = (
    'lxml>=5,<7', 'pillow>=10', 'pypdfium2>=5', 'pdfminer.six>=20250506',
    'pypdf>=5', 'latex2mathml==3.81.1', 'pywin32;sys_platform=="win32"',
    'rapidocr-onnxruntime==1.4.4', 'matplotlib>=3.8,<4',
)


def _find_app_browser():
    if os.environ.get('BROWSER'):
        return None
    if os.name == 'nt':
        roots = [
            Path(os.environ.get('PROGRAMFILES(X86)', '')),
            Path(os.environ.get('PROGRAMFILES', '')),
            Path(os.environ.get('LOCALAPPDATA', '')),
        ]
        rels = (
            'Microsoft/Edge/Application/msedge.exe',
            'Google/Chrome/Application/chrome.exe',
            'Chromium/Application/chrome.exe',
        )
        for base in roots:
            if not str(base):
                continue
            for rel in rels:
                cand = base / rel
                if cand.is_file():
                    return str(cand)
        for cmd in ('msedge', 'chrome'):
            hit = shutil.which(cmd)
            if hit:
                return hit
        return None
    for cmd in ('chromium', 'chromium-browser', 'google-chrome', 'microsoft-edge'):
        hit = shutil.which(cmd)
        if hit:
            return hit
    return None


def open_app_window(url):
    browser = _find_app_browser()
    if browser:
        try:
            subprocess.Popen(
                [browser, f'--app={url}', '--window-size=920,680'],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            return True
        except OSError:
            pass
    webbrowser.open(url)
    return False


def _pick_dialog(kind, title='', initial=''):
    if sys.platform.startswith('linux') and not os.getenv('DISPLAY'):
        raise ValueError('当前无图形桌面，请在输入框直接填写本机路径')
    code = (
        'import json, sys, tkinter as tk\n'
        'from tkinter import filedialog\n'
        'r = tk.Tk(); r.withdraw()\n'
        'try: r.attributes("-topmost", True)\n'
        'except Exception: pass\n'
        'kind, title, initial = sys.argv[1], sys.argv[2], sys.argv[3]\n'
        'kw = {"title": title}\n'
        'if initial: kw["initialdir"] = initial\n'
        'if kind == "files":\n'
        '    out = list(filedialog.askopenfilenames(**kw))\n'
        'else:\n'
        '    out = filedialog.askdirectory(**kw) or ""\n'
        'r.destroy()\n'
        'print(json.dumps(out, ensure_ascii=False))\n'
    )
    proc = subprocess.run(
        [sys.executable, '-B', '-X', 'utf8', '-c', code, kind, title, initial],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding='utf-8',
        timeout=300,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
    )
    if proc.returncode != 0:
        raise ValueError('无法打开系统选择框，请直接输入本机路径')
    raw = proc.stdout.strip().splitlines()
    return json.loads(raw[-1]) if raw else ([] if kind == 'files' else '')


def _active_project_info():
    marker = SPACE / 'active'
    if not marker.is_file():
        return None
    try:
        key = marker.read_text('utf-8').strip()
        binding = SPACE / 'projects' / key / 'binding.json'
        if not binding.is_file():
            return {'key': key, 'name': '上次审阅项目', 'root': '', 'main': ''}
        info = json.loads(binding.read_bytes())
        root = Path(info.get('root', ''))
        main = info.get('main', '')
        return {
            'key': key,
            'name': root.name or Path(main).name or '上次审阅项目',
            'root': str(root),
            'main': main,
        }
    except Exception:
        return {'key': '', 'name': '上次审阅项目', 'root': '', 'main': ''}


def _extension_status():
    try:
        import boot2
        boot2.enable()
    except Exception:
        pass
    present = [m for m in EXT_MODULES if importlib.util.find_spec(m)]
    missing = [m for m in EXT_MODULES if m not in present]
    ocr = bool(importlib.util.find_spec('rapidocr_onnxruntime'))
    return {
        'ready': not missing,
        'ocr': ocr,
        'present': len(present),
        'total': len(EXT_MODULES),
        'missing': missing,
        'packages': list(EXT_PACKAGES),
    }


def _clients_state(home=None):
    home = home or Path.home()
    found = connect.detect(home)
    locs = connect.locations(home)
    rows = []
    for name in connect.NAMES:
        cfg = locs[name][0]
        marker = connect.target(cfg)
        registered = marker.is_file()
        root = ''
        if registered:
            try:
                _, rec = connect.read_record(marker)
                root = rec.get('root', '')
            except Exception:
                root = ''
        hint = found[name]
        exe_name = Path(hint).name if hint and hint != '发现配置文件' else hint
        rows.append({
            'name': name,
            'registered': registered,
            'detected': bool(hint),
            'exe': exe_name,
            'root': root,
            'project': Path(root).name if root else '',
            'status': 'registered' if registered else ('detected' if hint else 'manual'),
        })
    return rows


def snapshot(home=None):
    home = home or Path.home()
    active = _active_project_info()
    return {
        'active': active,
        'clients': _clients_state(home),
        'recent': connect.recent(home),
        'extensions': _extension_status(),
        'platform': 'windows' if os.name == 'nt' else ('macos' if sys.platform == 'darwin' else 'linux'),
        'manual': (HERE.parent / 'references' / '使用手册.html').is_file(),
    }


def _launch_board(args):
    proc = subprocess.run(
        [sys.executable, '-B', '-X', 'utf8', *args],
        cwd=HERE,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=75,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
    )
    out = (proc.stdout or '') + '\n' + (proc.stderr or '')
    if proc.returncode != 0:
        msg = '\n'.join(line for line in out.strip().splitlines()[-4:] if line.strip())
        raise ValueError(msg or '未能打开文稿')
    urls = re.findall(r'(?:LIVE|FILES)_URL=(http://127\.0\.0\.1:\d+/\S*)', out)
    if not urls:
        raise ValueError('看板已启动，但未返回访问地址')
    return urls[-1]


def render_page(token, initial_tab='start'):
    tokens_css = (HERE / 'folio_tokens.css').read_text('utf-8')
    ui_css = (HERE / 'folio_ui.css').read_text('utf-8')
    raw = (HERE / 'hub.html').read_text('utf-8')
    tab = initial_tab if initial_tab in ('start', 'connect', 'tools') else 'start'
    return (
        raw.replace('/* FOLIO_TOKENS */', tokens_css)
        .replace('/* FOLIO_UI */', ui_css)
        .replace('__HUB_TOKEN__', token)
        .replace('__HUB_TAB__', tab)
        .encode('utf-8')
    )


def create_server(initial_tab='start', home=None):
    token = secrets.token_urlsafe(24)
    pending_plans = {}
    plan_lock = threading.Lock()
    state_lock = threading.Lock()
    install_state = {'running': False, 'error': '', 'done': False}

    class HubHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, fmt, *args):
            return

        def _send(self, code, data, ctype='application/json; charset=utf-8'):
            if isinstance(data, str):
                data = data.encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'same-origin')
            self.end_headers()
            self.wfile.write(data)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False))

        def _check_host(self):
            host = (self.headers.get('Host') or '').strip().lower()
            port = self.server.server_port
            return host in (f'127.0.0.1:{port}', f'localhost:{port}')

        def _check_post(self):
            if not self._check_host():
                return False
            origin = (self.headers.get('Origin') or '').strip().lower()
            port = self.server.server_port
            if origin not in (f'http://127.0.0.1:{port}', f'http://localhost:{port}'):
                return False
            hdr = self.headers.get('X-FolioArc-Token') or ''
            return secrets.compare_digest(hdr.encode(), token.encode())

        def do_GET(self):
            if not self._check_host():
                return self._json(403, {'error': '仅限本机访问'})
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            if path in ('/', '/index.html'):
                q = urllib.parse.parse_qs(parsed.query)
                tab = q.get('tab', [initial_tab])[0]
                return self._send(200, render_page(token, tab), 'text/html; charset=utf-8')
            if path == '/api/hub/state':
                data = snapshot(home)
                with state_lock:
                    data['installing'] = install_state['running']
                return self._json(200, data)
            if path == '/manual':
                p = HERE.parent / 'references' / '使用手册.html'
                if not p.is_file():
                    return self._json(404, {'error': '未找到离线手册'})
                html = p.read_text('utf-8').replace('../../docs/', '/docs/')
                return self._send(200, html, 'text/html; charset=utf-8')
            if path.startswith('/docs/'):
                name = path[len('/docs/'):]
                if not re.fullmatch(r'[A-Za-z0-9._-]+', name):
                    return self._json(404, {'error': '无效路径'})
                target_file = (ROOT / 'docs' / name).resolve()
                if not target_file.is_relative_to((ROOT / 'docs').resolve()) or not target_file.is_file():
                    return self._json(404, {'error': '文件不存在'})
                ext = target_file.suffix.lower()
                ctype = {'.png': 'image/png', '.svg': 'image/svg+xml', '.md': 'text/markdown; charset=utf-8'}.get(ext, 'application/octet-stream')
                return self._send(200, target_file.read_bytes(), ctype)
            return self._json(404, {'error': '未找到路径'})

        def do_POST(self):
            if not self._check_post():
                return self._json(403, {'error': '会话校验失败，请刷新页面'})
            try:
                length = int(self.headers.get('Content-Length') or '0')
                require(0 <= length <= 2 * 1024 * 1024, '请求过大')
                raw = self.rfile.read(length) if length else b'{}'
                d = json.loads(raw.decode('utf-8')) if raw.strip() else {}
                require(isinstance(d, dict), '请求格式无效')
                path = urllib.parse.urlsplit(self.path).path

                if path == '/api/hub/pick-files':
                    files = _pick_dialog('files', '选择一份或多份文稿')
                    return self._json(200, {'files': files})

                if path == '/api/hub/pick-dir':
                    initial = str(d.get('initial') or '')
                    if initial and not Path(initial).is_dir():
                        initial = ''
                    folder = _pick_dialog('dir', str(d.get('title') or '选择项目目录'), initial)
                    return self._json(200, {'dir': folder})

                if path == '/api/hub/open':
                    action = d.get('action')
                    if action == 'demo':
                        url = _launch_board(['run.py', 'demo', '--no-open'])
                    elif action == 'continue':
                        url = _launch_board(['run.py', 'open', '--no-open'])
                    elif action == 'files':
                        files = d.get('files') or []
                        require(isinstance(files, list) and files, '请先选择文稿文件')
                        clean = [str(Path(f).expanduser()) for f in files if str(f).strip()]
                        require(clean, '请先选择文稿文件')
                        url = _launch_board(['launcher.py', '--no-open', *clean])
                    else:
                        raise ValueError('不支持的启动操作')
                    return self._json(200, {'url': url})

                if path == '/api/hub/connect/plan':
                    names = d.get('names') or []
                    remove = bool(d.get('remove'))
                    root = None if remove else str(d.get('root') or '').strip()
                    note, commit = connect.plan(names, root, remove=remove, home=home)
                    plan_id = secrets.token_urlsafe(18)
                    now = time.monotonic()
                    with plan_lock:
                        for k, (exp, _) in list(pending_plans.items()):
                            if exp < now:
                                pending_plans.pop(k, None)
                        pending_plans[plan_id] = (now + 180, (names, remove, commit))
                    return self._json(200, {
                        'plan': plan_id,
                        'remove': remove,
                        'names': names,
                        'root': '' if remove else connect.project_root(root),
                        'executable': sys.executable,
                        'bridge': str(HERE / 'bridge.py'),
                        'summary': note,
                    })

                if path == '/api/hub/connect/commit':
                    plan_id = str(d.get('plan') or '')
                    with plan_lock:
                        item = pending_plans.pop(plan_id, None)
                    require(item and time.monotonic() <= item[0], '预览已过期，请重新确认')
                    names, remove, commit = item[1]
                    changed = commit()
                    results = []
                    if not remove:
                        for name in names:
                            try:
                                results.append({'name': name, 'ok': True, 'detail': connect.probe(name, home=home)})
                            except Exception as exc:
                                results.append({'name': name, 'ok': False, 'detail': str(exc)})
                    return self._json(200, {'changed': changed, 'remove': remove, 'results': results, 'state': snapshot(home)})

                if path == '/api/hub/connect/probe':
                    names = d.get('names') or []
                    require(names, '请先勾选客户端')
                    results = []
                    for name in names:
                        try:
                            results.append({'name': name, 'ok': True, 'detail': connect.probe(name, home=home)})
                        except Exception as exc:
                            results.append({'name': name, 'ok': False, 'detail': str(exc)})
                    return self._json(200, {'results': results, 'state': snapshot(home)})

                if path == '/api/hub/extensions/install':
                    with state_lock:
                        require(not install_state['running'], '扩展正在安装中，请稍候')
                        install_state.update(running=True, error='', done=False)
                    try:
                        import venv
                        import boot2
                        if not boot2.home.exists():
                            venv.EnvBuilder(with_pip=True).create(boot2.home)
                        py = boot2.home / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
                        proc = subprocess.run(
                            [str(py), '-m', 'pip', 'install', *EXT_PACKAGES],
                            stdin=subprocess.DEVNULL,
                            capture_output=True,
                            text=True,
                            encoding='utf-8',
                            errors='replace',
                            timeout=600,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                        )
                        if proc.returncode != 0:
                            tail = '\n'.join(proc.stderr.strip().splitlines()[-4:])
                            raise ValueError(tail or '扩展安装失败，请检查网络连接')
                        boot2.enable()
                        with state_lock:
                            install_state.update(running=False, done=True)
                        return self._json(200, {'ok': True, 'state': snapshot(home)})
                    except Exception as exc:
                        with state_lock:
                            install_state.update(running=False, error=str(exc))
                        raise

                if path == '/api/hub/migrate':
                    source = str(d.get('source') or '').strip()
                    require(source, '请选择旧版状态目录')
                    report = migrate.migrate(source)
                    return self._json(200, {'ok': True, 'report': report, 'state': snapshot(home)})

                if path == '/api/hub/quit':
                    self._json(200, {'ok': True})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return

                return self._json(404, {'error': '不支持的操作'})
            except Exception as exc:
                code = 409 if isinstance(exc, ValueError) else 500
                msg = str(exc) if isinstance(exc, ValueError) else f'操作未完成：{exc}'
                return self._json(code, {'error': msg})

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), HubHandler)
    server.hub_token = token
    server.hub_url = f'http://127.0.0.1:{server.server_port}/'
    return server


def serve(initial_tab='start', auto_open=True, print_url=False):
    server = create_server(initial_tab=initial_tab)
    url = server.hub_url + (f'?tab={initial_tab}' if initial_tab != 'start' else '')
    if print_url:
        print('HUB_URL=' + url, flush=True)
    if auto_open:
        threading.Timer(0.12, open_app_window, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    tab = 'connect' if '--connect' in sys.argv[1:] else 'start'
    no_open = '--no-open' in sys.argv[1:] or os.getenv('FOLIOARC_NO_OPEN') == '1'
    sys.exit(serve(initial_tab=tab, auto_open=not no_open, print_url='--print-url' in sys.argv[1:]))
