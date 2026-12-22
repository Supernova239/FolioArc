"""Generic standalone Markdown review & AI editing workbench (reuses SPV + unlimited_patch)."""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, threading, time, uuid, webbrowser
from datetime import datetime
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

HOME = Path(__file__).resolve().parent
VENDOR = HOME / 'vendor'
SPV = VENDOR / 'scripts'
V5_ROOT = Path('')
from settings import SPACE
SESSIONS_ROOT = Path(os.environ.get('SPV_MD_SESSIONS', str(SPACE / 'md_sessions')))
OPENER = build_opener(ProxyHandler({}))

sys.path.insert(0, str(HOME))
sys.path.insert(0, str(SPV))


def _now() -> str:
    return datetime.now().isoformat(timespec='seconds')


def _norm_key(root: Path, main_rel: str) -> str:
    raw = os.path.normcase(str(root.resolve())) + '|' + os.path.normcase(main_rel).replace('\\', '/')
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def deterministic_port(root: Path, main_rel: str, start: int = 8100, span: int = 900) -> int:
    env_port = os.environ.get('SPV_MD_PORT') or os.environ.get('SPV_PORT')
    if env_port and env_port.isdigit():
        p = int(env_port)
        if 1024 <= p <= 65535:
            return p
    h = int(_norm_key(root, main_rel)[:8], 16)
    return start + (h % span)


def session_dir(root: Path, main_rel: str) -> Path:
    digest = _norm_key(root, main_rel)[:8]
    slug = re.sub(r'[^A-Za-z0-9_-]+', '_', Path(main_rel).stem).strip('_')[:24] or 'doc'
    return SESSIONS_ROOT / f'{slug}-{digest}'


def resolve_target(target_path: str | Path, fig_dir: str = '') -> tuple[Path, str, str]:
    """Resolve a user-supplied .md file or directory to (root, main_rel, fig_rel)."""
    p = Path(target_path).expanduser().resolve()
    if not p.exists():
        raise ValueError(f'路径不存在: {p}')
    if p.is_file():
        if p.suffix.lower() != '.md':
            raise ValueError('仅支持打开 .md 文件或包含 .md 文件的目录')
        root = p.parent
        main_rel = p.name
    else:
        root = p
        mds = sorted(
            f for f in root.rglob('*.md')
            if f.is_file() and not any(part.startswith('.') for part in f.relative_to(root).parts)
        )
        if not mds:
            raise ValueError(f'目录下未找到 .md 文件: {root}')
        preferred = [f for f in mds if f.parent == root and f.name.lower() in ('manuscript.md', 'main.md', 'paper.md', 'readme.md')]
        chosen = preferred[0] if preferred else mds[0]
        main_rel = chosen.relative_to(root).as_posix()

    # Guard against editing PROJECT derived Markdown directly (keep LaTeX single source of truth).
    if str(V5_ROOT) not in ('', '.') and V5_ROOT.exists():
        try:
            full = (root / main_rel).resolve()
            if full.is_relative_to(V5_ROOT.resolve()):
                raise ValueError('该 Markdown 属于 当前论文派生稿，请改用 Start.cmd 修改 LaTeX 主源（采纳后会自动同步更新 MD）。')
        except ValueError as exc:
            if '当前论文派生稿' in str(exc):
                raise

    fig_rel = ''
    if fig_dir:
        cand = (root / fig_dir).resolve()
        if cand.is_dir() and cand.is_relative_to(root.resolve()):
            fig_rel = cand.relative_to(root.resolve()).as_posix()
    else:
        for name in ('FIGURES', 'figures', 'images', 'assets', 'figs'):
            if (root / name).is_dir():
                fig_rel = name
                break
    return root, main_rel, fig_rel


def _verify(d: dict) -> bool:
    if not d or 'closed' in d:
        return False
    url = d.get('url', '')
    if not re.fullmatch(r'http://127\.0\.0\.1:\d{1,5}/', url):
        return False
    try:
        with OPENER.open(url + 'api/state', timeout=6) as r:
            data = json.load(r)
        return any(m.get('curr_rel') == d.get('main') for m in data.get('manuscripts', []))
    except Exception:
        return False


def _read_live(folder: Path) -> dict | None:
    lf = folder / 'live.json'
    if not lf.is_file():
        return None
    try:
        d = json.loads(lf.read_text(encoding='utf-8'))
        if _verify(d):
            return d
    except (OSError, ValueError):
        pass
    return None


def _store(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{uuid.uuid4().hex}.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, path)


_WORKBENCH_SCRIPT_RE = re.compile(
    r'(<script\b[^>]*\bid=["\']workbench-data["\'][^>]*>)[\s\S]*?(</script>)',
    re.I,
)


