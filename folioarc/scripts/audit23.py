"""Bibliographic checks. Only a public title or DOI leaves the computer."""
import html,json,re,unicodedata,urllib.request,urllib.parse,difflib
from timeline import require
def norm(s):
    s=re.sub(r'\\(?:texttt|emph|textit|textbf)\b','',str(s))
    return ''.join(c for c in unicodedata.normalize('NFKD',html.unescape(re.sub('<[^>]*>','',s))).casefold() if c.isalnum())
def title_match(a,b):
    if isinstance(b,list):b=b[0] if b else ''
    a,b=norm(a),norm(b)
    if not a or not b:return None
    return round(difflib.SequenceMatcher(None,a,b,autojunk=False).ratio(),4)
def find(title,year=''):
    title=title.strip()
    require(5<=len(title)<=350 and not re.search(r'[\r\n\x00]',title),'题名格式需复核')
    url='https://api.crossref.org/works?'+urllib.parse.urlencode({'query.title':title,'rows':5})
    req=urllib.request.Request(url,headers={'User-Agent':'SPV-Review/2.3.0 (bibliographic verification)','Accept':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=10) as f:data=json.loads(f.read(3000000))['message']['items']
    except (OSError,KeyError,ValueError,TypeError) as exc:raise ValueError('题名查询未完成，保留人工复核 · '+type(exc).__name__) from None
    return candidates(title,year,data)
def candidates(title,year,data):
    rows=[];seen=set()
    for item in data:
        value=(item.get('title') or [''])[0];doi=str(item.get('DOI') or '').lower()
        if doi in seen or not re.fullmatch(r'10\.\d{4,9}/[-a-z0-9._;()/+:]+',doi):continue
        seen.add(doi)
        score=title_match(title,value) or 0
        if score<.75:continue
        years={str(r['date-parts'][0][0]) for k in ('issued','published-print','published-online') if (r:=item.get(k)) and r.get('date-parts') and r['date-parts'][0]}
        rows.append(dict(title=value,doi=doi,score=score,years=sorted(years),yearConflict=bool(years and year and str(year) not in years)))
    rows.sort(key=lambda x:-x['score'])
    return dict(candidates=rows[:3],exact=len(rows)==1 and rows[0]['score']==1 and not rows[0]['yearConflict'])
def inspect(result,title,claim):
    flags=[]
    a=result.get('Crossref');b=result.get('OpenAlex')
    if not result.get('doi') and result.get('pdfDigest'):flags.append('未核实 DOI')
    elif not isinstance(a,dict):flags.append('未取得 Crossref 题录')
    elif a.get('match') is False:flags.append('DOI 不一致')
    if not isinstance(b,dict):flags.append('撤稿状态待核')
    elif b.get('retracted'):flags.append('撤稿标记')
    elif b.get('retracted') is not False:flags.append('撤稿状态待核')
    if isinstance(a,dict) and a.get('update'):flags.append('存在更正或更新关系，核对方向')
    scores=[title_match(title,r.get('title','')) for r in [a,b] if isinstance(r,dict)]
    if any(s is not None and s<.98 for s in scores):flags.append('题名可能不符')
    elif not result.get('pdfDigest') and not any(s is not None for s in scores):flags.append('缺可比题名')
    if result.get('partial'):flags.append('仅核对前 3200 字符')
    if result.get('unmatched'):flags.append('未定位或未覆盖引句 '+', '.join(map(str,result['unmatched'])))
    if not claim:flags.append('未定位引用句')
    elif not result.get('fulltext'):flags.append('未取得可核全文')
    elif not result.get('items'):flags.append('未找到候选证据')
    else:
        for row in result['items'][:3]:
            flags.extend(row.get('flags',[]))
    result['flags']=list(dict.fromkeys(flags))
    result['support']='需结合原文判断，题录匹配不代表论断成立'
    return result
