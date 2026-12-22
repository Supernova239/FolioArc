(()=>{
'use strict'
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s))
const toolbar=$('#spv2-toolbar'),paper=$('#paper-stream'),scroll=$('#reader-scroll'),api=window.spvPost22
if(!toolbar||!paper||!api)return
const make=(tag,t='',cls='')=>{let n=document.createElement(tag);n.textContent=t;n.className=cls;return n}
const drawer=make('dialog'),state=make('span'),tools=make('span'),a=make('select'),b=make('select')
drawer.id='spv22-drawer';drawer.setAttribute('aria-label','版本与对照');document.body.append(drawer)
state.id='spv22-state';state.setAttribute('role','status');tools.id='spv22-tools';tools.hidden=true;toolbar.append(tools,state)
const info=(s='',err=false)=>{state.textContent=s;state.className=err?'error':''}
const err=e=>{let s=e.message||String(e);info(s,true);if(drawer.open){drawer.querySelector('.error')?.remove();drawer.querySelector('header').after(make('p',s,'error'));drawer.scrollTop=0}}
const run=fn=>async e=>{const n=e?.currentTarget;if(n?.tagName==='BUTTON')n.disabled=true;try{await fn(e)}catch(ex){err(ex)}finally{if(n?.tagName==='BUTTON')n.disabled=false}}
function btn(label,fn,cls=''){let n=make('button',label,cls);n.type='button';n.onclick=run(fn);return n}
function show(label,...nodes){
 let head=make('header');head.append(make('strong',label),btn('关闭',()=>drawer.close()))
 drawer.replaceChildren(head,...nodes);if(!drawer.open)drawer.showModal();drawer.scrollTop=0
}
let recent,layout=new Map(),flight,catalogFlight,activeRows=[],excluded=0
let mode='read',catalog,left='',right='',generation=0,drawn=[],sourceOnly=false
const manuscript=()=>window.raReadingSource?.()||JSON.parse($('#workbench-data').textContent).manuscripts[0]
let wraps
function mapParagraphs(){wraps=new Map(Array.from(paper.querySelectorAll('.para-wrap'),n=>[n.dataset.secId+'@'+n.dataset.paraIdx,n]))}
const wrap=(i,j)=>{let sec=manuscript().sections[i];let p=sec?.paragraphs[j];return p?wraps.get(sec.id+'@'+p.idx):null}

function anchor(){
 const top=scroll.getBoundingClientRect().top+8
 const n=all('#paper-stream .para-wrap').find(n=>n.getBoundingClientRect().bottom>top&&n.offsetHeight)
 const rect=n?.getBoundingClientRect()
 return {n,sec:n?.dataset.secId,idx:n?.dataset.paraIdx,pct:rect?Math.max(0,(top-rect.top)/rect.height):0,gap:rect?Math.max(0,rect.top-top):0,top:scroll.scrollTop}
}
function restore(h){
 if(!h)return
 const n=h.n?.isConnected?h.n:all('#paper-stream .para-wrap').find(p=>p.dataset.secId===h.sec&&p.dataset.paraIdx===h.idx)
 if(n&&h.top>4){
  const rect=n.getBoundingClientRect()
  scroll.scrollTop+=rect.top-scroll.getBoundingClientRect().top-8+rect.height*h.pct-h.gap
 }else if(h.top>0&&h.top<=4)scroll.scrollTop=0
}
function bookmarkKey(){
 const ms=manuscript()
 return 'spv-position-23:'+JSON.stringify([document.title,ms.curr_rel,ms.content_hash])
}
let atRest,activated=false
function remember(){
 if(!activated||document.hidden||!paper.isConnected||!scroll.clientHeight)return
 const {n,...pos}=anchor()
 if(n)try{localStorage.setItem(bookmarkKey(),JSON.stringify(pos))}catch{}
}
scroll.addEventListener('scroll',()=>{clearTimeout(atRest);atRest=setTimeout(remember,160)},{passive:true})
window.addEventListener('pagehide',remember)
function goBack(){
 let old
 try{old=JSON.parse(localStorage.getItem(bookmarkKey()))}catch{}
 if(old&&Number.isFinite(old.pct)&&!location.hash)restore(old)
 activated=true
}
if(document.readyState==='complete')requestAnimationFrame(goBack)
else window.addEventListener('load',()=>requestAnimationFrame(goBack),{once:true})
function clear(){
 for(let n of drawn)n.remove();drawn=[];for(let n of all('#paper-stream .inline-fig.spv22-off'))n.classList.remove('spv22-off')
 for(let n of all('#paper-stream .spv22-grid,#paper-stream .spv22-hidden-source,#paper-stream .spv22-changed'))n.classList.remove('spv22-grid','spv22-hidden-source','spv22-changed')
}
function paint(){paper.dataset.layout=mode;for(let b of toolbar.querySelectorAll('[data-reader-action]'))b.setAttribute('aria-pressed',String(b.dataset.readerAction===mode));tools.hidden=!['marks','split'].includes(mode)}
function reset(){let pos=anchor();generation++;clear();mode='read';info();paint();restore(pos)}
function original(){
 const button=$('[data-ra-mode="0"]')
 if(button&&button.getAttribute('aria-pressed')==='false')button.click()
}
const entries=()=>catalog.versions.filter(visibleRow).map(x=>[String(x.id),versionText(x)]).concat(catalog.options.map(o=>[o.id,o.reference?'只读基线 · '+(o.title.match(/(?:^|_)(V\d+)_\d{8}$/)?.[1]||o.title):(o.partial?'单文件历史 · ':'候选 · ')+o.title+' / '+catalog.files[o.k]]))
function fill(el,value){el.replaceChildren();for(let [k,v] of entries()){let op=make('option',v);op.value=k;el.append(op)}el.value=value;el.title=el.selectedOptions[0]?.text||''}
function valid(){return left!==right&&left&&right}
// Top bar and Markdown editor share a server-verified cursor.
let head=null,readingHead=0,changing=false
const groups=[]
const editState=()=>window.flDraftActions?.active()?window.flDraftActions:null
const tag=id=>catalog?.versions[id-1]?.tag||'草稿 #'+id
let detailed=false
function visibleRow(v){return detailed||v.major||v.id===catalog.version||[left,right].includes(String(v.id))}
async function checkpoint(){
 const d=editState()
 if(!head||changing)return
 if(d?.dirty()&&!await d.save())return
 if(!head||head.major)return
 changing=true;drawHead();window.flLockEditor?.(true)
 try{
  const r=await api('checkpoint',{base:head.version,cursorSeq:head.seq})
  d?.syncSeq(r.controls);drawHead(r.controls)
  window.folioToast?.('已存为 '+r.controls.tag,'历史版本',()=>historyPanel())
 }finally{changing=false;window.flLockEditor?.(false);drawHead()}
}

