"""Synthetic, disposable manuscripts only. No credentials, uploads or agent turns."""
import unittest, os, json, sys, tempfile, io, zipfile, shutil, time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'folioarc/scripts'))
tmp=tempfile.TemporaryDirectory()
os.environ['FOLIOARC_HOME']=str(Path(tmp.name)/'state')
os.environ['CODEX_HOME']=str(Path(tmp.name)/'codex')
from settings import SPACE,bind,load
from version import VERSION
import migrate, bridge, connect, platform_io
from timeline import History
from revisions import Review
from adapters import result

class TestBoard(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory(dir=tmp.name)
        self.addCleanup(self.dir.cleanup)
        self.base=Path(self.dir.name).resolve()
        self.folder=self.base/'稿 件'
        self.folder.mkdir()
        self.a=self.folder/'A.md'
        self.b=self.folder/'B.md'
        self.a.write_bytes(b'We tested 3 samples [1].')
        self.b.write_bytes(b'Other project data')
        self.h=History([self.a,self.b],self.base/'history')
        self.h.capture('start')

    def test_undo_branch_external(self):
        h=self.h
        orig=self.a.read_bytes()
        v=h.commit(1,{'0':b'a'},'edit')
        h.commit(v['id'],h.target('undo',1),'undo',dict(action='undo',n=1))
        self.assertEqual(self.a.read_bytes(),orig)
        h.commit(1,h.target('redo',2),'redo',dict(action='redo',n=2))
        h.commit(2,h.target('undo',1),'undo',dict(action='undo',n=1))
        self.assertEqual(len(h.versions()),2)
        v=h.commit(1,{'0':b'branch'},'branch')
        self.assertEqual(v['parent'],1)
        self.assertEqual(h.get(h.versions()[1]['files']['0']),b'a')
        self.a.write_bytes(b'extern')
        with self.assertRaises(ValueError):h.commit(v['id'],{'0':b'clobber'},'edit')
        self.assertEqual(self.a.read_bytes(),b'extern')

    def test_multiple_rollback(self):
        old=self.a.read_bytes()
        def failure(k,b):
            if k=='1':raise OSError('simulated')
            self.a.write_bytes(b)
        with self.assertRaises(OSError):self.h.commit(1,{'0':b'new','1':b'new'},'edit',writer=failure)
        self.assertEqual(self.a.read_bytes(),old)
        self.assertEqual(self.h.current()['id'],1)

    def test_migration(self):
        old=self.base/'old'
        sub=old/'desks'/'fixture'
        h=self.h
        h.commit(1,{'0':b'x'},'a')
        h.commit(2,h.target('undo',1),'undo',dict(action='undo',n=1))
        shutil.copytree(h.home,sub)
        (sub/'fixture.drafts.json').write_text('{"stamp":5,"items":[]}')
        to=self.base/'new'
        self.assertEqual(migrate.migrate(old,to)['copied'],1)
        self.assertEqual(migrate.migrate(old,to)['same'],1)
        again=History([self.a,self.b],to/'desks'/'fixture')
        self.assertEqual(again.controls()['redo'],2)
        self.assertEqual(again.current()['id'],1)
        next((sub/'objects').iterdir()).write_bytes(b'bad')
        with self.assertRaises(ValueError):migrate.migrate(old,self.base/'broken')

    def test_handoff(self):
        r=Review(self.folder,self.base/'review',mode='markdown',main_file='A.md',allowed_files=['A.md'])
        t=r.create({'before':self.a.read_text(),'request':'shorter'})
        g=bridge.Grants(r,lambda t:None)
        grant=g.issue(t,'http://127.0.0.1:1/')
        self.assertEqual(g.access(dict(grant,action='read'))['context'],{})
        self.assertEqual(g.access(dict(grant,action='comments'))['comments'],[])
        other=g.issue(t,'http://127.0.0.1:1/')
        g.access(dict(other,action='cancel'))
        with self.assertRaises(ValueError):g.access(dict(other,action='read'))
        self.assertNotIn('Other',str(g.access(dict(grant,action='read'))))
        with self.assertRaises(ValueError):g.access(dict(ticket='bad',action='read'))
        payload=dict(grant,action='submit',agent='mock',options=[dict(after='Tested 3 samples [1].',why='short',title='A',recommended=True)])
        g.access(payload)
        self.assertTrue(g.access(payload)['duplicate'])
        self.assertEqual(len(r.read(t['id'])['options']),1)
        self.assertEqual(self.a.read_text(),t['before'])
        self.a.write_bytes(b'outside change')
        with self.assertRaises(ValueError):g.access(dict(grant,action='read'))

    def test_late_results_and_scope(self):
        r=Review(self.folder,self.base/'review',mode='markdown',main_file='A.md',allowed_files=['A.md'])
        t=r.create({'before':self.a.read_text(),'request':'preserve numerals'})
        task=r.action('generate',dict(id=t['id'],rev=t['rev'],profiles=[dict(provider='A'),dict(provider='B')]))
        def add(agent,text):
            return r.submit(t['id'],dict(agent=agent,round=1,base=t['base'],options=[
                dict(title=agent,after=text,why='synthetic regression')]),job=task['job'])
        first=add('A','We assessed 3 samples [1].')
        d=dict(id=t['id'],rev=first['rev'],option=first['options'][0]['id'])
        r.preview(d)
        self.assertEqual(self.a.read_text(),'We tested 3 samples [1].')
        r.merge(d)
        late=add('B','We examined 3 samples [1].')
        self.assertTrue(late['options'][1]['blocked'])
        self.assertEqual(self.a.read_text(),'We assessed 3 samples [1].')
        self.assertEqual(bridge.scope_for(dict(t,prefix='x'*77),[]),{})
        self.assertEqual(bridge.scope_for(dict(t,prefix='x'*77),['neighbors'])['prefix'],'x'*40)
        with self.assertRaises(ValueError):bridge.scope_for(t,['all'])

    def test_protocol(self):
        def call(m,**p):return bridge.rpc({'jsonrpc':'2.0','id':1,'method':m,'params':p},self.folder)['result']
        self.assertEqual(call('initialize')['serverInfo']['version'],VERSION)
        self.assertEqual(len(call('tools/list')['tools']),6)
        self.assertTrue(call('tools/call',name='folioarc_open',arguments={'file':'../outside.md'})['isError'])
        self.assertTrue(call('tools/call',name='folioarc_merge',arguments={})['isError'])
        self.assertEqual(result(b'{"type":"result","structured_output":{"options":[]}}')['options'],[])

    def test_connectors(self):
        home=self.base/'client'
        for n in connect.locations(home):
            dest,_,apply=connect.prepare(n,self.folder,home=home)
            apply()
            original=dest.read_bytes()
            connect.prepare(n,self.folder,home=home)[2]()
            self.assertEqual(dest.read_bytes(),original)
            connect.prepare(n,None,remove=True,home=home)[2]()
            self.assertNotIn(b'bridge.py',dest.read_bytes())

    def test_batch_profiles_and_live_switch(self):
        home=self.base/'user'
        pair=['Codex','Antigravity']
        paths=connect.locations(home)
        config=paths['Codex'][0]
        config.parent.mkdir(parents=True)
        config.write_bytes(b'[mcp_servers.other]\ncommand="keep"\n')
        agy=paths['Antigravity'][0]
        self.assertEqual(agy,home/'.gemini/config/mcp_config.json')
        agy.parent.mkdir(parents=True)
        agy.write_bytes(b'')
        note,apply=connect.plan(pair,self.folder,home=home)
        self.assertIn('Antigravity',note)
        self.assertEqual(agy.read_bytes(),b'')
        apply()
        self.assertIn('command="keep"',config.read_text())
        before=config.read_bytes()
        for n in pair:
            self.assertIn('6',connect.probe(n,home))
            self.assertIn('folioarc_submit',connect.skills(home)[n].read_text('utf8'))
        other=self.base/'next'
        other.mkdir()
        self.assertEqual(connect.plan(pair,self.folder,home=home)[1](),0)
        marker=connect.target(config)
        self.assertEqual(connect.plan(['Codex'],other,home=home)[1](),1)
        self.assertEqual(config.read_bytes(),before)
        self.assertEqual(json.loads(marker.read_bytes())['root'],str(other))
        self.assertEqual(json.loads(connect.target(agy).read_bytes())['root'],str(self.folder))
        custom=connect.skills(home)['Antigravity']
        custom.write_bytes(b'custom')
        with self.assertRaises(ValueError):connect.plan(pair,other,home=home)
        connect.plan(pair,remove=True,home=home)[1]()
        self.assertEqual(custom.read_bytes(),b'custom')
        self.assertIn('command="keep"',config.read_text())
        self.assertFalse(connect.skills(home)['Codex'].exists())

    def test_batch_rolls_back_without_clobber(self):
        home=self.base/'user'
        pair=['Codex','Antigravity']
        paths=connect.locations(home)
        codex,agy=[paths[k][0] for k in pair]
        _,apply=connect.plan(pair,self.folder,home=home)
        agy.parent.mkdir(parents=True)
        agy.write_bytes(b'{}')
        with self.assertRaises(ValueError):apply()
        self.assertFalse(codex.exists())
        _,apply=connect.plan(pair,self.folder,home=home)
        change=connect.change
        def fail(path,old,new):
            if path==agy:raise OSError('conflict')
            change(path,old,new)
        with patch.object(connect,'change',side_effect=fail):
            with self.assertRaises(OSError):apply()
        self.assertFalse(codex.exists())
        self.assertFalse(connect.skills(home)['Codex'].exists())
        self.assertEqual(agy.read_bytes(),b'{}')
        agy.write_bytes(b'{"mcpServers":{"folioarc":{"command":"custom"}}}')
        with self.assertRaises(ValueError):connect.plan(pair,self.folder,home=home)
        self.assertFalse(codex.exists())

    def test_cancel(self):
        import threading
        flag=platform_io.local_task.stop=threading.Event()
        threading.Timer(.25,flag.set).start()
        start=time.monotonic()
        try:
            with self.assertRaises(ValueError):platform_io.isolated([sys.executable,'-c','import time;time.sleep(9)'],self.base,b'x',4)
            self.assertLess(time.monotonic()-start,3)
        finally:platform_io.local_task.stop=None

    def test_pdf(self):
        from reportlab.pdfgen.canvas import Canvas
        from pypdf import PdfReader,PdfWriter
        import pdf_backend as pdf
        from files2 import pdf as render
        f=io.BytesIO()
        c=Canvas(f,pagesize=(420,600))
        c.drawString(41,380,"Figure 1: response")
        c.save()
        for angle in (0,90,180,270):
            writer=PdfWriter(clone_from=PdfReader(io.BytesIO(f.getvalue())))
            p=writer.pages[0]
            p.cropbox.lower_left=(14,36)
            p.cropbox.upper_right=(378,570)
            p.rotate(angle)
            out=io.BytesIO()
            writer.write(out)
            data=out.getvalue()
            with pdf.open(stream=data) as doc:
                pg=doc[0]
                x,y,r,s,*_=pg.get_text('blocks')[0]
                image=pg.get_pixmap().im
                self.assertLess(image.crop((int(x),int(y),int(r)+1,int(s)+1)).convert('L').getextrema()[0],160)
                pg.add_text_annot((x,y),'review')
                self.assertEqual(PdfReader(io.BytesIO(doc.tobytes())).pages[0]['/Annots'][0].get_object()['/Contents'],'review')
            self.assertTrue(render(data,scale=1)[0]['img'].startswith('data:image/png'))

    def test_groups(self):
        from filehub import Groups
        g=Groups(self.base/'group',None)
        k=g.bind([self.a,self.b])
        s=g.handle({'act':'state','group':k})
        self.assertEqual(len(s['files']),2)
        with self.assertRaises(ValueError):Groups(self.base/'other',None).handle({'act':'state','group':k})
        self.assertEqual(g.bind([self.a,self.b]),k)
        self.assertEqual(len(g.keys()),1)
        from filehub import open_group
        with self.assertRaisesRegex(ValueError,'其他项目'):open_group(k)
        self.assertTrue(all(Path(item['source'])!=Path(item['path']) for item in s['files'].values()))
        g.cache[k].group_owner.close()
        again=open_group(k)
        again.group_owner.close()

    def test_migration_managed_copies(self):
        old=self.base/'old'
        folder=old/'desks'/'book'
        p=folder/'copies'/'0'/'part.md';p.parent.mkdir(parents=True)
        p.write_bytes(b'first')
        h=History([p],folder);h.capture('start');h.commit(1,{'0':b'second'},'edit')
        target=self.base/'target'
        self.assertEqual(migrate.migrate(old,target)['copied'],1)
        self.assertEqual(migrate.migrate(old,target)['same'],1)
        moved=target/'desks'/'book'
        copy=moved/'copies'/'0'/'part.md'
        now=History([copy],moved)
        now.commit(2,now.target('undo',1),'undo',dict(action='undo',n=1))
        self.assertEqual(p.read_bytes(),b'second')
        self.assertEqual(copy.read_bytes(),b'first')

    def test_web_hub_state_and_connect(self):
        import threading, urllib.request, urllib.error, hub
        home=self.base/'hub-user'
        home.mkdir()
        srv=hub.create_server(initial_tab='connect',home=home)
        th=threading.Thread(target=srv.serve_forever,daemon=True)
        th.start()
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(srv.hub_url,timeout=10) as r:
                html=r.read().decode('utf-8')
            self.assertIn('FolioArc',html)
            self.assertIn('接入智能体',html)
            self.assertNotRegex(html,r'v?3\.[0-9]+\.[0-9]+')
            with opener.open(srv.hub_url+'api/hub/state',timeout=10) as r:
                st=json.load(r)
            self.assertEqual(len(st['clients']),5)
            def post(path,payload,token=srv.hub_token):
                req=urllib.request.Request(
                    srv.hub_url+path,json.dumps(payload).encode('utf-8'),
                    {'Content-Type':'application/json','X-FolioArc-Token':token,'Origin':srv.hub_url[:-1]}
                )
                with opener.open(req,timeout=20) as r:
                    return json.load(r)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                post('api/hub/connect/plan',{'names':['Codex'],'root':str(self.folder)},token='bad')
            self.assertEqual(ctx.exception.code,403)
            planned=post('api/hub/connect/plan',{'names':['Codex'],'root':str(self.folder)})
            committed=post('api/hub/connect/commit',{'plan':planned['plan']})
            self.assertTrue(committed['results'][0]['ok'])
            self.assertIn('MCP 已就绪',committed['results'][0]['detail'])
            self.assertNotRegex(committed['results'][0]['detail'],r'v?3\.[0-9]+\.[0-9]+')
        finally:
            srv.shutdown()
            srv.server_close()

    def test_tokens_no_invert_and_versionless_ui(self):
        import re
        tokens=(ROOT/'folioarc/scripts/folio_tokens.css').read_text('utf-8')
        stripped=re.sub(r'/\*.*?\*/','',tokens,flags=re.S)
        self.assertNotIn('invert(',stripped)
        for rel in ('README.md','README.en.md','docs/LINUX.md','folioarc/scripts/hub.html','folioarc/scripts/folio_workbench.html','folioarc/references/使用手册.html'):
            body=(ROOT/rel).read_text('utf-8')
            self.assertNotRegex(body,r'(?:v3\.[0-9]+\.[0-9]+|FolioArc-3\.|(?<!Pandoc )3\.[0-9]+\.0)',msg=rel)


if __name__=='__main__':unittest.main()
