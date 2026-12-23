const openRef=installReferences({api,meta:async n=>{let version=n?.closest('[data-version]')?.dataset.version||B,base=Number(version)||options().find(o=>o.id===version)?.base||S.version;return {...S,k:K,base,refs:base===S.version?S.refs:await api('refs',{base})}},jump:async(k,id,page)=>{
 const prev={k:K,a:A,b:B,mode:V,page:P,y:scrollY}
 await go(k,id,page)
 const back=btn('← 返回引文位置',async()=>{guard();K=prev.k;A=prev.a;B=prev.b;P=prev.page;V=prev.mode;lists();await render();scrollTo(0,prev.y);back.remove()})
 back.id='backToCitation';$('backToCitation')?.remove();$('query').before(back)
}})
const picker=text('div','','line');picker.id='floating';picker.hidden=true;document.body.append(picker)
const styles=text('style','#floating{position:fixed;z-index:8;background:#132d34;border-radius:9px;padding:4px;box-shadow:0 5px 16px #2344}#floating button{border:0;background:transparent;color:white;padding:7px 9px}#floating button:hover{background:#187871}#paper img{cursor:zoom-in}#paper .ref img{max-height:210px;width:auto;max-width:96%;border-radius:6px}#paper .para{scroll-margin-top:198px}.proof-img{cursor:crosshair;max-width:100%;max-height:none}#db select{max-width:95%}#db article{min-height:0}.badge{color:#155f5c;background:#e5f1ef;padding:4px 9px;border-radius:5px}#outline{max-height:220px;overflow:auto}#outline button{display:block;margin:4px 0;text-align:left}#tools21{display:flex;flex-wrap:wrap;gap:5px}#tools21 button{font-size:13px}#jobs .card{white-space:pre-wrap;max-height:300px;overflow:auto}')
document.head.append(styles)
let linked=[],batchItems=null
function point(){let r=chosen();return {k:K,key:r.id,base:S.version,page:P,quote:r.quote,region:r.region}}
function saveLink(){
 if(!latest()&&!chosen().virtual)throw Error('请选择原文')
 let n=point();if(!linked.some(a=>a.key===n.key&&a.k===K&&a.quote===n.quote))linked.push(n)
 $('linkCount').textContent='关联 '+linked.length+' 处 · 清除';$('linkCount').hidden=false
 msg('已记下 '+linked.length+' 处。继续选取，再点「保存批注」。最后选区为改写目标。')
}
function showMenu(x,y){if(!sel||!latest()&&!sel.virtual||draft)return;picker.hidden=false;picker.style.left=Math.max(4,Math.min(x,innerWidth-picker.offsetWidth-6))+'px';picker.style.top=Math.max(4,Math.min(y-54,innerHeight-picker.offsetHeight-8))+'px'}
picker.append(btn('＋ 批注选句',()=>{$('request').focus()}),btn('关联选句',saveLink),btn('AI 分析',()=>{batchItems=null;let entry=text('textarea');entry.placeholder='请输入修改要求';entry.value=$('request').value;entry.style.width='100%';dialog('分析选文',card(chosen().quote),entry,btn('选择智能体',async()=>{if(!entry.value.trim())throw Error('请先填写修改要求');$('request').value=entry.value;await models()},'main'));entry.focus()}))
picker.addEventListener('mousedown',e=>e.preventDefault());picker.addEventListener('click',()=>picker.hidden=true)
document.addEventListener('mousedown',e=>{if(!picker.contains(e.target)&&e.button!==2)picker.hidden=true})
document.addEventListener('scroll',()=>picker.hidden=true,true)
$('paper').addEventListener('mouseup',e=>{if(getSelection().toString().trim()&&e.target.closest('[data-i]'))showMenu(e.clientX,e.clientY)})
$('paper').addEventListener('contextmenu',e=>{let n=e.target.closest('[data-i]');if(n&&latest()){e.preventDefault();if(!getSelection().toString().trim())pick(+n.dataset.i);showMenu(e.clientX,e.clientY)}})
let lc=btn('清除关联',()=>{linked=[];lc.hidden=true});lc.id='linkCount';lc.hidden=true;$('request').before(lc)
window.flCurrentVersion=()=>S.version
window.flChooseStudio=(pieces,range)=>{
 let orig=pieces[0].wrap,quote=pieces.map(p=>(p.origin?'【'+p.origin+'】':'')+p.value).join('\n\n')
 if(pieces.some(p=>p.origin)||!sel||sel.quote!==quote){
  let row=R[+orig.dataset.i]?.b
  sel={id:row?.id||'*',s:quote,quote,virtual:true}
  $('sel').textContent=quote;$('who').textContent=curr().name+' · 视图选文 · 仅分析'
 }
 let box=range.getBoundingClientRect();showMenu(box.left,Math.max(68,Math.min(innerHeight-20,box.top)))
}
function dropLinks(){linked=[];lc.hidden=true}
function attachPoints(){let n=point();return [...linked.filter(x=>x.k!==n.k||x.key!==n.key||x.quote!==n.quote),n]}
function pending(){
 let box=text('div'),status=text('select'),query=text('input'),picked=new Set()
 query.placeholder='搜索意见或原文';fill(status,[['待办','待办'],['已执行','已执行'],['全部','全部']],'待办')
 let send=btn('分配智能体',async()=>{
  let notes=S.notes.filter(n=>picked.has(n.id)&&n.status==='待办')
  if(!notes.length)throw Error('请选择待办批注')
  for(let n of notes)if(n.base!==S.version)throw Error('有批注所用版本已变化，请先定位核对')
  batchItems=notes;await models(false,notes)
 },'main')
 function show(){box.replaceChildren()
 for(let n of S.notes.slice().reverse()){
 if(status.value!=='全部'&&status.value!==n.status||!(n.s+n.quote).toLowerCase().includes(query.value.toLowerCase()))continue
 let item=card(''),check=text('input');check.type='checkbox';check.checked=picked.has(n.id);check.disabled=n.status!=='待办';check.onchange=()=>{check.checked?picked.add(n.id):picked.delete(n.id);send.textContent='分配智能体 · '+picked.size}
 item.append(line(check,text('b',n.status+' · '+S.files[n.k].name+' · V'+n.base)),text('p',n.s))
 for(let [i,r] of (n.points||[n]).entries()){
  item.append(btn('定位 '+(i+1)+' · '+r.quote.slice(0,70),async()=>{await go(r.k,r.key,r.page||0);note=n.id;$('request').value=n.s;if(r.key==='*'&&raw?.includes(r.quote)){sel={id:'*',s:raw,quote:r.quote};$('sel').textContent=r.quote}
  if(!sel||!sel.s.includes(r.quote)){note=null;msg('原文已变化，请复核',true)}else{sel.quote=r.quote;$('sel').textContent=r.quote}}))
 }
 item.append(btn(n.status==='待办'?'标记已执行':'重开',async()=>{await api('resolve',{id:n.id,status:n.status==='待办'?'已执行':'待办'});S=await api('state');lists();show()}));box.append(item)
 }}
 query.oninput=status.onchange=show;show();dialog('待办批注与关联意见',line(query,status,send),box)
}
on('pending',pending)
const extbar=text('div');extbar.id='tools21';$('sel').parentNode.before(extbar)
async function office(){
 let s=await api('native-status'),box=text('div');let active=s.active
 box.append(card('独立副本交给本机 Office。保存并关闭后回来预览，确认后写入当前稿，可另存为版本。原稿与工作台版本不直接交给外部程序。'))
 if(s.summary?.revisions)box.append(text('p','原批注 '+s.summary.comments+' · 书签 '+s.summary.bookmarks+' · 域 '+s.summary.fields+' · 修订 '+s.summary.revisions.length))
 if(!active)box.append(btn('创建副本并打开',async()=>{await api('native-start',{launch:true});await office()},'main'))
 else{
 let args={session:active.id,confirm:true}
 box.append(card(active.path),btn('重新打开副本',()=>api('native-resume',{launch:true})),btn('保留副本并结束此轮',async()=>{if(confirm('副本将保留，不写入当前稿。')){await api('native-keep',args);closeD()}}),btn('取回并核对',async()=>{
 let r=await api('native-preview',args),changes=text('div');changes.append(text('p','内容摘要 '+r.digest.slice(0,16)),card(r.diff||'原生结构或样式变化，请在 Office 核对。'))
 if(r.current)changes.append(card(JSON.stringify(r.current,null,2)))
 for(let w of r.warnings)changes.prepend(text('p',w,'alert'))
 dialog('原生改动预览 · '+curr().name,changes,btn('确认写入当前稿',async()=>{await api('native-adopt',{...args,digest:r.digest});closeD();await refresh(true);V='marks';draw()},'main'))
 },'main'))
 }
 dialog('原生编辑 · '+curr().name,box)
}
async function proof(act='proof-view',args={}){
 let s=await api(act,args)
 if(act==='proof-build')s=await api('proof-view')
 let n=new Image();n.className='proof-img';n.src=s.img
 let loc=text('div')
 n.onclick=wrap(async e=>{
  let items=await api('proof-hit',{pdf:s.pdf,index:s.index,x:e.offsetX/n.width,y:e.offsetY/n.height})
  loc.replaceChildren();for(let r of items)loc.append(btn(r.file+' · 第 '+r.line+' 行/段 · '+r.s.slice(0,74),()=>go(r.k,r.key)))
  if(!items.length)loc.append(text('p','此位置缺少映射，请点正文行。'));loc.scrollIntoView({block:'nearest'})
 })
 dialog('PDF 校样 · V'+s.base+' · '+(s.index+1)+' / '+s.pages,line(btn('上一页',()=>proof('proof-view',{index:Math.max(s.index-1,0)})),btn('下一页',()=>proof('proof-view',{index:Math.min(s.pages-1,s.index+1)})),text('small',s.stale?'原稿已变，请重新生成':'点击页面文字，核对并跳转源段')),loc,n,card(s.path))
}
function compileUI(){
 let tex=curr().e==='tex'
 let box=text('div');box.append(card(tex?'在私有临时目录用 Tectonic 离线编译已登记的相对路径材料。仅编译信任的稿件，失败保留上一份校样。':'调用本机 Word 导出独立校样并构建段落位置索引。'))
 let run=async pick=>{msg('正在生成 PDF…');await proof('proof-build',{pick})}
 box.append(btn('生成与联动',()=>run(false),'main'));if(tex)box.append(btn('选择编译器并生成',()=>run(true)))
 dialog('生成 PDF 校样',box)
}
function actions21(){
 let e=curr().e;extbar.replaceChildren(btn('章节目录',()=>{let out=text('div');out.id='outline'
 for(let [i,r] of R.entries())if(/^(?:#+ |\\(?:section|chapter|subsection))/.test(r.b.s)||i===0)out.append(btn(r.b.s.slice(0,50)||r.b.label,()=>{closeD();locate(r.b.id)}))
 dialog('章节与文件',out,...Object.entries(S.files).map(([k,f])=>btn(f.name,()=>go(k))))}),btn('关联选句',saveLink))
 if(!M&&['docx','pptx','xlsx'].includes(e))extbar.append(btn(S.windowsOffice?(e==='docx'?'Word 原生编辑':'Office 原生编辑'):'Office 副本编辑',office))
 if(e==='tex'||(e==='docx'&&S.windowsOffice))extbar.append(btn('生成校样',compileUI),btn('查看校样',()=>proof()),btn('定位 PDF',()=>proof('proof-forward',{key:chosen().id})))
 if(['svg','csv','tsv','xlsx','png','jpg','jpeg'].includes(e))extbar.append(btn('科研图表',plotUI))
}