function drawHead(h){
 if(h&&(!head||h.seq>=head.seq))head=h
 const d=editState()
 for(const {undo,redo,history,number,pin} of groups){
  pin.disabled=changing||!head||(!d?.dirty()&&!!head.major)
  pin.title=pin.disabled?'当前内容已存为版本':'保存当前稿并固定为新的大版本'

  number.textContent=d?.dirty()?'未保存':head?(head.major?head.tag:'草稿'):'…'
  for(const [b,k,label] of [[undo,'undo','撤销'],[redo,'redo','重做']]){
   const local=d?.steps.peek(k),n=local||(!d?.dirty()&&head?.[k]);b.disabled=changing||!n
   b.setAttribute('aria-keyshortcuts',k==='undo'?'Control+Z Meta+Z':'Control+Y Control+Shift+Z Meta+Shift+Z')
   b.title=n?label+(local||head?.[k+'Label']||'修改')+(k==='undo'?' (Ctrl+Z)':' (Ctrl+Y / Ctrl+Shift+Z)'):head?'暂无可'+label+'的修改':'正在读取版本'
  }
  history.title=head?'当前 '+head.tag+' · '+head.count+' 个大版本，查看全部操作及分支':'历史版本'
 }
}
const HIST_SVGS={
 undo:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 14 4 9l5-5"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg>',
 redo:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="m15 14 5-5-5-5"/><path d="M4 20v-7a4 4 0 0 1 4-4h12"/></svg>',
 pin:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></svg>',
 history:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>'
}
function headAction(kind,label,icon,fn){
 const b=make('button');b.type='button';b.dataset.historyAction=kind
 b.setAttribute('aria-label',label)
 const glyph=make('span','','fl-history-icon');glyph.setAttribute('aria-hidden','true')
 if(HIST_SVGS[kind])glyph.innerHTML=HIST_SVGS[kind];else glyph.textContent=icon
 b.append(glyph,make('span',label,'fl-history-label'))
 b.onclick=async()=>{
  if(changing)return
  try{await fn()}catch(e){if(drawer.open)err(e);else if(window.folioToast)window.folioToast(e.message);else err(e)}
 }
 return b
}
const queuedKeys=[]
function historyKey(kind){
 if(changing){if(queuedKeys.length<32)queuedKeys.push(kind);return}
 if(!drawer.open)quick(kind).catch(e=>window.folioToast?.(e.message))
}
async function quick(kind){
 if(changing)return
 const d=editState()
 if(d&&(d.steps.move(kind)||d.dirty()||d.steps.composing))return
 if(!head?.[kind])return
 if(window.flEditorGuard?.()===false)throw Error('请先保存编辑中的内容，再'+(kind==='undo'?'撤销':'重做'))
 if(!window.spvTodoBridge?.ready())throw Error('批注还在同步，请稍后再试')
 const shown=head;warmTicket++
 changing=true;drawHead()
 try{
  // The server checks both the durable sequence and the target before touching disk.
  window.flLockEditor?.(true)
  const r=await api(kind,{n:shown[kind],base:shown.version,cursorSeq:shown.seq,confirm:true})
  window.flSavedVersion(r.controls)
  await window.flSyncEditor?.()
  window.folioToast?.(r.warning||((kind==='undo'?'已撤销':'已重做')+' · '+r.controls.tag),'历史版本',()=>historyPanel(),1750)
 }catch(e){queuedKeys.length=0;window.flReadHead?.();throw e}
 finally{
  changing=false;drawHead();window.flLockEditor?.(false)
  while(queuedKeys.length&&!changing)historyKey(queuedKeys.shift())
 }
}
window.addEventListener('keydown',e=>{
 if(document.body.classList.contains('fa-files-on')||e.target?.id==='fa-files')return;
 if(e.defaultPrevented||e.isComposing||e.altKey||!(e.ctrlKey||e.metaKey)||document.querySelector('dialog[open]'))return
 const key=e.key.toLowerCase()
 const kind=key==='z'?(e.shiftKey?'redo':'undo'):key==='y'&&!e.shiftKey?'redo':null
 if(!kind)return
 if(e.target.isContentEditable||e.target.closest?.('input,textarea,select,[role="textbox"]')){
   if(!e.target.matches?.('#md-editor textarea'))return
 }
 e.preventDefault();e.stopImmediatePropagation()
 historyKey(kind)
},true)
for(const bar of all('.fl-history-actions')){
 const undo=headAction('undo','撤销','↶',()=>quick('undo')),redo=headAction('redo','重做','↷',()=>quick('redo'))
 const history=headAction('history','历史版本','◷',()=>historyPanel()),number=make('span','…','fl-version-number')
 const pin=headAction('pin','存为版本','＋',checkpoint)
 history.append(number);bar.setAttribute('role','group');bar.setAttribute('aria-label','版本管理')
 bar.append(undo,redo,pin,history);groups.push({undo,redo,history,number,pin})
}
window.flPaintSteps=()=>drawHead();window.flMove=historyKey
drawHead()
window.flSavedVersion=h=>{
 drawHead(h);recent=null;layout.clear();paired=null;warmTicket++;generation++;readingHead++
 if(mode!=='read')reset()
 window.spvRefresh23?.().catch(err)
}
window.flCheckSequence=seq=>{
 if(!changing&&Number.isInteger(seq)&&(!head||seq>head.seq))window.flReadHead()
}
window.flReadHead=async()=>{
 const id=++readingHead
 try{const c=await api('reader-catalog');if(id===readingHead)drawHead(c.controls)}catch(e){if(!head)err(e)}
}
async function load(){
 catalogFlight??=api('reader-catalog').finally(()=>catalogFlight=null);let c=await catalogFlight;if(head&&c.controls.seq<head.seq)c=await api('reader-catalog')
 if(head&&c.controls.seq<head.seq)throw Error('版本已更新，请重试')
 drawHead(c.controls);let prev=catalog?.version,priorSeq=catalog?.controls.seq;catalog=c
 if(prev!==catalog.version||priorSeq!==c.controls.seq||![left,right].every(id=>entries().some(x=>x[0]===id))){
  right=String(c.version);let base=c.versions[c.version-1].priorMajor||c.controls.undo;left=base?String(base):entries().find(([id])=>id!==right)?.[0]||right
 }
 fill(a,left);fill(b,right)
}
a.setAttribute('aria-label','改前 A');b.setAttribute('aria-label','改后 B')
function pairSelectors(){
 const grid=make('div','','fl-ab-grid')
 const colA=make('div','','fl-ab-col'),colB=make('div','','fl-ab-col')
 const x=make('select'),y=make('select');fill(x,left);fill(y,right)
 x.onchange=()=>{left=x.value};y.onchange=()=>{right=y.value}
 colA.append(make('label','A · 改前'),x);colB.append(make('label','B · 改后'),y)
 grid.append(colA,colB)
 return [grid]
}
const noBase='仅有初版。保存修改或生成候选后即可对照。'
function swap(){[left,right]=[right,left];fill(a,left);fill(b,right);return compare(mode)}
a.onchange=run(()=>{if(a.value===right)return swap();left=a.value;return compare(mode)});b.onchange=run(()=>{if(b.value===left)return swap();right=b.value;return compare(mode)})
let detail=btn('变更清单',()=>showChanges()),next=btn('下一处',()=>{if(!drawn.length)return;let els=all('#paper-stream .spv22-changed'),n=els.find(el=>el.getBoundingClientRect().top>scroll.getBoundingClientRect().top+scroll.clientHeight*.55)||els[0];n?.scrollIntoView({block:'center'})})
tools.append('A ',a,btn('⇄',swap),' B ',b,next,detail)
let patches=[]
function showChanges(){show('变更清单',...patches.flatMap(q=>[make('strong',q.name),make('pre',q.patch)]))}
function safeRich(markup,fallback){
 if(!markup)return window.spvProse(fallback,'ra-prose')
 let root=make('div'),t=document.createElement('template');t.innerHTML=markup
 for(let n of t.content.querySelectorAll('*')){
  if(!/^(p|h[1-6]|b|i|em|strong|ol|li|ul|span|br|sub|sup|code|div|table|thead|tbody|tr|td|th|small|math|semantics|annotation|m[a-z]+)$/i.test(n.localName))return window.spvProse(fallback,'ra-prose')
  for(let attr of Array.from(n.attributes))if(!/^(class|rowspan|colspan|display|mathvariant|stretchy|xmlns|encoding|columnalign|displaystyle|accent|scriptlevel|width|height)$/i.test(attr.name))n.removeAttribute(attr.name)
 }
 root.append(t.content);return root
}
function inlineDiff(x,y){
 // Character runs outside math are editable by the DOM. Keep MathML as an indivisible atom.
 function tokens(box){let words=[]
  function visit(n){
   if(n.nodeType===3){for(let m of n.data.matchAll(/[a-zA-Z0-9_]+|\s+|./gu))words.push({v:m[0],n,start:m.index,end:m.index+m[0].length})}
   else if(n.localName==='math')words.push({v:n.outerHTML,n})
   else for(let child of n.childNodes)visit(child)
  }visit(box);return words
 }
 const a=tokens(x),b=tokens(y);let i=0,u=a.length,v=b.length
 while(i<u&&i<v&&a[i].v===b[i].v)i++
 while(u>i&&v>i&&a[u-1].v===b[v-1].v){u--;v--}
 const out=make('div');let span=null,last=''
 function add(type,t){
  if(last!==type){span=type?make(type):null;if(span)out.append(span);last=type}
  const parent=span||out
  if(t.n.nodeType===3){
   if(parent.lastChild?.nodeType===3)parent.lastChild.appendData(t.v)
   else parent.append(document.createTextNode(t.v))
  }else parent.append(t.n.cloneNode(true))
 }
 for(let pos=0;pos<i;pos++)add('',a[pos])
 if((u-i)*(v-i)<2500000&&u>i&&v>i){
  const d=Array.from({length:u-i+1},()=>new Uint16Array(v-i+1))
  for(let l=u-1;l>=i;l--)for(let r=v-1;r>=i;r--){
   d[l-i][r-i]=a[l].v===b[r].v?d[l-i+1][r-i+1]+1:Math.max(d[l-i+1][r-i],d[l-i][r-i+1])
  }
  let l=i,r=i
  while(l<u||r<v){
   if(l<u&&r<v&&a[l].v===b[r].v){add('',b[r++]);l++}
   else if(l<u&&(r===v||d[l-i+1][r-i]>=d[l-i][r-i+1]))add('del',a[l++])
   else add('ins',b[r++])
  }
 }else{for(let l=i;l<u;l++)add('del',a[l]);for(let r=i;r<v;r++)add('ins',b[r])}
 for(let r=v;r<b.length;r++)add('',b[r])
 return out
}
function insert(w,n){n.classList.add('spv22-extra');w.append(n);drawn.push(n)}
// One validated comparison pair. Prepare detached nodes, never replace the user's paper in the background.
function prepare(which,c,L,R){
 mapParagraphs()
 const items=[],off=[],hidden=new Set()
 let count=0,missing=0,changes=0
 for(let item of c.rows||[]){
  let w=wrap(item.sec,item.idx),p=manuscript().sections[item.sec]?.paragraphs[item.idx]
  if(!w||!p||p.reading?.tex?.trim().replace(/\s+/g,' ')!==item.cur.trim().replace(/\s+/g,' ')){if(item.changed)missing++;continue}
  if(!item.changed&&item.a===item.cur)continue
  let a1=safeRich(item.aHtml,item.a),b1=safeRich(item.bHtml,item.b)
  if(item.aHeading||item.bHeading){a1.prepend(make('b',item.aHeading||'原章节'));b1.prepend(make('b',item.bHeading||'原章节'))}
  const box=make('div');box.dataset.edition=R;hidden.add(w)
  if(item.changed)count++
  if(which==='marks'&&!a1.querySelector('table')&&!b1.querySelector('table'))box.append(inlineDiff(a1,b1))
  else{box.classList.add('spv22-grid');for(let [name,node] of [['A · 改前',a1],['B · 改后',b1]]){const part=make('div','','spv22-side');part.dataset.edition=node===a1?L:R;part.append(make('small',name),node);box.append(part)}}
  items.push([w,box,item.changed?['spv22-hidden-source','spv22-changed']:['spv22-hidden-source']])
 }
 let figCount=0
 if(c.pictures?.length){
  const files=window.spvReaderFigures
  for(let q of c.pictures){
   let f=files.find(x=>x.name===q.name);if(!f)continue
   let img=all('#paper-stream .inline-fig img').find(n=>!n.closest('.spv22-extra')&&[f.thumb_src,f.full_src].includes(n.getAttribute('src')))
   if(!img)continue
   let w=img.closest('.para-wrap'),box=make('div','','spv22-grid'),original=img.closest('.inline-fig')
   if(!w||!original)continue
   for(let [slot,base] of [['A',L],['B',R]]){
    let pic=new Image(),col=make('div','','spv22-side');pic.alt=q.name;pic.src=base==='frozen'?q.src:f.full_src||img.src
    col.append(make('small',slot+' · '+(base==='frozen'?'只读基线':'当前图件')),pic);box.append(col)
   }
   off.push(original);items.push([w,box,['spv22-changed']]);figCount++
  }
 }
 if(which==='split'){
  for(let w of all('#paper-stream .para-wrap')){
   if(hidden.has(w))continue
   let source=w.querySelector('.ra-part-text,.para-body:not(.ra-part-table,.ra-part-figure,.ra-part-refs,.ra-part-title)')
   if(!source||source.querySelector('img,table')||!source.textContent.trim())continue
   let copy=source.cloneNode(true);copy.className='spv22-side';copy.querySelectorAll('[id]').forEach(n=>n.removeAttribute('id'));copy.removeAttribute('id')
   items.push([w,copy,['spv22-grid']])
  }
 }

 return {ms:manuscript(),items,off,label:missing&&!count?'当前正文与所选版本尚未对齐，请查看变更清单':c.same?'两版内容相同':count+' 处正文变化'+(figCount?' · '+figCount+' 组图件':'')+(missing||!count?' · 请核对变更清单':''),count}
}
function renderPair(which){
 const c=recent.data,pos=anchor()
 let saved=layout.get(which)
 if(!saved||saved.ms!==manuscript()||saved.items.some(([w])=>!paper.contains(w))){
   saved=prepare(which,c,left,right);layout.set(which,saved)
 }
 clear();mode=which;window.spvCurrentEdition=String(catalog.version);fill(a,left);fill(b,right);paint()
 window.spvHistorical={index:c.oldrefs||{},labels:c.oldlabels||{},pictures:c.pictures||[]};patches=c.patches||[]
 for(const [w,n,classes] of saved.items){w.classList.add(...classes);insert(w,n)}
 for(const fig of saved.off)fig.classList.add('spv22-off')
 next.disabled=!saved.count;detail.disabled=!patches.length;info(saved.label);restore(pos)
}
const idle=fn=>window.requestIdleCallback?requestIdleCallback(fn,{timeout:1400}):setTimeout(fn,50)
const pairKey=()=>JSON.stringify([catalog.version,left,right])
function getPair(key){
 if(flight?.key===key)return flight.req
 const seen=recent?.key===key?recent.data.stamp:null
 const req=api('reader-diff',{base:catalog.version,left,right,seen}).finally(()=>{if(flight?.req===req)flight=null})
 flight={key,req};return req
}
function cachePair(key,data){
 if(!data.unchanged&&(recent?.key!==key||recent.data.stamp!==data.stamp)){
  recent={key,data};layout.clear()
 }
}
async function compare(which){
 if(!valid()){if(entries().length<2){reset();info(noBase);return}throw Error('请选择两个不同版本')}
 drawer.close();original()
 const seq=++generation,key=pairKey(),ready=recent?.key===key
 if(ready)renderPair(which)
 else info('正在核对版本…')
 const old=recent
 const verify=async()=>{
  try{
   const response=await getPair(key)
   if(seq!==generation||!catalog||key!==pairKey())return
   cachePair(key,response)
   if(!ready||recent!==old)renderPair(which)
  }catch(e){
   if(seq!==generation)return
   if(ready)reset()
   recent=null;layout.clear();catalog=null;err(e)
  }
 }
 if(ready){setTimeout(()=>{if(seq===generation&&catalog&&key===pairKey())void verify()},80);return}
 await verify()
}
let warmTicket=0,paired
function preheat(){
 const ticket=++warmTicket,ms=manuscript(),seq=generation
 const ok=()=>!changing&&!editState()&&ticket===warmTicket&&ms===manuscript()&&seq===generation&&mode==='read'&&document.visibilityState==='visible'
 idle(async()=>{
  if(!ok())return
  try{
   await new Promise(r=>setTimeout(r,300));if(!ok())return
   const data=await api('reader-pairs');if(!ok())return
   paired={ms,data}
   await load();if(!ok()||!valid())return
   const key=pairKey(),result=await getPair(key)
   if(!ok()||pairKey()!==key)return
   cachePair(key,result)
   for(const kind of ['marks','split']){
    await new Promise(r=>idle(r))
    if(!ok()||key!==pairKey())return
    if(!layout.has(kind))layout.set(kind,prepare(kind,recent.data,left,right))
   }
  }catch{} // Cold path retains full error reporting.
 })
}