def _source_blocks(raw):
    """Recover offsets in reading order from the scanner's *original*, pre-render paragraphs."""
    import scan_project as scan
    lines = raw.splitlines(True)
    cursor = offset = 0
    for heading, paras in scan.split_into_sections(raw):
        for para in paras:
            rows = para.split('\n')
            while cursor < len(lines):
                line = lines[cursor]
                if line.strip() == rows[0].strip():
                    break
                stripped = line.strip()
                if stripped and not (
                    scan.HEADING_RE.match(line) or scan.TEX_SECTION_RE.match(line)
                    or re.fullmatch(r'<!--.*-->|[-*_]{3,}|\\(?:begin|end)\{abstract\}', stripped, re.I)
                ):
                    return  # Do not skip a non-structural line to find a later duplicate.
                offset += len(line)
                cursor += 1
            if cursor >= len(lines):
                return
            start = offset + len(lines[cursor]) - len(lines[cursor].lstrip())
            gap = False
            for row in rows:
                while cursor < len(lines) and lines[cursor].strip() != row.strip() and re.fullmatch(r'<!--.*-->', lines[cursor].strip()):
                    gap = True
                    offset += len(lines[cursor])
                    cursor += 1
                if cursor >= len(lines) or lines[cursor].strip() != row.strip():
                    return
                end = offset + len(lines[cursor].rstrip())
                offset += len(lines[cursor])
                cursor += 1
            fragment = raw[start:end]
            # Preserve CRLF, hard breaks and indentation at write time. Hidden comments are never selected.
            yield heading, para, None if gap or not fragment or '\r' in fragment.replace('\r\n','') else (start, end, fragment)


def _enable_markdown_reading(state, main_rel: str) -> None:
    import scan_project as scan
    orig_get = state.get_snapshot
    cache = {}
    gate = threading.RLock()

    def wrapped_get(force: bool = False):
        with gate:
            ver, data, html_text = orig_get(force=force)
            if cache.get('data') is data and cache.get('version') == ver:
                return ver, data, cache['html']
            for ms in data.get('manuscripts', []):
                if ms.get('curr_rel') != main_rel:
                    continue
                ms.update(reader_symbols={}, reading_ready=True, reader_mode='markdown')
                try:
                    blob = (Path(state.root) / main_rel).read_bytes()
                    raw = blob.decode('utf-8')
                except (OSError, UnicodeError):
                    raw = ''
                ok = raw and scan.short_hash(raw) == ms['content_hash']
                ms['source_sha'] = hashlib.sha256(blob).hexdigest() if ok else ''
                blocks = iter(_source_blocks(raw)) if ok else iter(())
                for sec in ms['sections']:
                    for p in sec['paragraphs']:
                        if p['kind'] == 'delete':
                            continue
                        heading, para, hit = next(blocks, ('', '', None))
                        reading = dict(kind='other',tex=p.get('plain',''),html=p.get('clean_html',''))
                        if (hit and sec['heading']==heading and p.get('block_kind','text')=='text'
                                and scan.strip_md_inline(para)==p['plain'] and not re.search(r'<!--|-->',para)):
                            start, stop, fragment = hit
                            reading.update(kind='text',tex=fragment.replace('\r\n','\n'),source_at=start,source_end=stop)
                        p['reading'] = reading
            payload = json.dumps(data, ensure_ascii=False).replace('<',r'\u003c')
            patched, count = _WORKBENCH_SCRIPT_RE.subn(lambda m: m[1]+payload+m[2],html_text,count=1)
            if count != 1:
                raise RuntimeError('未找到看板数据，无法建立 Markdown 选区。')
            cache.update(data=data,version=ver,html=patched)
            return ver, data, patched

    state.get_snapshot = wrapped_get


def _pin_markdown_manuscript(spv, target_root: Path, main_rel: str):
    original = spv.pick_manuscripts

    def pinned(root, entries, meta, manuscript_override=None, baseline_override=None):
        if root.resolve() == target_root.resolve() and manuscript_override == main_rel:
            cands = [e for e in entries if e.rel_path == main_rel]
            if len(cands) == 1:
                active, _, _, _ = original(root, cands, meta, main_rel, None)
                if list(active.values()) == cands:
                    e = cands[0]
                    text = spv.read_manuscript_text(root, e.abs_path) or ''
                    e.lang, e.word_count = spv.detect_lang_and_count(text, e.abs_path.name)
                    return {e.lang: e}, {}, {e.lang: []}, {e.lang: {'source': 'cli-override', 'rel': main_rel}}
        return original(root, entries, meta, manuscript_override, baseline_override)

    spv.pick_manuscripts = pinned


