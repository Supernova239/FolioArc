"""Black-box browser + stdio contract against an isolated, unpacked FolioArc.

Run with the test interpreter, not the application interpreter. Never open
personal documents, credentials or real model clients in this suite.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler

from docx import Document
from playwright.sync_api import expect, sync_playwright
from reportlab.pdfgen.canvas import Canvas

APP = Path(sys.argv[1]).resolve()
LINUX = sys.platform.startswith('linux')
PYTHON = APP / '.folioarc-linux/bin/python' if LINUX else Path(sys.executable)
if os.name == 'nt' and (APP / 'runtime/python.exe').is_file():
    PYTHON = APP / 'runtime/python.exe'
SCRIPTS = APP / 'folioarc/scripts'
START = [APP / 'FolioArc.sh'] if LINUX else [PYTHON, '-B', '-X', 'utf8', SCRIPTS / 'launcher.py']
SHOTS = Path.cwd() / 'build/screens'
HTTP = build_opener(ProxyHandler({}))
ORIGINAL = 'We tested 3 samples [1].'
REVISED = 'We evaluated 3 samples [1].'


def eventually(check, seconds=12):
    end = time.monotonic() + seconds
    while not check():
        if time.monotonic() >= end:
            raise AssertionError(f'Timed out at line {check.__code__.co_firstlineno}')
        time.sleep(.1)


def read_json(url, token=None, **payload):
    req = Request(url)
    if token:
        req = Request(url, json.dumps(payload).encode(), {
            'Content-Type': 'application/json', 'X-SPV-Token': token,
            'Origin': url.partition('/api/')[0]})
    with HTTP.open(req, timeout=20) as response:
        return json.load(response)


class Board:
    def __init__(self, folder):
        self.folder = folder.resolve()
        self.env = dict(os.environ, FOLIOARC_HOME=str(folder / 'state'),
                        CODEX_HOME=str(folder / 'client'))
        self.env.pop('FOLIOARC_NO_OPEN', None)
        self.env.pop('SPVPLUS_ID', None)
        self.env.pop('SPV_PORT', None)
        self.url = None

    def command(self, *args):
        proc = subprocess.run([*START, *args], cwd=self.folder, env=self.env,
                              stdout=subprocess.PIPE, timeout=75, encoding='utf8', check=True)
        return proc.stdout

    def start(self, *files):
        output = self.command('--no-open', *files)
        url = re.findall(r'^(?:LIVE|FILES)_URL=(http://127\.0\.0\.1:\d+/\S*)', output, re.M)[-1]
        self.url = url.split('#')[0]
        self.state = read_json(self.url + 'api/state')
        assert self.url in self.command('--status')
        return url

    def post(self, action, **kw):
        return read_json(self.url + 'api/ai/' + action, self.state['live']['csrf_token'], **kw)

    def request(self):
        return self.post('create', content=self.state['manuscripts'][0]['content_hash'],
                         before=ORIGINAL, request='Keep the sample size and citation.')


@contextmanager
def session(browser):
    with tempfile.TemporaryDirectory(prefix='folio test ') as tmp:
        board = Board(Path(tmp))
        page = browser.new_page(viewport={'width': 1440, 'height': 868})
        page.set_default_timeout(12000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        try:
            yield board, page
            assert not errors, errors
        except Exception as exc:
            # This fixture owns all documents. Never dump state, tickets or model prompts.
            for log in (board.folder / 'state').glob('folioarc/projects/*/official/server.log'):
                for line in log.read_text('utf8', errors='replace').splitlines()[-30:]:
                    if re.search(r'Error:|Exception:|^  File ', line):
                        print(re.sub(r'[a-f0-9]{32,}', '[id]', line[:300]))
            if isinstance(exc, subprocess.CalledProcessError):
                print((exc.stdout or '')[-220:])
            raise
        finally:
            page.close()
            if (board.folder / 'state/folioarc/active').exists():
                board.command('--stop')


def shot(page, name):
    page.evaluate('document.fonts.ready')
    page.screenshot(path=SHOTS / (name + '.png'), animations='disabled')


def sample(board, page):
    page.goto(board.start('--demo'))
    paper = page.locator('#paper-stream')
    expect(paper).to_contain_text('我们使用合成样本')
    expect(paper.locator('math').first).to_be_attached()
    expect(page.locator('.fl-brand-label')).to_have_text('FolioArc')
    line = paper.get_by_text('我们采用相同的采样间隔').first
    line.scroll_into_view_if_needed()
    rect = line.evaluate("""e => {
        const walker = document.createTreeWalker(e, NodeFilter.SHOW_TEXT)
        let node
        while (node = walker.nextNode()) {
            if (node.data.includes('我们采用相同的采样间隔')) {
                const range = document.createRange()
                range.selectNodeContents(node)
                return range.getBoundingClientRect().toJSON()
            }
        }
    }""")
    y = rect['y'] + rect['height'] / 2
    page.mouse.move(rect['x'] + 1, y)
    page.mouse.down()
    page.mouse.move(rect['right'] - 1, y, steps=14)
    page.mouse.up()
    page.get_by_text('选区批注', exact=True).first.click()
    page.locator('#cmt-input').fill('请说明采样间隔。')
    page.locator('#fl-btn-save-cmt').click()
    inbox = Path(board.state['live']['inbox_path'])
    assert inbox.resolve().is_relative_to(board.folder)
    eventually(lambda: inbox.exists() and '请说明采样间隔' in str(json.loads(inbox.read_bytes())))
    page.reload()
    expect(page.locator('#fl-cnt-comments')).to_have_text('1')
    shot(page, 'tex-comment')
    print('PASS TeX, MathML, select, comment and reload')


@contextmanager
def mcp(board, project):
    process = subprocess.Popen([PYTHON, '-B', '-X', 'utf8', SCRIPTS / 'bridge.py', '--root', project],
                               cwd=board.folder, env=dict(board.env, FOLIOARC_NO_OPEN='1'),
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    serial = 0

    def rpc(method, **params):
        nonlocal serial
        serial += 1
        process.stdin.write(json.dumps(dict(jsonrpc='2.0', id=serial, method=method, params=params)).encode() + b'\n')
        process.stdin.flush()
        result = json.loads(process.stdout.readline())
        assert result['id'] == serial
        return result['result']

    def call(tool, reject=False, **args):
        result = rpc('tools/call', name='folioarc_' + tool, arguments=args)
        assert bool(result.get('isError')) == reject, tool
        if not reject:
            return json.loads(result['content'][0]['text'])

    try:
        assert rpc('initialize')['serverInfo']['name'] == 'folioarc'
        assert len(rpc('tools/list')['tools']) == 6
        yield call
    finally:
        process.stdin.close()
        process.wait(timeout=12)
        assert process.returncode == 0


def handoff(board, page):
    project = board.folder / '论文 demo'
    project.mkdir()
    file = project / 'draft.md'
    file.write_bytes(ORIGINAL.encode())
    with mcp(board, project) as call:
        call('open', file='../outside.md', reject=True)
        url = call('open', file=file.name)['url']
        assert board.start(file) == url
        row = board.request()
        cancelled = board.post('grant', id=row['id'], rev=row['rev'])['ticket']
        assert call('cancel', ticket=cancelled)['cancelled']
        call('read', ticket=cancelled, reject=True)
        page.goto(url)
        if LINUX:
            # Headless browsers may have no clipboard permission.
            page.evaluate("Object.defineProperty(navigator, 'clipboard', {value: undefined})")
        page.locator('[data-drawer-tab=ai]').click()
        page.get_by_role('button', name='交给原对话', exact=True).click()
        with page.expect_response('**/api/ai/grant') as grant:
            page.get_by_role('button', name='确认并复制交接指令').click()
        assert grant.value.ok, grant.value.status
        if LINUX:
            expect(page.locator('#ra-dialog')).to_contain_text('手动复制')
        text = page.locator('#ra-dialog textarea[readonly]').input_value()
        ticket = re.search('[0-9a-f]{48}', text)[0]
        assert not call('status', ticket=ticket)['read']
        assert call('read', ticket=ticket)['before'] == ORIGINAL
        expect(page.locator('#ra-dialog')).to_contain_text('原对话已读取', timeout=8000)
        page.keyboard.press('Escape')
        page.get_by_role('button', name='交给原对话', exact=True).click()
        page.get_by_role('button', name='继续上次交接').click()
        assert ticket in page.locator('#ra-dialog textarea[readonly]').input_value()
        assert call('comments', ticket=ticket)['comments'] == []
        options = [dict(title='A', after=REVISED, why='Clarify', recommended=True),
                   dict(title='B', after='We examined 3 samples [1].', why='Alternative', recommended=False)]
        args = dict(ticket=ticket, agent='Fixture', options=options)
        assert call('submit', **args)['saved']
        assert call('submit', **args)['duplicate']
        assert call('status', ticket=ticket)['submitted']
        expect(page.locator('#ra-dialog')).to_contain_text('本次已提交', timeout=8000)
        page.get_by_role('button', name='查看候选', exact=True).click()
        assert call('status', ticket=ticket)['count'] == 2
        page.locator('#ra-panel').get_by_role('button', name='选择采纳').first.click()
        dialog = page.locator('#ra-dialog')
        accept = dialog.get_by_role('button', name='确认采纳并写入')
        expect(accept).to_be_disabled()
        assert file.read_bytes() == ORIGINAL.encode()
        dialog.get_by_role('checkbox').first.check()
        accept.click()
        eventually(lambda: file.read_bytes() == REVISED.encode())
        assert call('status', ticket=ticket)['status'] == 'applied'
        for action, content in [('undo', ORIGINAL), ('redo', REVISED)]:
            page.locator('[data-history-action=' + action + ']:visible').first.click()
            eventually(lambda: file.read_bytes() == content.encode())
        assert len(board.post('studio', act='state')['versions']) == 2
        page.reload()
        expect(page.locator('#paper-stream')).to_contain_text('We evaluated')
        board.command('--stop')
        page.goto(board.start(file))
        page.locator('[data-history-action=undo]:visible').first.click()
        eventually(lambda: file.read_bytes() == ORIGINAL.encode())
        print('PASS stdio MCP, scoped handoff, author approval, undo/redo, restart')


def libreoffice(board, page):
    """Round-trip a DOCX via a private LibreOffice profile and the real approval UI."""
    root = board.folder / 'project'
    root.mkdir()
    original = root / 'review.docx'
    doc = Document()
    doc.add_paragraph('Original paragraph')
    doc.save(original)
    initial = original.read_bytes()
    url = board.start(original)
    group = url.split('#files/')[1]
    state = board.post('files', group=group, act='state')
    k, = state['files']
    managed = Path(state['files'][k]['path'])
    session = board.post('files', group=group, act='native-start', k=k,
                         base=state['version'], launch=False)
    copy = Path(session['path'])
    assert copy.resolve().is_relative_to(board.folder) and copy != managed != original
    staged = board.folder / copy.name
    doc = Document(copy)
    doc.add_paragraph('Writer round trip')
    doc.save(staged)
    subprocess.run(['libreoffice', '-env:UserInstallation=' + (board.folder / 'lo').as_uri(),
                    '--headless', '--convert-to', 'docx', '--outdir', str(copy.parent), str(staged)],
                   check=True, timeout=45)
    assert any('Writer round trip' in p.text for p in Document(copy).paragraphs)
    page.goto(url)
    panel = page.locator('#fa-files')
    expect(panel.locator('#paper')).to_contain_text('Original paragraph')
    expect(panel.get_by_role('button', name='生成校样')).to_have_count(0)
    panel.get_by_role('button', name='Office 副本编辑').click()
    panel.get_by_role('button', name='取回并核对').click()
    accept = panel.get_by_role('button', name='确认写入当前稿')
    expect(accept).to_be_visible()
    assert managed.read_bytes() == initial
    accept.click()
    eventually(lambda: managed.read_bytes() == copy.read_bytes())
    assert original.read_bytes() == initial
    print('PASS LibreOffice DOCX round trip, preview, working copy approval and original protection')


def parallel_clients(board, page):
    """Exercise actual child processes with synthetic, credential-free responses."""
    root = board.folder / 'cli-test'
    root.mkdir()
    draft = root / 'file.md'
    original = (ORIGINAL + '\n\nunselected marker').encode()
    draft.write_bytes(original)
    signals = board.folder / 'release'
    bin_dir = board.folder / 'cli tools'
    bin_dir.mkdir()
    fixture = Path(__file__).with_name('linux_client_fixture.py').read_bytes()
    for dest in (bin_dir / 'agy', bin_dir / '@openai/codex/bin/codex.js'):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(fixture)
        dest.chmod(0o700)
    (bin_dir / 'codex').symlink_to('@openai/codex/bin/codex.js')
    board.env.update(PATH=str(bin_dir) + os.pathsep + board.env['PATH'], FOLIOARC_TEST_RELEASE=str(signals))
    board.start(draft)
    found = board.post('detect-clients')
    choices = {}
    for name in ('codex', 'agy'):
        target = (bin_dir / name).resolve()
        choices[name] = next(opt['ticket'] for opt in found[name]['options'] if Path(opt['path']) == target)
    board.post('set-clients', choices=choices)
    board.post('refresh')
    row = board.request()
    profiles = [dict(provider='Codex', model='default', effort='default'),
                dict(provider='Antigravity', model='example', effort='low')]
    board.post('generate', id=row['id'], rev=row['rev'], profiles=profiles, stream=True)
    url = board.url + 'api/ai/'
    try:
        def both_partial():
            values = read_json(url + 'partial?id=' + row['id'])
            return set(values.values()) == {'We examined', 'We assessed'}
        eventually(both_partial)
        assert draft.read_bytes() == original
    finally:
        signals.touch()
    task = url.rstrip('/') + '?id=' + row['id']
    eventually(lambda: not read_json(task)['job'])
    saved = read_json(task)
    assert len(saved['options']) == 4, [run['status'] for run in saved['runs']]
    assert draft.read_bytes() == original
    print('PASS two concurrent CLI fixtures, streamed text, four candidates, unchanged source')


def documents(board, page):
    root = board.folder / '材料'
    root.mkdir()
    word, pdf, csv, md = [root / name for name in ('review.docx', 'proof.pdf', 'table.csv', 'sample.md')]
    doc = Document()
    doc.add_paragraph('Word sample')
    doc.save(word)
    canvas = Canvas(str(pdf))
    canvas.drawString(72, 700, 'PDF example')
    canvas.showPage()
    canvas.save()
    csv.write_bytes(b'Name,Count\nSample,42\n')
    md.write_bytes(b'# Results\n\nFirst reading.\n')
    sources = {p: p.read_bytes() for p in root.iterdir()}
    url = board.start(word, pdf, csv, md)
    assert '#files/' in url
    page.goto(url)
    panel = page.locator('#fa-files')
    select = panel.locator('#file')
    paper = panel.locator('#paper')
    select.select_option(label=word.name)
    expect(paper).to_contain_text('Word sample')
    select.select_option(label=pdf.name)
    image = paper.locator('img').first
    image.wait_for()
    image.evaluate('e=>e.decode()')
    assert image.evaluate('e=>e.naturalWidth') > 100
    select.select_option(label=csv.name)
    expect(paper).to_contain_text('42')
    select.select_option(label=md.name)
    expect(paper).to_contain_text('First reading.')
    panel.locator('#edit').click()
    panel.locator('#editor').fill('# Results\n\nSecond reading.\n')
    panel.locator('#save').click()
    panel.get_by_role('button', name='确认保存', exact=True).click()
    expect(panel.locator('#draft')).to_be_hidden()
    panel.locator('#split').click()
    expect(paper).to_contain_text('First reading.')
    expect(paper).to_contain_text('Second reading.')
    shot(page, 'files-compare')
    panel.locator('#hist').click()
    panel.get_by_role('button', name='恢复整版', exact=True).first.click()
    panel.get_by_role('button', name='确认并生成新版本').click()
    expect(panel.locator('#modal')).not_to_be_visible()
    panel.locator('#read').click()
    expect(paper).to_contain_text('First reading.')
    expect(paper).not_to_contain_text('Second reading.')
    assert all(p.read_bytes() == content for p, content in sources.items())
    print('PASS DOCX, PDF render, CSV, Markdown working copy, compare and restore')


if __name__ == '__main__':
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel=os.environ.get('FOLIOARC_TEST_BROWSER'))
        try:
            print('Browser', browser.version, flush=True)
            failures = []
            for test in (sample, handoff, documents) + ((parallel_clients, libreoffice) if LINUX else ()):
                print('Running', test.__name__, flush=True)
                try:
                    with session(browser) as (board, page):
                        test(board, page)
                except Exception as error:
                    failures.append(error)
            if failures:
                raise ExceptionGroup("Review flows", failures)
        finally:
            browser.close()