function routeNode(n){
 const o=n.origin||{},act=o.action||(o.request?'accept':'')
 let name=({accept:'采纳建议',manual:'手动保存',restore:'恢复整版',undo:'撤销',redo:'重做'})[act]||(n.id===1?'起点':n.label)
 const source=Number.isInteger(o.n)?' · '+(act==='restore'?'取自':'针对')+' '+tag(o.n):''
 const span=make('div',(n.parent?tag(n.parent)+' → ':'')+tag(n.id)+'  '+name+source,'spv-route-point')
 span.dataset.kind=act||'record'
 return span
}
function routePanel(){
 const list=make('section','','spv-route')
 for(const n of catalog.versions){
   let article=make('article')
   article.append(routeNode(n),make('small',n.at+lineage(n)),make('small',n.change.map(i=>catalog.files[i]).join('、')))
   if(n.parent)article.append(btn('看这次修改',()=>{left=String(n.parent);right=String(n.id);return compare('marks')}))
   if(n.origin?.action==='restore'&&n.origin.n<n.id)article.append(btn('与恢复来源对照',()=>{left=String(n.origin.n);right=String(n.id);return compare('split')}))
   list.append(article)
   for(const x of catalog.options.filter(x=>String(x.base)===String(n.id)&&!x.partial&&!x.reference)){
    let item=make('div','','spv-route-child');item.append(make('small','从 '+tag(n.id)+' 分出的候选 · '+x.title),btn('与起点对照',()=>{left=String(n.id);right=x.id;return compare('split')}));list.append(item)
   }
 }
 show('修订路线 · 按时间排列',btn('返回历史版本',()=>historyPanel()),make('small','实线为实际存档，虚线为候选。恢复保留旧记录并新建版本。'),list)
 list.lastElementChild?.scrollIntoView({block:'nearest'})
}
function lineage(n){
 const parts=[]
 if(n.id===catalog.version)parts.push('当前版')
 if(n.legacyOf)parts.push('旧版操作 · 内容同 '+tag(n.legacyOf))
 const from=detailed?n.parent:n.priorMajor
 if(from)parts.push((catalog.versions.filter(v=>v.parent===n.parent).length>1?'分支自 ':'来自 ')+tag(from))
 return parts.length?' · '+parts.join(' · '):''
}
function versionText(n){return n.tag+' · '+(n.origin?.action==='accept'?'采纳 AI 建议':n.label)}
async function reviewRestore(n){
 const act='restore'
 if(window.flEditorGuard?.()===false)throw Error('请先保存编辑中的内容，再操作历史版本')
 const base=catalog.version,cursorSeq=catalog.controls.seq
 let res=await api(act,{n,base,cursorSeq})
 if(!res.files.length)throw Error('当前内容已经相同')
 let label='恢复整版'
 let commit=btn('确认'+label+'并生成新版本',async()=>{
  if(!window.spvTodoBridge?.ready())throw Error('批注还在同步，请稍后再试')
  let c=await api('reader-catalog')
  if(c.version!==base)throw Error('当前版本已变化，请刷新历史版本')
  if(window.flEditorGuard?.()===false)throw Error('编辑内容已变更，未写入')
  if(changing)return
  changing=true;drawHead()
  try{
   const saved=await api(act,{n,base,cursorSeq,confirm:true});drawHead(saved.controls)
   drawer.close();window.flFinishEditor?.();reset()
   await load()
   const tip='已生成 '+catalog.controls.tag+'，原版本保留'
   window.spvRefresh23?.().catch(err)
   await historyPanel(saved.warning||tip)
  }finally{changing=false;drawHead()}
 },'primary')
 show('确认'+label,make('p','将以 '+tag(base)+' 为起点，'+label+' '+tag(n)+'，写入下列主源。'),make('pre',res.files.join('\n')),make('small','请先核对改动。未保存的选区和批注可能需要重新定位。'),btn('返回',()=>historyPanel()),commit)
}
async function historyPanel(tip=''){
 const seq=++generation;await load();if(seq!==generation)return
 const filter=make('input'),list=make('section');filter.placeholder='按时间、版本或文件搜索'
 function paintList(){
  list.replaceChildren()
  for(let n of [...catalog.versions].reverse()){
   if(!detailed&&!filter.value&&!n.major&&n.id!==catalog.version)continue
   const isCur=n.id===catalog.version
   let note=make('article','','fl-snapshot'+(isCur?' is-current':'')),files=n.change.map(k=>catalog.files[k]).join('、')
   if(!(versionText(n)+n.label+files+n.at).toLowerCase().includes(filter.value.toLowerCase()))continue
   const topRow=make('div','','fl-snap-head')
   const title=make('strong',versionText(n));title.title=n.label
   topRow.append(title,make('span',n.at.slice(5,16),'fl-snap-time'))
   const metaRow=make('div','','fl-snap-meta')
   metaRow.textContent=[files,lineage(n).replace(/^ · /,'')].filter(Boolean).join(' · ')
   const acts=make('div','','fl-snap-acts')
   if(!isCur||n.parent)acts.append(btn('对照',()=>{left=String(isCur?(detailed?n.parent:n.priorMajor||n.parent):n.id);right=String(catalog.version);return compare('split')},'fl-ghost-act'))
   if(!isCur)acts.append(btn('恢复整版',()=>reviewRestore(n.id),'fl-ghost-act'))
   note.append(topRow,metaRow,acts)
   list.append(note)
  }
 }
 paintList();filter.oninput=paintList
 const many=entries().length>1
 const topBar=make('div','','fl-hist-top')
 topBar.append(btn('修订路线',routePanel),btn(detailed?'收起小修改':'全部操作',()=>{detailed=!detailed;return historyPanel()}))
 const abCard=make('div','','fl-ab-panel')
 if(many){
  const abActs=make('div','','fl-ab-acts')
  abActs.append(btn('对照两版',()=>compare('split'),'primary'),btn('看修订痕迹',()=>compare('marks')))
  abCard.append(...pairSelectors(),abActs)
 }else abCard.append(make('small',noBase))
 show('历史版本 · '+catalog.controls.tag,topBar,...(tip?[make('p',tip,'fl-hist-tip')]:[]),abCard,
 make('small','默认显示大版本与当前稿，细粒度记录可在「全部操作」中查看。'),filter,list)
}
let biRows
function chip(row,box,original){
 const text=make('div')
 function render(){
  text.replaceChildren()
  if(row.translation){
   text.append(window.spvProse(row.translation,'ra-prose'))
   const list=(s,rx)=>s.match(rx)||[],diff=(a,b)=>JSON.stringify(a)!==JSON.stringify(b)
   const issues=[]
   for(const [label,rx] of [['数字',/[+\-−]?\d+(?:\.\d+)?(?:\\?%)?/g],['行内公式',/\$[^$]+\$/g],['引文或引用',/\\(?:cite\w*|eqref|ref)\{[^}]*\}/g]]){
    let u=list(row.s,rx),v=list(row.translation,rx)
    if(diff(u,v))issues.push(label+(diff(u.sort(),v.sort())?'内容或数量变化':'顺序变化'))
   }
   if(issues.length){const msg=make('small','核对译文 · '+issues.join(' · '));msg.style.color='#904515';text.append(msg)}
  }
  else text.append(make('small','尚无对应译文'))
 }
 render();box.append(text);activeRows.push({row,render})
 const update=async value=>{row.translation=value;render();drawer.close()}
 box.append(btn('校订译文',()=>{
  let edit=make('textarea');edit.value=row.translation||''
  show('对照译文',make('pre',original),edit,btn('保存译文',async()=>{
   const list=await api('reader-pairs')
   if(!list.rows.some(r=>r.tid===row.tid&&r.translation===row.translation))throw Error('译文或原文已变化，请重新打开')
   await api('translation',{tid:row.tid,text:edit.value,previous:row.translation,base:biRows.base,termsPreview:biRows.terms});await update(edit.value)
  },'primary'),make('small','仅保存到本机对照记录，不修改论文。'))
 }),btn('按需翻译',async()=>{
  const cat=await api('models'),s=await api('state'),models=make('select'),profiles=[]
  for(let [provider,x] of Object.entries(cat))for(let [model,y] of Object.entries(x.models))for(let effort of Object.keys(y.levels)){
   let opt=make('option',provider+' / '+model+' / '+effort);opt.value=String(profiles.length);models.append(opt);profiles.push({provider,model,effort})
  }
  if(!profiles.length)return show('按需翻译',make('p','请先在「AI 建议 → 智能体设置 → 配置本机」设置客户端。'))
  let status=make('p'),id=crypto.randomUUID(),runJob=btn('确认提交翻译',async()=>{
   if(!runJob.isConnected||runJob.dataset.sent)return
   await api('generate',{k:row.k,key:row.id,base:biRows.base,tid:row.tid,previous:row.translation,translate:true,preview:row.s,selection:'',profiles:[profiles[+models.value]],stream:true,id,request:'按术语表忠实翻译'})
   runJob.dataset.sent='yes';runJob.hidden=true;status.textContent='正在翻译…'
   let timer=setInterval(async()=>{try{let job=(await api('jobs'))[id+'-0'];if(!job)return
    status.textContent=job.draft||job.status
    if(job.seconds!=null){clearInterval(timer);if(job.status==='完成'){
     let result=(await api('reader-pairs')).rows.find(t=>t.tid===row.tid)
     if(result){row.translation=result.translation;render();status.textContent='完成 · 请核对译文'}
    }}
   }catch(e){clearInterval(timer);status.textContent=e.message}},350)
  },'primary')
  show('核对译文请求',make('small','只发送所列原文和术语表，不修改主稿。'),make('pre',row.s+'\n'+(s.terms||'')),models,runJob,status)
 }))
}
async function bilingual(){
 original();let seq=++generation;info('正在匹配原文与已有译文…')
 const cached=paired?.ms===manuscript()?paired.data:null
 const req=api('reader-pairs')
 let data=cached||await req;if(seq!==generation)return
 paired={ms:manuscript(),data}
 if(cached)req.then(fresh=>{
  if(seq!==generation||mode!=='bi')return
  if(JSON.stringify(data)!==JSON.stringify(fresh)){paired=null;bilingual().catch(err)}
 }).catch(e=>{if(seq===generation){paired=null;reset();err(e)}})
 let pos=anchor();mapParagraphs();clear();mode='bi';paint();biRows=data
 let ms=manuscript(),secs=ms.sections,cn=secs.find(s=>s.reading_heading==='中文摘要'),en=secs.find(s=>s.reading_heading==='英文摘要')
 let count=0,linked=0;activeRows=[];excluded=0
 const norm=t=>(t||'').replace(/\s+/g,'').trim()
 const normalized=data.rows.map(r=>[r,norm(r.s)]),byText=new Map();for(let [row,t] of normalized){if(!byText.has(t))byText.set(t,[]);byText.get(t).push(row)}
 for(let [i,s] of secs.entries()){
  for(let [j,p] of s.paragraphs.entries()){
   const w=wrap(i,j),body=w?.querySelector('.ra-part-text,.para-body')
   if(!w||!body||p.reading?.kind!=='text')continue
   let box=make('div','','spv22-side')
   const parallel=s===cn?en:s===en?cn:null
   if(parallel){
    const ours=s.paragraphs.filter(p=>p.reading?.kind==='text')
    if(ours[0]!==p)continue
    box.append(make('small',parallel.reading_heading+' · 原稿'))
    for(let obj of parallel.paragraphs.filter(p=>p.reading?.kind==='text')){
     const copy=wrap(secs.indexOf(parallel),parallel.paragraphs.indexOf(obj))?.querySelector('.ra-reading')?.cloneNode(true)
     if(copy){copy.className='';copy.removeAttribute('id');box.append(copy)}
    }
    linked++
   }else{
    const txt=norm(p.reading.tex);let matches=byText.get(txt)||[]
    if(!matches.length&&txt.length>10)matches=normalized.filter(([,s])=>s.includes(txt)&&s.length<txt.length+160).map(([r])=>r)
    if(matches.length===1){chip(matches[0],box,body.textContent);count++}
    else {excluded++;box.append(make('small','源段未唯一匹配，未纳入批量翻译。'))}
   }
   w.classList.add('spv22-grid');insert(w,box)
  }
 }
 restore(pos);info((linked?'中英摘要已配对 · ':'')+count+' 个源段可校订')
}
async function switchMode(key){
 if(key==='batch')return tasks()
 if(key==='history'){return historyPanel()}
 if(key==='read'){reset();original();return}
 if(key==='bi')return mode==='bi'?reset():bilingual()
 if(mode===key){reset();return}
 let seq=++generation;info('正在核对版本…');if(!catalog||!valid()||recent?.key!==pairKey())await load();if(generation!==seq)return
 if(!valid()&&entries().length>1){left=entries().find(e=>e[0]!==right)[0]}
 await compare(key)
}
let requestNo=0
window.spvReaderMode=async key=>{
 const id=++requestNo
 for(const n of toolbar.querySelectorAll('[data-reader-action]'))n.setAttribute('aria-busy',String(n.dataset.readerAction===key))
 try{await switchMode(key)}catch(e){if(id===requestNo)err(e)}
 finally{if(id===requestNo)for(const n of toolbar.querySelectorAll('[aria-busy]'))n.removeAttribute('aria-busy')}
}
 const pane=$('#view-review')
 if(pane){
  const visible=()=>toolbar.hidden=!pane.classList.contains('is-active')
  new MutationObserver(visible).observe(pane,{attributes:true,attributeFilter:['class']});visible()
 }