def serve_markdown(target: str, fig_dir: str = '') -> int:
    import scan_project as spv, live_server, unlimited_patch, proposal_server
    root, main_rel, fig_rel = resolve_target(target, fig_dir)
    folder = session_dir(root, main_rel)
    folder.mkdir(parents=True, exist_ok=True)
    lock_file = (folder / 'viewer.lock').open('a+b')
    lock_file.seek(0)
    try:
        __import__("platform_io").lock_file(lock_file)
    except OSError:
        return 0

    unlimited_patch.install_backend(live_server)
    import socket, http.server
    class ExclusiveServer(http.server.ThreadingHTTPServer):
        allow_reuse_address=False
        def server_bind(self):
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
                self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            super().server_bind()
    # This viewer runs in a dedicated child process.
    live_server.http.server.ThreadingHTTPServer=ExclusiveServer
    _pin_markdown_manuscript(spv, root, main_rel)
    inbox = folder / 'inbox.json'
    preferred = deterministic_port(root, main_rel)

    def run_server(state, port=0, open_browser=False):
        if (HOME / 'folio_workbench.html').is_file():
            state.template_path = HOME / 'folio_workbench.html'
            _enable_markdown_reading(state, main_rel)
            state.get_snapshot(force=True)
        else:
            _enable_markdown_reading(state, main_rel)
            state.get_snapshot(force=False)
        server = None
        for cand_port in [preferred] + list(range(preferred + 1, min(preferred + 40, 65500))) + [0]:
            try:
                server = live_server.create_live_server(state, cand_port)
                break
            except OSError:
                continue
        if server is None:
            raise RuntimeError('无法绑定本地端口')
        proposal_server.attach(server, state, folder, mode='markdown', main_file=main_rel, allowed_files=[main_rel])
        d = {
            'mode': 'markdown',
            'ai_version': 3,
            'url': f'http://127.0.0.1:{server.server_port}/',
            'root': str(root),
            'main': main_rel,
            'fig_dir': fig_rel,
            'inbox': str(inbox),
            'session': str(folder),
            'pid': os.getpid(),
            'started': _now(),
            'token': uuid.uuid4().hex,
        }
        threading.Thread(target=server.serve_forever, daemon=True).start()
        _store(folder / 'live.json', d)
        stop = folder / 'stop.request'
        try:
            while not (stop.exists() and stop.read_text(encoding='utf-8').strip() == d['token']):
                time.sleep(0.5)
        finally:
            server.shutdown()
            server.stop_workers()
            server.server_close()
            _store(folder / 'live.json', {**d, 'closed': _now()})
        return 0

    spv.run_live_server = run_server
    flags = ['--root', str(root), '--manuscript', main_rel, '--serve', '--inbox', str(inbox)]
    if fig_rel:
        flags += ['--fig-dir', fig_rel]
    return spv.main(flags)


def open_markdown(target: str, fig_dir: str = '', no_open: bool = False) -> int:
    import platform_io as windows_io
    root, main_rel, fig_rel = resolve_target(target, fig_dir)
    folder = session_dir(root, main_rel)
    folder.mkdir(parents=True, exist_ok=True)
    d = _read_live(folder)
    if not d:
        args = [sys.executable, '-B', '-X', 'utf8', '-u', str(Path(__file__).resolve()), 'serve', str(root / main_rel)]
        if fig_rel:
            args += ['--fig-dir', fig_rel]
        windows_io.spawn_detached(args, HOME, folder / 'server.log')
        for _ in range(300):
            time.sleep(0.2)
            d = _read_live(folder)
            if d:
                break
    if not d:
        print(f'MD 看板未能启动，请检查日志：{folder / "server.log"}')
        return 1
    print(f'MD 审阅   {root / main_rel}')
    print(f'LIVE_URL={d["url"]}')
    print(f'INBOX_PATH={d["inbox"]}')
    if not no_open:
        webbrowser.open(d['url'])
    return 0


def list_sessions() -> list[dict]:
    if not SESSIONS_ROOT.is_dir():
        return []
    out = []
    for lf in sorted(SESSIONS_ROOT.glob('*/live.json')):
        try:
            d = json.loads(lf.read_text(encoding='utf-8'))
            d['alive'] = _verify(d)
            out.append(d)
        except (OSError, ValueError):
            continue
    return out


def stop_all() -> int:
    rc = 0
    for d in list_sessions():
        if not d.get('alive'):
            continue
        folder = Path(d['session'])
        (folder / 'stop.request').write_text(d['token'], encoding='utf-8')
        ok = False
        for _ in range(40):
            time.sleep(0.2)
            try:
                cur = json.loads((folder / 'live.json').read_text(encoding='utf-8'))
                if 'closed' in cur:
                    ok = True
                    break
            except (OSError, ValueError):
                pass
        if not ok:
            print(f'未能停止 MD 看板：{d.get("url")}')
            rc = 1
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='通用 Markdown 审阅与 AI 改稿看板')
    ap.add_argument('action', choices=['open', 'serve', 'status', 'stop-all'])
    ap.add_argument('target', nargs='?', default='')
    ap.add_argument('--fig-dir', default='')
    ap.add_argument('--no-open', action='store_true')
    args = ap.parse_args(argv)
    try:
        if args.action == 'stop-all':
            return stop_all()
        if args.action == 'status':
            items = list_sessions()
            if not items:
                print('通用 MD 看板：暂无活跃会话')
                return 0
            for d in items:
                state = '运行中' if d.get('alive') else '已停止'
                print(f'MD 看板 [{state}] {d.get("url")}  <-  {Path(d.get("root","")) / d.get("main","")}')
            return 0
        if not args.target:
            raise ValueError('请拖入或指定一个 .md 文件或包含 .md 的目录')
        if args.action == 'serve':
            return serve_markdown(args.target, args.fig_dir)
        return open_markdown(args.target, args.fig_dir, no_open=args.no_open)
    except Exception as exc:
        print(f'错误：{exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
