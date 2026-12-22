"""Read-only check of working-copy identity, projection freshness and viewer bindings."""
from board import *
from hashlib import sha256
def report():
    bad=False
    print('SPV Plus 审阅看板    '+stamp())
    folders=sorted(p.parent for p in RUN.glob('*/live.json'))
    if not folders: print('尚未启动。用 history 对比历史，或用 new 开始新一轮。')
    for folder in folders:
        name=folder.name
        raw=json.loads(read(folder/'live.json'))
        if 'closed' in raw: print(name,'已停止');continue
        d=session(folder)
        if not d:
            print(name,'未连接。请重新打开对应看板。');bad=True;continue
        print('\n'+name+'   '+d['url'])
        try:
            snap=json.loads(read(folder/'baseline.json'))
            state=json.load(client.open(d['url']+'api/state',timeout=6))
            m=state['manuscripts'][0]
            meta=json.loads(read(folder/'source-map.json'))
            sync=json.loads(read(folder/'sync.json'))
            root=project(folder)
            paper,images,expected=render(PROJECT,True)
            if not sync['ok']: raise ValueError(sync.get('error','同步失败'))
            if (root/PAPER).read_bytes()!=paper or meta['inputs']!=expected['inputs'] or m['content_hash']!=sha(paper)[:12]:
                raise ValueError('正文与当前 LaTeX 不一致')
            if sha((root/pair(folder)).read_bytes())!=snap['projection_sha256'] or m['prev_rel']!=pair(folder) or m['curr_rel']!=PAPER:
                raise ValueError('对照版本不一致')
            if name=='baseline' and snap['inputs']!=render(BASELINE)[2]['inputs']: raise ValueError('冻结版本与初次读取不一致')
            if set(images)!=set(meta['images']) or len(state['figures'])!=len(images) or any(meta['images'][n]!=sha(p.read_bytes()) or (root/'figures'/n).read_bytes()!=p.read_bytes() for n,p in images.items()):
                raise ValueError('图件与当前来源不一致')
            print('已核对  '+m['prev_rel']+' → '+m['curr_rel']+'   基线建立于 '+snap['captured'])
            print(f"当前主源匹配   {len(meta['sections'])} 节   {len(images)} 幅图   上次同步 {sync['synced']}")
            print('收件箱  '+d['inbox'])
        except Exception as e:
            print('需要检查。',e,'。保存完成后稍等几秒再检查。');bad=True
    return int(bad)
if __name__=='__main__': sys.exit(report())