// The list and previews stay in this tab. No network/model requests on open.
let activeBatch=null,taskView=0,latest={}
const taskButton=btn('批量任务',tasks);taskButton.id='spv-batch'
if($('#fl-menu-batch'))taskButton.hidden=true
toolbar.insertBefore(taskButton,tools)
function tasks(){
 ++taskView
 if(activeBatch)return activeBatch.open()
 const body=[make('p','先预览范围，再确认发送。关闭面板后，已启动的任务会在本页继续。'),
 btn('引用自动体检',audit),btn('全文翻译',translations),btn('逐篇联网核验',verifyAll)]
 for(const t of Object.values(latest))body.push(btn('查看上次'+t.name,()=>t.open()))
 show('批量任务',...body)
}
function panel(title,items){
 const f=make('details');f.append(make('summary',title+' · '+items.length))
 for(const line of items)f.append(make('pre',line))
 return f
}
function batch(name,rows,runOne,skip,heading){
 if(activeBatch||!rows.length)return
 const summary=make('p'),bar=make('progress'),log=make('section'),back=btn('返回批量任务',tasks)
 const stop=btn('停止后续任务',async()=>{if(state.stop)return;state.stop=true;stop.hidden=true;summary.textContent='正在停止…'
   if(state.jid)await api('stop',{id:state.jid})})
 const state={name,open:()=>show(name,heading,summary,bar,stop,back,log,skip),stop:false}
 activeBatch=latest[name]=state;bar.max=rows.length;back.hidden=true;state.open()
 let done=0,failed=0
 function report(){
   bar.value=done+failed;summary.textContent='已返回 '+done+' · 未完成 '+failed+' · 剩余 '+(rows.length-bar.value)+' / '+rows.length
   taskButton.textContent=name+' '+bar.value+'/'+rows.length
 }
 report()
 ;(async()=>{
  try{
   for(let [i,item] of rows.entries()){
    if(state.stop)break
    let box=make('details'),title=make('summary',(i+1)+' · 处理中…');box.append(title);log.prepend(box)
    try{
      let label=await runOne(item,box,state)
      title.textContent=(i+1)+' · '+label;done++
    }catch(e){
      title.textContent=(i+1)+' · '+e.message;failed++
      if(name==='全文翻译'||/版本已变化/.test(e.message))state.stop=true
    }finally{state.jid=null}
    report()
   }
  }finally{
   stop.hidden=true;back.hidden=false;taskButton.textContent='批量任务 · '+(state.stop?'已停止':'已结束')
   activeBatch=null
  }
 })()
}
async function translations(){
 const ticket=++taskView
 if(mode!=='bi')await bilingual()
 if(ticket!==taskView||!drawer.open||mode!=='bi')return
 const [cat,data]=await Promise.all([api('models'),api('reader-pairs')])
 if(ticket!==taskView||!drawer.open)return
 if(data.base!==biRows.base)throw Error('原文已变化，请重新打开中英对照')
 const records=new Map(data.rows.map(r=>[r.tid,r])),rows=[],used=new Set(),skipped=[]
 for(const {row} of activeRows){
   const r=records.get(row.tid)
   if(!r||r.s!==row.s)throw Error('源段或术语已变化，请重新打开中英对照')
   if(used.has(r.tid))continue
   used.add(r.tid)
   if(r.translation){skipped.push('沿用译文 · '+r.s.slice(0,56));continue}
   rows.push(r)
 }
 const profiles=[],models=make('select')
 models.setAttribute('aria-label','翻译模型')
 for(const [provider,x] of Object.entries(cat))for(const [model,y] of Object.entries(x.models))for(const effort of Object.keys(y.levels)){
  const opt=make('option',provider+' / '+model+' / '+effort);opt.value=String(profiles.length);models.append(opt);profiles.push({provider,model,effort})
 }
 const note=make('small','只发送预览列出的原文和术语表。每段调用一次模型。已有双语摘要沿用原稿，独立公式、图表和参考文献不进入队列。未匹配 '+excluded+' 段。译文保存到本机对照区，请核对后使用。')
 const skip=panel('已有译文',skipped)
 const submit=btn('确认翻译 '+rows.length+' 段',()=>{
  const profile=profiles[+models.value]
  if(!profile||!submit.isConnected||activeBatch)return
  batch('全文翻译',rows,async(r,box,t)=>{
   const id=crypto.randomUUID();box.append(make('pre',r.s))
   await api('generate',{k:r.k,key:r.id,base:data.base,tid:r.tid,previous:r.translation,translate:true,preview:r.s,termsPreview:data.terms,selection:'',profiles:[profile],stream:true,id,request:'按术语表忠实翻译'})
   t.jid=id+'-0'
   if(t.stop)await api('stop',{id:t.jid})
   let job
   do{
    await new Promise(resolve=>setTimeout(resolve,650))
    job=(await api('jobs'))[t.jid]
    if(!job)throw Error('连接已变更，请核对任务记录')
   }while(job.seconds==null)
   if(job.status!=='完成')throw Error(job.status)
   const now=(await api('reader-pairs')).rows.find(x=>x.tid===r.tid)
   if(!now?.translation)throw Error('译文尚未匹配，请刷新后核对')
   for(const link of activeRows)if(link.row.tid===r.tid){link.row.translation=now.translation;link.render()}
   box.append(make('pre',now.translation))
   return '待校订 · '+r.s.slice(0,28)
  },skip,make('small','每段单独保存。中断后重新预览会跳过已有译文。请保持此页打开。'))
 },'primary')
 submit.disabled=!rows.length||!profiles.length
 show('全文翻译 · 核对发送内容',make('p','增量翻译 · 待处理 '+rows.length+' 段 · 沿用 '+skipped.length+' 段'),make('small','原文或术语表变化时重新翻译。相邻段落调整后，唯一且内容相同的原段沿用已有译文。'),note,panel('待翻译正文',rows.map(r=>r.s)),skip,panel('术语表',data.terms?[data.terms]:[]),profiles.length?models:make('p','请先在 AI 建议的智能体设置中配置本机。'),submit,btn('返回',tasks))
}

