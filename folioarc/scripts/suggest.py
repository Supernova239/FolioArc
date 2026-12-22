"""Agent-facing commands create review requests and submit candidates. No merge command."""
import argparse, sys, json
from pathlib import Path
from projection import HOME, PROJECT, read
from revisions import Review,check,MAIN
from bound import STATE

def authorized(t):
    from official import live, INBOX
    import read_comments
    d=live()
    check(d,'正式看板未启动')
    packet=read_comments.read_handoff(d['url'],PROJECT,INBOX,revision=t['comment_revision'],ids=[t['comment_id']])
    items=packet['comments']
    check(len(items)==1 and not packet['inactive_comments'] and not packet['review_required'],'批注需要重新定位或已核销')
    c=items[0]
    check(c.get('target_type')=='paragraph' and c.get('quote','').strip()==t['before'] and c.get('file')==MAIN,
          '只能自动关联原句完全匹配的单句正文批注，其余范围由作者核实')
def main():
    parser=argparse.ArgumentParser(description='SPV Plus 选句与候选。正文只有作者可在正式看板确认采纳。')
    parser.add_argument('action',choices=['new','show','submit'])
    parser.add_argument('id',nargs='?')
    parser.add_argument('--json',dest='file',help='UTF-8 JSON 路径，- 为标准输入')
    a=parser.parse_args()
    md=MAIN.lower().endswith('.md')
    review=Review(PROJECT,STATE/'official',authorized,mode='markdown' if md else 'latex',main_file=MAIN,allowed_files=[MAIN] if md else None)
    if a.action=='show':
        t=review.read(a.id)
        print(json.dumps(dict(t,round=len(t['rounds'])),ensure_ascii=False,indent=2))
        return
    check(a.file,'需要 --json 参数')
    payload=json.loads(sys.stdin.buffer.read().decode('utf-8-sig') if a.file=='-' else read(Path(a.file)))
    check(isinstance(payload,dict),'请提交 JSON 对象')
    if a.action=='new':
        check('base' in payload and payload['base'],'先计算所选源文件完整 SHA-256，填入 base')
        payload['base']=payload['base'].lower()
        t=review.create(payload)
    else:t=review.submit(a.id,payload)
    print(json.dumps(dict(id=t['id'],base=t['base'],file=t['file'],round=len(t['rounds']),count=len(t['options']),
        blocked=[o['blocked'] for o in t['options'] if o['blocked']]),ensure_ascii=False))
if __name__=='__main__':
    try:main()
    except Exception as e:sys.exit('提交未完成。'+str(e))
