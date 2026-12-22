"""Deterministic charts from selected columns. No execution of document-provided code."""
from files2 import *
import subprocess,shutil
def read_rows(h,v,k):
 b=h.get(v['files'][k]);e=ext(h.paths[k])
 if e in ('csv','tsv'):
  return list(csv.reader(io.StringIO(decode(b)[0]),delimiter=',' if e=='csv' else '\t'))
 require(e=='xlsx','请选择 CSV、TSV 或 XLSX')
 out={};sheet=None
 for r in blocks(b,e):
  m=re.fullmatch(r'(.+)!([A-Z]+)([0-9]+)',r['id'])
  if not m:continue
  if not sheet:sheet=m[1]
  if sheet!=m[1]:continue
  j=0
  for c in m[2]:j=j*26+ord(c)-64
  require(j<=512,'表格过宽');out.setdefault(int(m[3]),{})[j-1]=r['s']
 require(out,'工作表没有数据')
 cols=max(max(v) for v in out.values())+1
 return [[r.get(j,'') for j in range(cols)] for i,r in sorted(out.items())]
def draw(data,opts):
 from matplotlib.figure import Figure
 from matplotlib import rc_context
 from matplotlib.backends.backend_agg import FigureCanvasAgg
 import matplotlib.font_manager as fm
 font='Microsoft YaHei' if any(f.name=='Microsoft YaHei' for f in fm.fontManager.ttflist) else 'DejaVu Sans'
 with rc_context({'svg.fonttype':'none','svg.hashsalt':'spv','font.family':font,'pdf.fonttype':42,'text.parse_math':False}):
  width=float(opts.get('mm',150));require(65<=width<=260,'图宽范围 65–260 mm')
  f=Figure(figsize=(width/25.4,width*.67/25.4),layout='constrained')
  FigureCanvasAgg(f);ax=f.subplots()
  col=opts['color'];require(re.fullmatch('#[0-9a-fA-F]{6}',col),'颜色错误')
  x,y=opts['x'],opts['y'];err=opts.get('err',-1);g=opts.get('group',-1)
  require(0<=min(x,y) and max(x,y,g,err)<len(data[0]),'列号错误')
  groups={}
  for i,r in enumerate(data[1:],2):
   try:
    a,b=float(r[x]),float(r[y]);c=float(r[err]) if err>=0 else 0
    require(math.isfinite(a+b+c) and c>=0,'第 '+str(i)+' 行有非有限值或负误差')
    groups.setdefault(r[g] if g>=0 else '',[]).append((a,b,c))
   except (ValueError,IndexError):raise ValueError(f'第 {i} 行缺失、公式未重算或数值不符，未跳过该行')
  require(1<=len(groups)<=12,'分组范围为 1 至 12 组')
  kind=opts['kind'];require(kind in ['line','bar','point'],'图形类型错误')
  for i,(label,pts) in enumerate(groups.items()):
   xx,yy,cc=zip(*pts);co=[col,'#b65332','#495586','#7c6421','#804377','#21966f'][i%6];sigma=cc if err>=0 else None
   if kind=='bar':
    require(len(groups)==1 and len(set(xx))==len(xx),'柱图请使用唯一横坐标并关闭分组')
    gap=min([b-a for a,b in zip(sorted(xx),sorted(xx)[1:])] or [1])
    ax.bar(xx,yy,width=gap*.66,yerr=sigma,capsize=3,color=co)
   else:ax.errorbar(xx,yy,yerr=sigma,color=co,marker=['o','s','^','D','v','x'][i%6],ls='-' if kind=='line' else 'none',capsize=3,lw=1.4,ms=4,label=label)
  ax.set(xlabel=opts.get('xlabel') or data[0][x],ylabel=opts.get('ylabel') or data[0][y],title=opts.get('title',''))
  ax.spines[['right','top']].set_visible(False)
  if g>=0:ax.legend(frameon=False,fontsize=8)
  out={}
  for fmt in ('svg','pdf','png'):
   b=BytesIO();f.savefig(b,format=fmt,dpi=300,metadata={'Date':None} if fmt=='svg' else {'CreationDate':None} if fmt=='pdf' else {})
   out[fmt]=b.getvalue()
  out['svg']=re.sub(br'<!DOCTYPE[^>]+>',b'',out['svg'])
  return out
