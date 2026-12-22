// Only the current saved inbox participates. Never inspect drafts or archived manuscripts.
const scopeNames={near:'原段与相邻段落',selection:'仅批注和目标原文',section:'所在小节',paper:'全文正文（不含文件和图像）'};
const todoCount=el('b','','…'), todoButton=btn('待办批注',()=>openTodo());
todoButton.id='ra-todo';const needsCount=el("span","todo-needs");needsCount.hidden=true;todoButton.append(todoCount,needsCount);toggle.before(todoButton);
let pendingVersion='',pendingPack=null,todoSeq=0,drawSeq=0,timerTodo;
const selectedTodo=new Set();
let chosenScope='near',extraTodo='';
const reviewReasons={content_changed:'主稿已更新',figure_changed:'图件已更新',baseline_changed:'比较基准已变更',needs_confirm:'待确认',rejected:'已退回'};
const todoTags={linked:'关联',range:'多段',document:'全文',paragraph:'正文',figure:'图件',table:'表格',title:'标题',section:'章节',heading:'节标题',gap:'插入位置',revision:'修订',cell:'表格',caption:'图注'};
function headingFor(c){
 return [todoTags[c.target_type]||'批注',c.figure||c.section_heading,Number.isInteger(c.para_index)?'第 '+(c.para_index+1)+' 段':''].filter(Boolean).join(' · ')
}
function refreshTodo(){clearTimeout(timerTodo);timerTodo=setTimeout(()=>loadTodo().catch(()=>{todoCount.textContent='…'}),260)}
async function loadTodo(){
 const seq=++todoSeq,data=await api('/todo');
 if(seq!==todoSeq)return pendingPack||data;
 const now=data.revision+'-'+data.content,changed=pendingVersion&&now!==pendingVersion;
 if(changed)selectedTodo.clear();
 pendingVersion=now;pendingPack=data;
 const valid=data.rows.filter(x=>x.state==='pending'),review=data.rows.length-valid.length;
 for(const id of selectedTodo)if(!valid.some(x=>x.c.comment_id===id))selectedTodo.delete(id);
 todoCount.textContent=valid.length;needsCount.hidden=!review;needsCount.textContent=review?'复核 '+review:'';
 todoButton.title='已保存待办 '+valid.length+' 条 · 需复核 '+review+' 条 · 已执行 '+data.done+' 条';
 todoButton.classList.toggle('has-review',!!review);
 const msg=$('ra-todo-warning');
 if(msg&&dialog.open&&msg.dataset.version!==JSON.stringify([now,data.done,data.rows.map(x=>[x.c.comment_id,x.state])])){
   msg.hidden=false;msg.textContent='批注或原稿已更新，请刷新列表后再选。';
 }
 return data
}
function ensureReady(data){
 const b=window.spvTodoBridge;
 if(!b?.ready())throw Error('批注同步尚未完成，请等待保存或重试同步。');
 if(b.revision()!==data.revision||b.content()!==data.content)throw Error('页面和正式版本不同步，请在保存后刷新看板。')
}
async function inspectAgain(item,data){
 const args={id:item.task.id,revision:data.revision,content:data.content};
 const check=await api('/recheck',args),area=modal('核对新版本中的原段');
 area.append(title('这一段仍在原位置，内容一致'),small(check.file+' · 第 '+check.line+' 行'),p(check.paragraph,'ra-quote'),
   title('已保存的批注'),p(item.c.body),risk('重新关联会将这条批注和已有候选绑定到当前版本。请核对其他段落的变化是否影响本条建议。本操作不会写入正文。'));
 const confirm=el('input');confirm.type='checkbox';
 const label=el('label');label.append(confirm,'已核对原文与意见，允许在当前版本中继续审阅');
 const ok=btn('确认重新关联',async()=>{
   if(!confirm.checked)return;ensureReady(data);
   const task=await api('/recheck',{...args,token:check.token,approved:true});
   await window.spvTodoBridge.sync();dialog.close();await loadTodo();show(true);await openRequest(task)
 },'solid');ok.disabled=true;confirm.onchange=()=>ok.disabled=!confirm.checked;
 area.append(label,row(btn('返回列表',()=>openTodo()),ok))
}
async function openTodo(single){
 const seq=++drawSeq,data=await loadTodo();if(seq!==drawSeq)return;
 const valid=data.rows.filter(x=>x.state==='pending');
 if(typeof single==='string'){selectedTodo.clear();if(valid.some(x=>x.c.comment_id===single))selectedTodo.add(single)}
 const area=modal('待办批注',false);area.classList.add('todo-work');
 const filters=row(),stats=small(''),warning=risk(''),list=el('div','todo-list'),q=el('input','todo-search');
 warning.id='ra-todo-warning';warning.hidden=true;warning.dataset.version=JSON.stringify([pendingVersion,data.done,data.rows.map(x=>[x.c.comment_id,x.state])]);
 q.type='search';q.placeholder='搜索批注、章节或摘录';q.setAttribute('aria-label','搜索批注');
 let mode=valid.length||!data.rows.length?'pending':'review';
 const scope=select(Object.entries(scopeNames),chosenScope,'发送上下文');scope.onchange=()=>chosenScope=scope.value;
 const extra=field('可选，补充本批次的证据规则或改写要求');extra.rows=2;extra.value=extraTodo;extra.oninput=()=>extraTodo=extra.value;
 const selected=el('strong'),all=btn('全选当前列表',()=>{for(const x of shown()){selectedTodo.add(x.c.comment_id)}paint()}),
 clear=btn('清空选择',()=>{selectedTodo.clear();paint()});
 const send=btn('分配智能体',()=>next(false),'solid'),manual=btn('交给当前对话',()=>next(true));
 const refresh=btn('刷新',()=>openTodo());
 const actions=row(selected,manual,send);actions.classList.add('todo-actions');
 function shown(){
   const word=q.value.trim().toLowerCase();
   return data.rows.filter(x=>x.state===mode&&[x.c.body,x.c.quote,x.c.intent,headingFor(x.c),x.c.comment_id].join(' ').toLowerCase().includes(word))
 }
 function counts(){
   selected.textContent='已选 '+selectedTodo.size+' 条';send.disabled=manual.disabled=!selectedTodo.size;clear.disabled=!selectedTodo.size;
   all.disabled=mode!=='pending'||!shown().length;stats.textContent='已执行 '+data.done+'　旧版已排除 '+data.inactive+'　收件箱版本 '+data.revision
 }
 async function next(manualMode){
   if(!selectedTodo.size)return;
   ensureReady(data);
   const d={ids:[...selectedTodo],revision:data.revision,content:data.content,scope:scope.value,extra:extra.value.trim()};
   const plan=await api('/plan',d);
   d.token=plan.token;
   if(manualMode){const root=modal('交给当前对话',false);
     root.append(small('以下内容只在本地建立独立请求。请复制指令到有权限的本机对话，不会自动发给模型。'),previewCards(plan),row(btn('返回',()=>openTodo()),btn('建立请求并显示指令',async()=>{
        const result=await api('/dispatch',{...d,manual:true});
        selectedTodo.clear();extraTodo='';
        const note=modal('复制批注任务'),v=field('本机智能体指令',0);
        v.rows=7;v.readOnly=true;v.value='请用 $scientific-project-viewer-plus 逐条处理以下看板请求 '+result.ids.join('、')+'。用 Review.cmd ai show ID 读取选文、批注与要求，按 scope 仅参考对应范围的当前主稿。分别用 submit 提交两个独立方案与理由，标有 note_only 的仅分析。不要代为采纳、写主稿或账本。';
        note.append(v,row(btn('复制指令',()=>copy(v.value),'solid'),btn('查看首条请求',()=>viewTask(result.ids[0]))))
     },'solid')));return
   }
   await setup(null,null,batchSetup(plan,d))
 }
 function paint(){
   filters.replaceChildren();
   for(const [id,label] of [['pending','待处理 '+valid.length],['review','需复核 '+(data.rows.length-valid.length)]]){
     const b=btn(label,()=>{mode=id;paint()},mode===id?'todo-current':'');b.setAttribute('aria-pressed',String(mode===id));filters.append(b)
   }
   list.replaceChildren();const visible=shown();
   if(!visible.length)list.append(p(q.value?'没有匹配的批注。':mode==='review'?'暂无需要复核的意见。':'暂无已保存的待办。写完批注后点击「保存批注」。','ra-note'));
   for(const x of visible){
     const c=x.c,id=c.comment_id,task=x.task;
     const line=el('section','todo-one'),check=el('input'),label=el('label','todo-pick'),dots=row();
     check.type='checkbox';check.checked=selectedTodo.has(id);check.disabled=mode!=='pending';
     check.setAttribute('aria-label','选择批注 '+id);
     check.onchange=()=>{if(check.checked)selectedTodo.add(id);else selectedTodo.delete(id);counts()};
     label.append(check,el('strong','',headingFor(c)),small(c.intent||''));
     if(mode==='review')label.append(el('span','todo-review',reviewReasons[x.reason]||'待核对'));
     if(task)label.append(el('span','todo-state',task.job?'生成中':task.error?'需重试':task.status==='kept'?'保留原文':task.count?task.count+' 份建议':'等待建议'));
     const desc=el('div','todo-comment',c.body);
     const note=el('div','todo-note');
     if(c.target_type==='range')note.textContent='跨段摘录 · '+(c.quote||'请核对首尾原段');
     else if(c.points?.length)c.points.forEach((pt,i)=>note.append(p((i+1)+'. '+(pt.quote||pt.section_heading||'关联位置'))));
     else if(c.quote)note.append(readingText(c.quote,'ra-prose'));
     if(mode==='pending'){
       (c.points?.length?c.points:[c]).forEach((pt,i)=>dots.append(btn(c.points?.length?'定位 '+(i+1):c.target_type==='figure'?'定位图件':'定位原文',()=>{
          ensureReady(data);dialog.close();show(false);
          if(!window.spvTodoBridge.locate(id,i))tip('原文已变，请刷新并核对。')
       })))
     }
     if(task){
       dots.append(btn('查看建议',()=>viewTask(task.id)));
       if(mode==='review'&&x.reason==='content_changed'&&task.batch&&!task.note_only&&task.status==='open'&&!task.job)dots.append(btn('核对原段',()=>inspectAgain(x,data)))
     }
     line.append(label,desc);if(note.textContent)line.append(note);
     if(task?.error)line.append(risk(task.error));
     if(dots.childElementCount)line.append(dots);list.append(line)
   }
   counts()
 }
 q.oninput=paint;
 const tools=row(filters,q,refresh);tools.classList.add('todo-toolbar');
 const sub=row(all,clear,stats);
 const contextLine=row(title('上下文'),scope,small('默认按段，跨章核对时再用全文。发送前可逐条预览。'));
 contextLine.classList.add('todo-context');
 area.append(tools,sub,warning,list,contextLine,extra,actions);paint()
}
async function viewTask(id){
 const t=await api('?id='+encodeURIComponent(id));dialog.close();show(true);await openRequest(t)
}
function previewCards(plan){
 const wrap=el('div','todo-preview');
 plan.items.forEach((item,i)=>{
   const details=el('details'),summary=el('summary','',(i+1)+' · '+(item.note?(item.reason.includes('首尾')?'含首尾完整段落 · 仅分析':'仅分析'):'可预览采纳')+' · '+item.data.批注.slice(0,70));
   details.append(summary);
   if(item.reason)details.append(small(item.reason));
   for(const [key,value] of Object.entries(item.data)){
      if(!value)continue;
      details.append(el('strong','',key),el('pre','todo-material',value))
   }
   wrap.append(details)
 });return wrap
}
function batchSetup(plan,d){
 const live=el('input'),streamCaption=el('label');live.type='checkbox';live.checked=true;streamCaption.append(live,'实时预览 · 不兼容时取消勾选');
 const group=el('div','todo-route'),consent=el('input'),label=el('label'),total=el('strong'),routeValues=d.ids.map(()=>-1);
 const submit=btn('确认并并行分析',async()=>{
    if(!consent.checked||!available)return;
    const response=await api('/dispatch',{...d,profiles:readProfiles(),stream:live.checked,routes:routeValues,approved:true});
    selectedTodo.clear();extraTodo='';refreshTodo();await viewTask(response.ids[0]);tip('已提交 '+response.ids.length+' 条。可在待办中逐条查看进度。')
 },'solid');
 let readProfiles,available=0;
 consent.type='checkbox';label.append(consent,'允许将预览内容发送给所选模型');
 function reset(){
    consent.checked=false;submit.disabled=true;
    total.textContent='共 '+d.ids.length+' 条批注 · '+routeValues.reduce((n,v)=>n+(v===-1?available:1),0)+' 次模型请求'
 }
 return {
   mount(area,read,save){
      readProfiles=read;
      area.append(title('分配方式'),group,title('本次发送的论文内容 · '+scopeNames[d.scope]),previewCards(plan),
        small('每条批注独立请求。不同智能体并行，各自按顺序处理分配的批注。不会继承其他对话，也不会发送整份项目。'),
        total,streamCaption,label,row(btn('返回待办',()=>openTodo()),btn('只保存模型设置',async()=>{await save();tip('模型设置已保存')}),submit));
      consent.onchange=()=>submit.disabled=!consent.checked||!available
   },
   paint(arr){
      available=arr.length;group.replaceChildren();consent.disabled=!available;
      if(available){
        plan.items.forEach((x,i)=>{
          const labels=[[-1,'全部智能体'],...arr.map((v,k)=>[k,'智能体 '+(k+1)+' · '+v.model])].map(([v,k])=>[String(v),k]);
          if(routeValues[i]>=available)routeValues[i]=-1;
          const s=select(labels,String(routeValues[i]),'批注 '+(i+1)+' 的智能体');
          s.onchange=()=>{routeValues[i]=Number(s.value);reset()};
          group.append(row(el('span','',String(i+1)+' · '+x.data.批注.slice(0,50)),s))
        })
      }
      reset()
   }
 }
}
window.addEventListener('spv-saved-list',refreshTodo);
refreshTodo();setInterval(()=>{if(!document.hidden)refreshTodo()},7000);
