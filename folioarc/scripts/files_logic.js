const $=id=>document.getElementById(id);let M=!current;const q=new URLSearchParams();
let S,K='0',V='read',dual=false,P=0,O=false,A,B,R=[],raw=null,sel=null,draft=null,seq=0,note=null,lastJob='',lastFocus='',busy=false;
const text=(tag,s='',cls='')=>{let n=document.createElement(tag);n.textContent=s;n.className=cls;return n},card=s=>text('div',s,'card'),line=(...x)=>{const n=text('div','','line');n.append(...x);return n},btn=(s,f,cls='')=>{let n=text('button',s,cls);n.onclick=wrap(f);return n};
function msg(s,error=false){$('msg').textContent=s;$('msg').className=error?'err':''}
function wrap(f){return async e=>{try{await f(e)}catch(ex){msg(ex.message,true);if($('modal').open)$('db').prepend(text('p',ex.message,'alert'))}}}
function on(id,f){$(id).onclick=wrap(f)}
function dialog(s,...children){$('dt').textContent=s;$('db').replaceChildren(...children);if(!$('modal').open)$('modal').showModal();$('modal').scrollTop=0}
function closeD(){$('modal').close()}on('dc',closeD)
async function api(act,d={}){
 const group=current;
 const result=await post(act,{base:S?.version||1,k:K,page:P,...d,group});
 if(group!==current)throw Error('已切换文件组，忽略旧响应');
 return result
}
const curr=()=>S.files[K],latest=()=>B==S.version,options=()=>S.options.filter(x=>x.k===K);
function fill(n,entries,value){n.replaceChildren(...entries.map(([i,t])=>new Option(t,i)));n.value=value;if(n.selectedIndex<0)n.selectedIndex=0}
/* STEPS */
let detailed=false
const tag=n=>S.versions[n-1]?.tag||'草稿 #'+n
function buttons(){
 if(!S)return
 const active=draft&&$('editor').value!==draft.s.replace(/\r\n?/g,'\n')
 for(const k of ['undo','redo']){
  const local=draft&&journal.peek(k)
  $(k).disabled=moving||(!local&&(!!active||!S.controls[k]))
  $(k).title=(k==='undo'?'撤销':'重做')+(local||S.controls[k+'Label']||'')+(k==='undo'?' (Ctrl+Z)':' (Ctrl+Y / Ctrl+Shift+Z)')
 }
 $('hist').textContent='历史版本 · '+(active?'未保存':S.controls.major?S.controls.tag:'草稿')
 $('pin').disabled=moving||(!active&&!!S.controls.major)
}
const journal=window.folioSteps($('editor'),buttons)
on('pin',async()=>{
 if(draft&&$('editor').value!==draft.s.replace(/\r\n?/g,'\n'))return save(draft,$('editor').value,null,true)
 if(draft)finish()
 const r=await api('checkpoint',{cursorSeq:S.controls.seq})
 await refresh(true);msg('已存为 '+r.controls.tag)
})
function lists(){
 fill($('file'),Object.entries(S.files).map(([k,p])=>[k,p.name]),K)
 let entries=S.versions.filter(v=>detailed||v.major||v.id===S.version||A==v.id||B==v.id).map(v=>[v.id,v.tag+' · '+v.label]).concat(options().map(o=>[o.id,'候选 · '+o.title+' / '+tag(o.base)]))
 fill($('a'),entries,A);fill($('b'),entries,B);A=$('a').value;B=$('b').value;
 buttons();
 $('pending').textContent='待办批注 '+S.notes.filter(n=>n.status==='待办').length;
 $('path').textContent=(curr().source&&curr().source!==curr().path?'文件组副本 · 源文件保持原样 · 来源 '+curr().source+'\n':'')+curr().path;
 $('path').style.whiteSpace='pre-wrap';
 $('fa-origin').textContent=curr().source&&curr().source!==curr().path?'文件组副本 · 查看来源':'查看文件位置';
 actions21();$('choices').replaceChildren(text('h3','候选方案 · '+options().length));
 for(let o of options().filter(o=>!o.partial).slice().reverse())$('choices').append(btn(o.title,()=>compare(o)));
}
let refreshId=0;
async function refresh(reset=false){const generation=++refreshId;const state=await api('state');if(generation!==refreshId)return;S=state;if(reset){B=S.version;A=S.versions[S.version-1].priorMajor||S.controls.undo||S.controls.redo||(S.versions.length>1?2:1);sel=null;note=null;$('sel').textContent='尚未选取';$('who').textContent='点击正文段落或直接划选'}lists();await render()}
function rich(node,s){
 for(let v of s.split(/(\$[^$\n]+\$|\\\[[\s\S]*?\\\]|\\\(.+?\\\)|\\includegraphics(?:\[[^\]]*\])?\{[^}]+\}|\\(?:cite\w*|ref|eqref)\{[^}]+\}|\[\d+(?:\s*[,，–-]\s*\d+)*\]|(?:Figure|Table|图|表)\s*\d+|!\[[^\]]*\]\([^)]+\))/gi)){
 if(!v)continue;
 if(/^(\$|\\\[|\\\()/.test(v)){const n=text('span',v,'math');n.dataset.eq=v.startsWith('$')?v.slice(1,-1):v.slice(2,-2);node.append(n)}
 else if(/^(?:\\(?:includegraphics|cite|ref|eqref)|\[\d|(?:Figure|Table|图|表)\s*\d|!\[)/i.test(v)){let n=text('a',v,'ref');n.href='#';n.onclick=wrap(async e=>{e.preventDefault();e.stopPropagation();await openRef(v,n)});node.append(n);if(v.startsWith('![')){let file=v.slice(v.indexOf('](')+2,-1).split('/').pop(),ver=node.closest('.para')?.dataset.version||B;api('asset',{target:file,kind:'image',base:Number(ver)||options().find(o=>o.id===ver)?.base||S.version}).then(h=>{if(h.length===1&&h[0].img&&h[0].exact){let im=new Image();im.alt=v;im.src=h[0].img;n.replaceChildren(im)}}).catch(()=>{})}}
 else node.append(document.createTextNode(v))
 }}
function mark(node,changes){for(const [op,s] of changes){let n=text(op==='+'?'ins':op==='-'?'del':'span');rich(n,s);node.append(n)}}
function pick(i,quote=''){
 let r=R[i].b;if(!r.id)return;sel={...r,quote:quote||r.s,i};note=null;$('sel').textContent=sel.quote||r.label;$('who').textContent=curr().name+' · '+(r.label||'第 '+(i+1)+' 段')+' · B';
 document.querySelectorAll('.selected').forEach(x=>x.classList.remove('selected'));$('p'+i)?.classList.add('selected')
}
function pane(r,i,side,rev){
 let d=text('div','','para');d.dataset.version=side==='a'?A:B; if(side==='b'){d.id='p'+i;d.dataset.i=i;d.onclick=()=>{if(!getSelection().toString())pick(i)};if(sel?.id===r.id&&r.id)d.classList.add('selected')}
 if(r.label)d.append(text('div',r.label,'label'));
 if(V==='split'&&matchMedia('(max-width:620px)').matches)d.prepend(text('div',side.toUpperCase(),'label'));
 if(rev&&R[i].a.img&&R[i].changed){let n=new Image();n.src=R[i].a.img;d.append(text('small','改前'),n,text('small','改后'))}
 if(r.img){let n=new Image();n.src=r.img;d.append(n);n.onclick=e=>{e.stopPropagation();if(side==='a'||!r.id){openRef('',n);return}pick(i);sel.region=[e.offsetX/n.width,e.offsetY/n.height];$('sel').textContent=r.label+' · 位置 '+sel.region.map(x=>(100*x).toFixed(1)+'%').join('，');if(!r.pages)openRef('',n)}}
 if(rev)mark(d,R[i].changes);else if(/^\s*\|.*\|\s*\n/.test(r.s))d.append(spvTable(r.s,rich));else if(/^#+ /.test(r.s)){let n=text(r.s.startsWith('# ')?'h2':'h3');rich(n,r.s.replace(/^#+ /,''));d.append(n)}else rich(d,r.s)
 if(dual&&r.id&&r.s){
  let orig=text('div','','fl-original');while(d.firstChild)orig.append(d.firstChild);d.append(orig);d.classList.add('fl-bilingual')
  let n=text('div','','zh');if(rev&&R[i].trans.length)mark(n,R[i].trans);else if(r.translation)rich(n,r.translation);else n.append(text('small','尚无译文 · 可校订或按需翻译'));d.append(n)}
 return d
}
async function math(){
 let ns=[...document.querySelectorAll('.math')];if(!ns.length)return;
 try{let m=await api('math',{expr:[...new Set(ns.map(n=>n.dataset.eq))]});for(let n of ns){let src=m[n.dataset.eq];if(!src)continue;let doc=new DOMParser().parseFromString(src,'application/xml');if(doc.documentElement.localName==='math'&&[...doc.querySelectorAll('*')].every(x=>x.namespaceURI==='http://www.w3.org/1998/Math/MathML'&&![...x.attributes].some(a=>/^on|href|src|style/i.test(a.name))))n.replaceChildren(document.importNode(doc.documentElement,true))}}catch{}
}
function draw(){
 $('versions').hidden=V==='read'&&S.versions.length===1&&!options().length;
 let index=$('filter').selectedIndex,body=$('paper');body.replaceChildren();
 for(let id of ['read','marks','split','bi'])$(id).classList.toggle('on',id===V||id==='bi'&&dual)
 $('legend').replaceChildren(text('b',curr().name),text('span',V==='read'?'B · '+$('b').selectedOptions[0].text:V==='marks'?'删除线为移除，下划线为新增':'左 A / 改前　　右 B / 改后'));
 $('edit').disabled=raw===null||!latest()||S.locked
 let n=0;R.forEach((r,i)=>{if(index===1&&!r.changed||index===2&&JSON.stringify(r.a.s.match(/[+−-]?\d+(?:\.\d+)?/g))===JSON.stringify(r.b.s.match(/[+−-]?\d+(?:\.\d+)?/g)))return;
 if(r.changed)n++;
 if(V==='read'&&!r.b.id)return;
 let pair=text('div','','pair'+(V==='split'?' two':''));if(V==='split')pair.append(pane(r.a,i,'a'));pair.append(pane(r.b,i,'b',V==='marks'));body.append(pair)})
 let pages=R[0]?.b.pages;$('paging').replaceChildren()
 if(pages)$('paging').append(btn('上一页',()=>{P=Math.max(0,P-1);O=false;return render()}),btn('下一页',()=>{P=Math.min(pages-1,P+1);O=false;return render()}),btn('识别本页 OCR',()=>{O=true;return render()}))
 msg(V==='read'?(latest()?'当前稿 · '+S.controls.tag:'预览中 · 未写入'):(n?n+' 处段落或对象变化':S.version===1&&!options().length?'当前只有一个版本，可从文件列表选择对照稿':'未发现差异')+(dual?' · 中英对照':''));
 math()
}
function loading(){
 ++seq; ++refreshId;R=[];sel=raw=note=null;
 $('edit').disabled=true;$('paper').setAttribute('aria-busy','true');
 $('paper').replaceChildren(text('span','正在读取文档…'));$('legend').replaceChildren();$('paging').replaceChildren();$('choices').replaceChildren()
}
async function render(){
 const id=++seq;
 try{
   const res=await api('compare',{a:A,b:B,ocr:O});
   if(id!==seq)return;
   R=res.rows;raw=res.raw;draw()
 }catch(e){if(id===seq){$('paper').textContent='读取未完成，请重选文件。';throw e}}
 finally{if(id===seq)$('paper').removeAttribute('aria-busy')}
}
for(let id of ['read','marks','split'])on(id,()=>{V=id;draw()});on('bi',()=>{dual=!dual;draw()})
$('filter').onchange=draw;
function guard(){note=null;if(draft)throw Error('请先保存或取消当前编辑');sel=null;$('sel').textContent='尚未选取'}
for(let id of ['a','b'])$(id).onchange=wrap(async()=>{if(draft){lists();return guard()}guard();A=$('a').value;B=$('b').value;await render()})
on('swap',async()=>{guard();[A,B]=[B,A];lists();await render()})
const pendingText=new Map();
async function go(k,id='',page=0){if(!S)return;if(draft){lists();return guard()}guard();pendingText.set(current+'|'+K,$('request').value);K=k;loading();$('request').value=pendingText.get(current+'|'+K)||'';P=page;O=false;closeD();$('filter').selectedIndex=0;await refresh(true);if(K===k)locate(id)}
function locate(id){let i=R.findIndex(x=>x.b.id===id);if(i>=0){pick(i);$('p'+i)?.scrollIntoView({block:'center'})}else scrollTo(0,0)}
$('file').onchange=wrap(()=>go($('file').value))
$('paper').onmouseup=()=>{let s=getSelection();if(!s.toString().trim())return;let rg=s.getRangeAt(0),parent=n=>(n.parentElement?.closest('[data-i]'));let a=parent(rg.startContainer),b=parent(rg.endContainer);if(!a||!b)return;let i=+a.dataset.i,j=+b.dataset.i;if(i===j){pick(i,s.toString());if(!sel.s.includes(sel.quote))pick(i)}else if(raw!==null){let first=R[i].b.s,last=R[j].b.s;let lo=R[i].b.offset,hi=R[j].b.offset;if(lo>=0&&hi>lo){pick(i);sel={id:'*',s:raw,quote:raw.slice(lo,hi+last.length)};$('sel').textContent=sel.quote;$('who').textContent='选取连续完整段落 · 请核对范围'}}}
function edit(r){if(!latest()||S.locked||r.ro)throw Error('请选当前可编辑源稿，或在「正文」中采纳');draft={...r,base:S.version};$('draft').hidden=false;$('paper').hidden=true;$('editor').value=r.s;journal.start(JSON.stringify([S.home,K,r.id]),S.versions[S.version-1].files[K]);$('editor').focus()}
function finish(){journal.clear();draft=null;buttons();$('draft').hidden=true;$('paper').hidden=false}
function chosen(){if(!sel)throw Error('请先点选正文段落');return sel}
on('modify',()=>{if(chosen().virtual)throw Error('请返回当前原文编辑');edit(chosen())});on('edit',()=>edit({s:raw,id:'*'}));on('cancel',finish)
async function save(r,value,option,pin=false){
 let d={key:r.id,text:value,before:r.s,base:r.base||S.version,option,confirm:true};
 if(r===draft&&!option)d.ops=journal.ops();
 let warnings=[];for(let [name,rx] of [['公式',/\$[^$]*\$|\\(?:ref|cite)\w*\{[^}]+\}/g],['数字或单位',/[+−-]?\d+(?:\.\d+)?(?:\s*(?:mm|cm|km|m|dB|s|kg|%))?/g],['否定词',/不|未|无|not\b|never\b/gi]])if(JSON.stringify(r.s.match(rx))!==JSON.stringify(value.match(rx)))warnings.push(name)
 dialog('确认写入 · '+curr().name,text('p',warnings.length?'请重点核对变化 · '+warnings.join('、'):'','alert'),text('small',tag(d.base)+' · '+curr().path),card('改前\n'+r.s),card('改后\n'+value),btn(pin?'确认保存并存为版本':'确认保存',async()=>{
  const v=await api('save',d);closeD();finish()
  if(pin){try{await api('checkpoint',{base:v.id,cursorSeq:S.controls.seq+1})}catch(e){msg('文件已保存，未固定版本。'+e.message,true)}}
  await refresh(true);V='marks';draw();locate(r.id)},'main'))
}
on('save',()=>save(draft,$('editor').value));document.addEventListener('keydown',e=>{if(draft&&e.ctrlKey&&e.key==='s'){e.preventDefault();$('save').click()}})
let moving=false
const queuedKeys=[]
function historyKey(kind){
 if(moving){if(queuedKeys.length<32)queuedKeys.push(kind);return}
 if(!document.querySelector('dialog[open]'))$(kind).click()
}
async function change(act,n){
 if(moving)return
 if(draft&&act!=='restore'){
  if(journal.move(act)||journal.composing||$('editor').value!==draft.s.replace(/\r\n?/g,'\n'))return
  if(n)finish()
 }
 if(!n)return
 guard()
 let d={n,base:S.version,cursorSeq:S.controls.seq}
 async function apply(){
  if(moving)return
  moving=true;$('undo').disabled=$('redo').disabled=true
  try{
   await api(act,{...d,confirm:true});closeD();await refresh(true)
  }catch(e){queuedKeys.length=0;if(!draft)await refresh(true);throw e}
  finally{
   moving=false;lists()
   while(queuedKeys.length&&!moving)historyKey(queuedKeys.shift())
  }
 }
 if(act!=='restore')return apply()
 let r=await api(act,d)
 if(!r.files.length)throw Error('当前内容已经相同')
 dialog('确认恢复整版 · '+tag(n),card(r.files.join('\n')),text('p','会生成新版本，已有记录保留。'),btn('确认并生成新版本',apply,'main'))
}
on('undo',()=>change('undo',S.controls.undo));on('redo',()=>change('redo',S.controls.redo))
$('undo').title='撤销 (Ctrl+Z)';$('redo').title='重做 (Ctrl+Y / Ctrl+Shift+Z)'
document.addEventListener('keydown',e=>{
 if(e.defaultPrevented||e.isComposing||e.altKey||!(e.ctrlKey||e.metaKey)||e.target.isContentEditable||(e.target!==$('editor')&&e.target.closest?.('input,select,textarea,[role="textbox"]'))||document.querySelector('dialog[open]'))return
 const key=e.key.toLowerCase(),kind=key==='z'?(e.shiftKey?'redo':'undo'):key==='y'&&!e.shiftKey?'redo':null
 if(kind){e.preventDefault();historyKey(kind)}
})
$('editor').addEventListener('folio-move',e=>historyKey(e.detail))
on('hist',()=>{let search=text('input');search.placeholder='版本、时间、来源';let box=text('div');function show(){box.replaceChildren();for(let v of S.versions.slice().reverse()){if(!detailed&&!search.value&&!v.major&&v.id!==S.version)continue;let s=v.tag+(v.id===S.version?' · 当前版':'')+(v.parent?' · 来自 '+tag(detailed?v.parent:v.priorMajor||v.parent):'')+' · '+v.label+'　'+v.at;if(!s.toLowerCase().includes(search.value.toLowerCase()))continue;let r=text('div','','route');r.append(text('b',s),text('div',v.change.map(i=>S.files[i].name).join('、'),'label'),line(btn('对照',async()=>{guard();A=(detailed?v.parent:v.priorMajor)||v.parent||S.version;B=v.id;V='split';lists();closeD();await render()}),...(v.id===S.version?[]:[btn('恢复整版',()=>change('restore',v.id))])));box.append(r)}}search.oninput=show;show();dialog('历史版本 · 当前 '+S.controls.tag,btn(detailed?'收起小修改':'全部操作',()=>{detailed=!detailed;lists();$('hist').click()}),search,box)})
async function compare(o){guard();if(o.blob)return visual(o);A=o.base;B=o.id;V='split';lists();await render();dialog(o.title,card(o.why||'从正文提交'),card(o.before),card(o.new),o.external?text('p','请在「正文」中确认采纳'):o.base===S.version?btn('选择采纳',()=>save({id:o.key,s:o.before,base:o.base},o.new,o.id),'main'):text('p','历史候选，基准已变化，仅供对比'))}

on('note',async()=>{let r=chosen(),s=$('request').value.trim();if(!s||!latest()&&!r.virtual)throw Error('请输入批注');await api('note',{reviewOnly:!!r.virtual,key:r.id,quote:r.quote,region:r.region,text:s,points:attachPoints()});dropLinks();$('request').value='';await refresh()})
on('pending',()=>{let box=text('div');for(let n of S.notes.slice().reverse()){let el=card(n.status+' · '+S.files[n.k].name+' · '+tag(n.base)+'\n'+n.s+'\n'+n.quote);el.append(line(btn('定位',async()=>{await go(n.k,n.key);note=n.id;$('request').value=n.s;if(!sel||!sel.s.includes(n.quote)){note=null;msg('原文已变化，请核对旧批注',true)}}),btn(n.status==='待办'?'已执行':'重开',async()=>{await api('resolve',{id:n.id,status:n.status==='待办'?'已执行':'待办'});closeD();await refresh()})));box.append(el)}dialog('批注记录',box)})
on('gloss',()=>{let f=text('textarea');f.value=S.terms;dialog('译文术语 · 每行一个对应词',f,btn('保存术语表',async()=>{await api('terms',{text:f.value});closeD();await refresh()}))})
on('trans',()=>{let r=chosen(),f=text('textarea');f.value=r.translation||'';dialog('原文与译文',card(r.s),f,line(btn('保存校订',async()=>{await api('translation',{tid:r.tid,text:f.value});dual=true;closeD();await refresh()}),btn('按需翻译',()=>models(true)),btn('选择对照文件',async()=>{let box=text('div');for(let [k,v] of Object.entries(S.files))if(k!==K)box.append(btn(v.name,async()=>{let x=await api('compare',{a:B,b:B,k});let list=text('div');
 let align=await api('alignment',{base:Number(B),other:k});let m=align.find(z=>z.left.some(l=>l.id===r.id));if(m?.right.length){let value=m.right.map(t=>t.s).join('\n');list.append(card('自动匹配建议 · 请核对段落合并和数字\n'+value),btn('使用对应译文',()=>{f.value=value}))}for(let a of x.rows){if(!a.b.s)continue;let box=card(a.b.s);box.append(btn('加入本段',()=>{f.value+=(f.value?'\n':'')+a.b.s}));list.append(box)}dialog('选择一段或多段',f,btn('保存对应',async()=>{await api('translation',{tid:r.tid,text:f.value});dual=true;closeD();await refresh()}),list)}));dialog('选择译稿',box)})))})
async function find(query){if(!query)throw Error('请输入要查找的文字');let rows=await api('find',{query});let box=text('div');for(let m of rows){let n=card(m.s);n.prepend(btn(m.label,()=>go(m.k,m.key,m.page)));box.append(n)}dialog(rows.length?'找到 '+rows.length+' 处 · 请核对来源':'未找到对应原文',box)}
on('find',()=>find($('query').value));on('link',()=>find(chosen().quote.slice(0,80)))
async function lookup(v){
 if(/^!\[/.test(v)){let f=v.split('](').pop().slice(0,-1).split('/').pop();let m=Object.entries(S.files).filter(([k,x])=>x.name===f);if(m.length===1){let x=await api('compare',{k:m[0][0],a:S.version,b:S.version});let img=new Image();img.src=x.rows[0].b.img;return dialog(f,img,btn('打开图件',()=>go(m[0][0])))}}
 if(/^(?:Figure|Table|图|表|\\ref|\\eqref)/i.test(v))return find(v.replace(/\\(?:eq)?ref\{(.*)\}/,'$1'))
 let ids=v.replace(/\\cite\w*\{|[{}\[\]]/g,'').split(/[,，]/).map(x=>x.trim()),box=text('div')
 let hits=S.refs.filter((r,i)=>!v||ids.includes(r.key)||ids.includes(String(i+1)))
 if(!hits.length)box.append(card('未找到题录，请一并打开 BibTeX 或 RIS。'))
 for(let r of hits){let el=card(r.s);el.append(text('div','候选题录 · 数字顺序须核对原文','alert'),btn('定位题录',()=>go(r.k)),btn('跳至引用',()=>find(v||r.key)));if(/^10\.\d{4,9}\//.test(r.doi)){let a=text('a','打开 DOI ↗');a.href='https://doi.org/'+r.doi;a.target='_blank';a.rel='noreferrer';el.append(line(a,btn('联网查题录与摘要',async()=>{let res=await api('lookup',{doi:r.doi,key:sel?.id});el.append(card(JSON.stringify(res,null,2)))})))}box.append(el)}
 let f=text('input');f.placeholder='查本地全文中的关键表述';dialog('参考文献 · 未经原文核对的陈述均为未核实',line(f,btn('本地查证',()=>find(f.value))),box)
}
on('refs',()=>openRef('',null))
async function models(translate=false,notes=null){
 let r=notes?{s:'',quote:notes.map(n=>n.quote+'\n'+n.s+'\n'+(n.points||[]).slice(0,-1).map(p=>p.quote).join('\n')).join('\n\n')}:chosen();if(!Number(B)&&!r.virtual)throw Error('请选已保存的基准稿');if(!latest()&&!translate&&!r.virtual)throw Error('请选择当前稿');let cat=await api('models'),box=text('div'),choices=[]
 for(let [provider,client] of Object.entries(cat)){
 let check=text('input');check.type='checkbox';check.checked=!choices.length;
 let model=text('select'),effort=text('select');fill(model,Object.keys(client.models).map(m=>[m,m]),'')
 model.onchange=()=>{let m=client.models[model.value];fill(effort,Object.keys(m.levels).map(t=>[t,t]),m.default)};model.onchange()
 box.append(line(check,text('b',provider),model,effort));choices.push(()=>check.checked?{provider,model:model.value,effort:effort.value}:null)
 }
 let stream=text('input');stream.type='checkbox';stream.checked=true;box.append(line(stream,text('small','实时预览 · Codex 使用本机 app-server 配置，兼容模式请取消勾选')))
 let routes=[];if(notes)for(let n of notes){let f=text('select');fill(f,[['*','全部已选智能体'],...Object.keys(cat).map(t=>[t,t])],'*');box.append(line(f,text('small',n.s.slice(0,80))));routes.push(f)}
 let request=notes?'按各条批注处理，关联选文仅作参考':translate?'按术语表忠实中英互译，输出另一语言。':$('request').value
 if(!choices.length)return dialog('没有已配置的模型',btn('配置本机',setup))
 dialog('核对发送内容 · '+(translate?'翻译':'分析'),card((translate?r.s:r.quote)+'\n\n'+request+(translate?'\n'+S.terms:'')),box,btn('确认提交',async e=>{
 let profiles=choices.map(f=>f()).filter(Boolean);if(!profiles.length||translate&&profiles.length>1)throw Error('请选择智能体，翻译只选一路')
 if(notes){
 let items=notes.map((n,i)=>({note:n.id,profiles:profiles.filter(p=>routes[i].value==='*'||p.provider===routes[i].value)}))
 if(items.some(x=>!x.profiles.length))throw Error('请勾选每条批注所分配的智能体')
 e.target.disabled=true;await api('batch',{items,stream:stream.checked,id:crypto.randomUUID()});closeD();lastJob='';poll();return
 }
 e.target.disabled=true;await api('generate',{profiles,stream:stream.checked,id:crypto.randomUUID(),key:r.id,request,reviewOnly:!!r.virtual&&!translate,base:r.virtual?S.version:Number(B),preview:translate?r.s:r.quote,previous:r.translation,selection:translate?'':r.quote,tid:r.tid,translate,note});closeD();lastJob='';poll()
 },'main'))
}
on('analyze',()=>models())
let lastFinished='';async function poll(){
 try{let j=await api('jobs'),signature=JSON.stringify(j);if(signature!==lastJob){lastJob=signature;$('jobs').replaceChildren();for(let [id,x] of Object.entries(j).reverse())$('jobs').append(line(text('small',x.label+' · '+tag(x.base)+' · '+x.status+(x.seconds?' '+x.seconds+'s':'')),...(x.seconds?[]:[btn('停止',()=>api('stop',{id}))])));for(const j0 of Object.values(j))if(j0.analysisResult)$('jobs').append(card(j0.label+' · 分析意见\n'+j0.analysisResult));else if(j0.draft)$('jobs').append(card(j0.label+' · 预览中，未校验\n'+j0.draft))
 let finished=Object.entries(j).filter(([id,x])=>x.seconds).map(([id])=>id).join(',');
 if(finished!==lastFinished){lastFinished=finished;let s=await api('state');if(s.version===S.version){S=s;lists();if(dual&&!draft&&!getSelection().toString())await render()}else msg('当前稿已有新版本，请先保留草稿再刷新',true)}
 }
 if(Object.values(j).some(x=>!x.seconds))setTimeout(poll,130)
 }catch(e){msg('读取任务失败，请刷新查看，未重新提交。',true)}
}
async function setup(){dialog('配置本机',card('正在检查本机客户端…'));let info=await api('detect-clients'),box=text('div'),fields={};
 for(let [k,label] of [['codex','Codex'],['agy','Antigravity'],['claude','Claude Code'],['cursor','Cursor'],['gemini','Gemini CLI']]){
 let f=text('select');fields[k]=f;fill(f,[['','保持现状'],...info[k].options.map(x=>[x.ticket,x.path])],'')
 box.append(text('p',label+' · '+info[k].status),line(f,btn('浏览…',async()=>{let r=await api('pick-client',{provider:k});if(r.ticket){f.add(new Option(r.path,r.ticket));f.value=r.ticket}})))}
 dialog('配置本机',box,btn('保存所选程序',async()=>{let choices={};for(let k in fields)if(fields[k].value)choices[k]=fields[k].value;let r=await api('set-clients',{choices});if(r.refresh_agy)await api('models',{refresh:true});closeD();msg('配置已保存')}))
}
on('setup',setup)
on('out',()=>{
 let box=text('div'),e=curr().e;
 function action(label,act,data={}){box.append(btn(label,async()=>{let r=await api(act,{...data,base:Number(B)});box.append(card(Object.values(r).join('\n')))}))}
 if(!Number(B))throw Error('请先选择已保存版本')
 action('导出 B 版副本','export')
 if(e==='docx')action('导出本次修订稿与清洁稿','export',{word:true})
 if(e==='pdf')action('导出 PDF 点位批注','export',{annotated:true})
 if(e==='svg'&&latest()){
 let src=text('select'),x=text('input'),y=text('input');x.value='1';y.value='2';x.title='横轴列号，从 1 开始';y.title='纵轴列号，从 1 开始'
 fill(src,Object.entries(S.files).filter(([k,v])=>['csv','tsv'].includes(v.e)).map(([k,v])=>[k,v.name]),'')
 if(src.options.length)box.append(text('h3','图源数据 · 横轴列 / 纵轴列'),line(src,x,y),btn('生成折线图候选',async()=>{let o=await api('plot',{source:src.value,x:Number(x.value)-1,y:Number(y.value)-1});closeD();S=await api('state');lists();await compare(o)}))
 }
 if(e==='pdf')action('导出可编辑文字稿','export',{pdf:true})
 if(S.windowsOffice&&['doc','odt','rtf'].includes(e))action('使用本机 Word 转换为 DOCX 副本','convert')
 if(['png','jpg','jpeg'].includes(e)&&!M){let f=text('input');f.type='file';f.accept='image/png,image/jpeg';box.append(f,btn('确认更换图件',async()=>{let file=f.files[0];if(!file)return;let value=await new Promise(ok=>{let reader=new FileReader();reader.onload=()=>ok(reader.result.split(',')[1]);reader.readAsDataURL(file)});await api('picture',{source:file.name,value,confirm:true});closeD();await refresh(true)}))}
 dialog('导出与图件 · '+curr().name,box,card('版本库 '+S.home))
})


window.addEventListener('beforeunload',e=>{if(draft&&$('editor').value!==draft.s.replace(/\r\n?/g,'\n')){e.preventDefault();e.returnValue=''}})
window.addEventListener('focus',()=>{if(!S||draft)return;api('state').then(s=>{if(s.version!==S.version){msg('稿件已在外部更新，请核对后刷新。',true);return}S=s;lists()}).catch(()=>{})})
V=['read','marks','split'].includes(q.get('view'))?q.get('view'):'read';dual=q.get('view')==='bi'
/* EXTRA */
wrap(async()=>{if(q.get('file'))K=q.get('file');await refresh(true);if(q.get('block'))locate(q.get('block'));if(q.get('view')==='history')$('hist').click();poll();setInterval(async()=>{if(!active()||document.hidden||moving||draft||getSelection().toString()||$('modal').open)return;try{let info=await api('ping');if(moving||draft)return;if(info.head!==S.version||info.seq!==S.controls.seq){await refresh(true)}else if(info.count!==S.options.filter(o=>!o.partial).length){S=await api('state');lists()}}catch{}},2400)})()