const suggestions=new Map()
function refKey(r){return JSON.stringify([r.n,r.key,r.title,r.year])}
async function refScan(){
 const ms=manuscript(),refs=Object.entries(ms.ref_index||{}).map(([n,r])=>({n,...r}))
 if(!refs.length){
  const s=await api('state')
  for(const [i,r] of (s.refs||[]).entries())refs.push({...r,n:r.numbers?.[0]||String(i+1)})
 }
 let used=new Set(),unknown=new Set(),dupes=new Map()
 const cites=[...paper.querySelectorAll('.spv-cite')].filter(n=>!n.closest('.spv22-extra,.ra-refs')&&/^(?:\[|\\cite)/.test(n.textContent))
 for(const n of cites)for(const id of window.spvRefTools.ids(n.textContent)){
  const r=refs.find(r=>r.n==id||r.key===id)
  if(r)used.add(r.n);else unknown.add(id)
 }
 for(const r of refs)if(r.doi){const k=r.doi.toLowerCase();dupes.set(k,1+(dupes.get(k)||0))}
 for(const r of refs){
  r.warnings=[]
  if(!r.doi)r.warnings.push('缺 DOI')
  if(r.ambiguous)r.warnings.push('题录冲突')
  if(r.doi&&dupes.get(r.doi.toLowerCase())>1)r.warnings.push('重复 DOI')
  if(!used.has(r.n))r.warnings.push('未在当前排版定位引用')
 }
 return {refs,unknown:[...unknown]}
}
async function audit(){
 const id=++taskView
 const {refs,unknown}=await refScan()
 if(!drawer.open||id!==taskView)return
 const missing=refs.filter(r=>!r.doi&&!r.ambiguous&&r.title?.length>=5&&r.title.length<=350)
 const problem=refs.filter(r=>r.warnings.length)
 const title=r=>'['+r.n+'] '+(r.title||r.key||r.s||'').slice(0,350)
 const note=make('p',refs.length+' 条题录 · '+refs.filter(r=>r.doi).length+' 条有 DOI · '+problem.length+' 条需复核')
 const skip=panel('本地检查',problem.map(r=>title(r)+'\n'+r.warnings.join(' · ')).concat(unknown.map(n=>'未找到题录 · '+n)))
 const preview=panel('将查询的题名',missing.map(title))
 const desc=make('small','只将下列题名发送到 Crossref。年份在本机比对，候选只用于本页核验，不写回文献库。')
 const search=btn('确认补查 '+missing.length+' 条题名',()=>{
  if(!search.isConnected||activeBatch)return
  batch('补查 DOI',missing,async(r,box)=>{
   box.append(make('strong',title(r)),make('small','题录年份 '+(r.year||'未知')))
   const res=await api('resolve-title',{title:r.title,year:r.year||''})
   let selected=make('small');box.append(selected)
   for(let c of res.candidates){
    const link=make('a',c.doi);link.href='https://doi.org/'+c.doi;link.target='_blank';link.rel='noreferrer noopener'
    box.append(make('p',c.title),link,make('small','题名相似度 '+Math.round(c.score*100)+'% · '+(c.years.join(' / ')||'年份未知')+(c.yearConflict?' · 年份不一致':'')),
    btn('选作本次核验候选',()=>{suggestions.set(refKey(r),c.doi);selected.textContent='已选 '+c.doi}))
   }
   if(res.candidates.length)box.append(btn('清除选择',()=>{suggestions.delete(refKey(r));selected.textContent='未选用'}))
   if(res.exact){const c=res.candidates[0];if(!suggestions.has(refKey(r)))suggestions.set(refKey(r),c.doi);selected.textContent='同题候选 · '+suggestions.get(refKey(r))}
   return '['+r.n+'] '+(res.exact?'同题候选，待核版本':res.candidates.length?'多版本或题名、年份待核':'未找到可靠候选')
  },skip,make('small','展开核对版本。唯一同题且年份无冲突的候选会标入下一次联网预览，可清除。完成后返回批量任务，点逐篇联网核验。'))
 },'primary')
 search.disabled=!missing.length
 show('引用自动体检',note,skip,preview,desc,search,btn('逐篇联网核验',verifyAll),btn('返回',tasks))
}

async function verifyAll(){
 const ticket=++taskView,ms=manuscript()
 const index=ms.ref_index||{},seen=new Set(),rows=[],skip=[]
 const cat=await api('reader-catalog')
 if(ticket!==taskView||!drawer.open)return
 const refs=Object.entries(index).map(([n,r])=>({n,...r}))
 if(!refs.length){
   const state=await api('state')
   if(ticket!==taskView||!drawer.open)return
   for(const [i,r] of (state.refs||[]).entries())refs.push({...r,n:r.numbers?.[0]||String(i+1)})
 }
 const sources=Array.from(paper.querySelectorAll('.spv-cite')).filter(n=>!n.closest('.spv22-extra,.ra-refs'))
 for(const r of refs){
   const doi=(r.doi||suggestions.get(refKey(r))||'').trim().toLowerCase(),title='['+r.n+'] '+(r.doi||(!doi&&r.openURL)?'':'【候选 · 待核版本】 ')+(r.title||r.key||r.s||'')
   if(r.ambiguous||(!doi&&!r.openURL)||seen.has(doi||r.openURL)){skip.push(title+' · '+(r.ambiguous?'题录冲突':!doi&&!r.openURL?'缺 DOI 或受支持的论文链接':'重复来源'));continue}
   seen.add(doi||r.openURL)
   const claims=Array.from(new Set(sources.flatMap(n=>{
     const v=n.textContent
     return /^(?:\[|\\cite)/.test(v)&&window.spvRefTools.ids(v).some(key=>key===r.n||key===r.key)?[window.spvRefTools.context(n,v).trim()]:[]
   })))
   rows.push({...r,doi,label:title,claim:claims.join('\n')})
 }
 const skips=panel('跳过并保留人工核对',skip)
 const note=make('small','仅查询公开 DOI 或学术站点论文链接。引用句在本机匹配，题录一致或词项相似都不能证明论断。请保持本页打开，停止后当前查询可能仍会返回。')
 const start=btn('确认联网核验 '+rows.length+' 篇',()=>{
  if(!start.isConnected||activeBatch)return
  batch('逐篇联网核验',rows,async(r,box)=>{
   box.append(make('strong',r.label),make('pre',r.claim||'未定位引用句，仅查来源'))
   const res=await api('deep',{requireCurrent:true,base:cat.version,doi:r.doi,openURL:r.openURL,title:r.title||'',claim:r.claim})
   window.spvRefTools.proof(box,res)
   const flag=res.flags?.length?res.flags.join(' · '):res.OpenAlex?.retracted?'撤稿标记':res.Crossref?.match===false?'DOI 不符':res.Crossref?.update?.length?'更新记录':res.status||'待核对'
   if(typeof res.Crossref!=='object'&&typeof res.OpenAlex!=='object'&&!res.fulltext)throw Error('['+r.n+'] 未取得资料')
   return '['+r.n+'] '+flag+' · '+(res.items?.length||0)+' 段候选证据'
  },skips,note)
 },'primary')
 start.disabled=!rows.length
 show('逐篇联网核验 · '+refs.length+' 条题录',note,panel('待查询来源',rows.map(r=>r.label+'\n'+(r.doi||r.openURL))),skips,start,btn('返回',tasks))
}

let timer
function refresh(){
 clearTimeout(timer);timer=setTimeout(()=>{
 if(drawn.length&&!drawn.some(n=>n.isConnected))layout.clear()
 if(mode!=='read'&&drawn.length&&!drawn.some(n=>n.isConnected)){reset();info('正文已刷新，请重新选择对照版本。')}
 },100)
}
new MutationObserver(()=>{warmTicket++;paired=null;layout.clear();recent=null;refresh();if(mode==='read')preheat()}).observe(paper,{childList:true})
window.flReadHead();setTimeout(preheat,160)
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&mode==='read')preheat()})
document.addEventListener('click',e=>{
 if(e.target.closest('[data-ra-mode]'))reset()
 const link=e.target.closest('.ra-pdf-link')
 if(link){
   e.preventDefault();e.stopImmediatePropagation()
   const more=$('#fl-more-popover');if(more)more.hidden=true
   const view=make('dialog');view.id='spv22-pdf'
   const controls=make('header','','fl-pdf-bar'),leftGrp=make('div','','fl-pdf-grp'),rightGrp=make('div','','fl-pdf-grp')
   const frameWrap=make('div','','fl-pdf-body')
   const frame=make('iframe','','fl-pdf-frame');frame.src=link.href+'#view=FitH';frame.title='PDF 矢量校样'
   const extLink=make('a','新标签 ↗','fl-pdf-link');extLink.href=link.href;extLink.target='_blank';extLink.rel='noopener'
   const save=make('a','下载 PDF','fl-pdf-link');save.href=link.href;save.download=''
   leftGrp.append(btn('← 返回正文',()=>view.close(),'fl-pdf-back'),make('span','PDF 矢量校样','fl-pdf-title'))
   rightGrp.append(extLink,save)
   controls.append(leftGrp,rightGrp)
   frameWrap.append(frame);view.append(controls,frameWrap)
   document.body.append(view);view.addEventListener('close',()=>view.remove());view.showModal()
 }
 if(e.target.closest('.spv22-hidden-source .para-add-btn,.spv22-hidden-source [data-scope]')){e.preventDefault();e.stopImmediatePropagation();info('请先点正文，核对当前版本后再批注。',true)}
},true)
paint()
})()
