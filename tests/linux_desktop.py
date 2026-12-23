"""Exercise the Linux web hub launcher and its offline sample inside a disposable environment."""
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

app = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(app / 'folioarc/scripts'))
HTTP = build_opener(ProxyHandler({}))


def req_json(url, token=None, payload=None):
    if payload is None:
        req = Request(url)
    else:
        origin = url.partition('/api/')[0]
        req = Request(
            url,
            json.dumps(payload).encode('utf-8'),
            {'Content-Type': 'application/json', 'X-FolioArc-Token': token, 'Origin': origin},
        )
    with HTTP.open(req, timeout=60) as resp:
        return json.load(resp)


with tempfile.TemporaryDirectory() as d:
    os.environ.update(FOLIOARC_HOME=d, BROWSER='/bin/true', CODEX_HOME=str(Path(d) / 'client'))
    os.environ.pop('SPVPLUS_ID', None)
    import hub

    srv = hub.create_server(initial_tab='start')
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    script = str(app / 'FolioArc.sh')
    try:
        with HTTP.open(srv.hub_url, timeout=15) as resp:
            html = resp.read().decode('utf-8')
        assert 'FolioArc' in html and '接入智能体' in html and '体验离线样稿' in html
        state = req_json(srv.hub_url + 'api/hub/state')
        assert len(state['clients']) == 5
        launched = req_json(srv.hub_url + 'api/hub/open', srv.hub_token, {'action': 'demo'})
        assert launched['url'].startswith('http://127.0.0.1:')
        info = subprocess.check_output([script, '--status'], text=True, timeout=20)
        assert 'LIVE_URL=http://127.0.0.1:' in info
        print('PASS Linux web hub, open sample and status')
    finally:
        srv.shutdown()
        srv.server_close()
        subprocess.run([script, '--stop'], timeout=20, check=True)