def api(desk,d):
 h=desk.h;v=h.versions()[int(d['base'])-1];k=d['k'];p=h.paths[k];e=ext(p);b=h.get(v['files'][k]);act=d['act']
 if act=='chart-data':
  rows=read_rows(h,v,k);return dict(fields=rows[0],head=rows[:6],count=len(rows)-1,hash=sha(b))
 if act=='chart-svg':
  doc=xml(b);items=[]
  for i,a in enumerate(doc.iter()):
   if not isinstance(a.tag,str):continue
   typ=a.tag.split('}')[-1]
   if typ in ['text','path','rect','circle','line','polyline','polygon','tspan']:
    items.append(dict(idx=i,kind=typ,label=(a.text or a.get('id') or '')[:100],color=a.get('fill') or a.get('stroke')))
  return items[:500]
 if act=='chart-adopt':
  opt=next(o for o in desk.options if o['id']==d['id'] and o.get('blob'))
  require(opt['base']==v['id'] and opt['k']==k and d.get('confirm') is True and e in IMAGE,'图件基准不符')
  return desk.write(v['id'],{k:h.get(opt['blob'])},'图件 · '+opt['title'],dict(option=opt['id'],source=opt['source'],recipe=opt['recipe'],data_hash=opt['data_hash']))
 opts=d['config'];source=d.get('source',k);recipe=dict(settings=opts,source_file=h.paths[source].name,source_sha256=v['files'][source],base=v['id'])
 dest=h.home/'exports'/('chart-'+uuid.uuid4().hex[:10]);dest.mkdir(parents=True);option=None
 if act=='chart-draw':
  rows=read_rows(h,v,source);out=draw(rows,opts)
  put(dest/'columns.json',dump(rows).encode())
  for fmt,value in out.items():put(dest/('figure.'+fmt),value)
  put(dest/'plot.py',Path(__file__).read_bytes());put(dest/'timeline.py',Path(__file__).with_name('timeline.py').read_bytes());put(dest/'files2.py',Path(__file__).with_name('files2.py').read_bytes())
  name='数据重绘';preview=image(out['svg'],'svg');new=out.get(e)
 elif act=='chart-edit':
  require(e=='svg','仅限 SVG');doc=xml(b);a=list(doc.iter())[int(opts['idx'])];typ=a.tag.split('}')[-1]
  require(typ in ['text','path','rect','circle','line','polyline','polygon','tspan'],'不支持此元素')
  if opts.get('text') and typ in ('text','tspan'):a.text=opts['text']
  color=opts.get('color','');require(re.fullmatch('#[0-9a-fA-F]{6}',color),'颜色错误')
  attr=opts.get('attr','fill');require(attr in ('fill','stroke'),'属性错误')
  a.set(attr,color);a.set('style',(a.get('style') or '')+';'+attr+':'+color)
  from lxml import etree as E
  new=E.tostring(doc,encoding='UTF-8',xml_declaration=True);preview=image(new,e);name='矢量对象 '+str(opts['idx']);put(dest/'figure.svg',new)
 else:
  require(act=='chart-region' and e in ('png','jpg','jpeg'),'需要位图')
  from PIL import Image,ImageDraw
  im=Image.open(BytesIO(b));draw2=ImageDraw.Draw(im)
  x,y,r,t=[int(a) for a in opts['box']];require(0<=x<r<=im.width and 0<=y<t<=im.height,'请核对像素范围')
  draw2.rectangle((x,y,r,t),outline=opts['color'],width=max(2,im.width//350))
  buf=BytesIO();im.save(buf,'PNG' if e=='png' else 'JPEG',quality=97)
  new=buf.getvalue();preview=image(new,e);name='区域标注副本';put(dest/('figure.'+e),new)
 put(dest/'recipe.json',dump(recipe).encode())
 if new and e in IMAGE and not desk.service:
  option=dict(id='c'+uuid.uuid4().hex[:12],base=v['id'],k=k,key='0',title=name,why='核对图件、单位与原数据后再采纳',before='',new='',blob=h.blob(new),source=source,recipe=recipe,data_hash=v['files'][source])
  desk.options.append(option);h.set('options',desk.options)
 return dict(path=str(dest),option=option,img=preview,recipe=recipe)
if __name__=='__main__':
 root=Path(__file__).parent;data=json.loads((root/'columns.json').read_bytes());recipe=json.loads((root/'recipe.json').read_bytes())
 for extn,b in draw(data,recipe['settings']).items():put(root/('replay.'+extn),b)
