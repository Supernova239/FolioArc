// Read only the server-rendered dictionary. Never use candidate strings as markup.
let registry=null, tokenRE=null;
function dictionary(){
 const symbols=window.raReadingSource?.()?.reader_symbols||initial.manuscripts[0].reader_symbols||{};
 if(registry!==symbols){
  registry=symbols;
  const escaped=Object.keys(symbols).sort((a,b)=>b.length-a.length)
    .map(key=>key.replace(/[.*+?^$(){}|[\]\\]/g,'\\$&'));
  tokenRE=escaped.length?new RegExp(escaped.join('|'),'gu'):null;
 }
 return symbols
}
function symbolNode(key,obj){
 if(obj.kind==='text')return document.createTextNode(obj.text);
 const temp=document.createElement('template');
 temp.innerHTML=obj.html; // matching markup was generated from trusted local math by paper_reader
 const node=temp.content.firstElementChild;
 if(!node||temp.content.querySelector('script,iframe,object,svg,img,style'))return document.createTextNode(key);
 node.setAttribute('title',key);
 return node
}
function parseText(src){
 const table=dictionary(),parts=[];
 let cursor=0;
 for(const m of tokenRE?src.matchAll(tokenRE):[]){
  if(cursor<m.index)parts.push({start:cursor,value:src.slice(cursor,m.index)});
  parts.push({start:m.index,value:m[0],symbol:table[m[0]]});cursor=m.index+m[0].length
 }
 if(cursor<src.length)parts.push({start:cursor,value:src.slice(cursor)});
 return parts
}
function readingText(src,cls){
 const out=el('div',cls+' ra-typeset');
 for(const chunk of src.replace(/\r\n/g,'\n').split(/\n[ \t]*\n+/)){
  const part=el('div','ra-prose-block');
  let li=null;
  for(const {symbol,value} of parseText(chunk)){
   if(value==='\\item'){li=el('div','ra-list-entry');part.append(li);continue}
   if(value==='\\end{enumerate}'){li=null;continue}
   (li||part).append(symbol?symbolNode(value,symbol):document.createTextNode(value))
  }
  out.append(part)
 }
 return out
}
function codeDetails(src,label='核对 TeX 原文'){
 if(label==='核对 TeX 原文'&&isMarkdown())label='核对 Markdown 原文';
 const detail=el('details');
 detail.append(el('summary','',label),el('pre','ra-source-copy',src));return detail
}
function lineInfo(t){
 if(t.note_only)return t.file+(isMarkdown()&&!t.batch?' · 可复制建议':' · 仅分析，不写入');
 return t.file+' · 第 '+t.line+(t.last_line&&t.line!==t.last_line?'–'+t.last_line:'')+' 行'
}
// Range.toString() uses text nodes, avoiding the artificial line breaks of Selection.toString().
// Each rendered formula, reference, and macro contributes a single indivisible source interval.
function mapVisible(node,src,range,isTex){
 const compact=s=>s.replace(/\s/gu,'');
 const shown=compact(node.textContent);
 const selectedPart=(container,offset,isEnd)=>{
  if(!node.contains(container))return isEnd?shown.length:0;
  const pre=document.createRange();pre.selectNodeContents(node);pre.setEnd(container,offset);
  return compact(pre.toString()).length
 };
 const left=selectedPart(range.startContainer,range.startOffset,false);
 const right=selectedPart(range.endContainer,range.endOffset,true);
 if(left>=right)return null;
 if(left===0&&right===shown.length)return [0,src.length];
 let stream='',starts=[],ends=[];
 function account(visible,a,b){
  const s=compact(visible);stream+=s;
  for(let i=0;i<s.length;i++){starts.push(a);ends.push(b)}
 }
 for(const {start,value,symbol} of parseText(src)){
  if(!isTex&&value==='\\item')continue; // CSS list markers are absent from DOM ranges.
  if(symbol){account(isTex?value:symbolNode(value,symbol).textContent,start,start+value.length);continue}
  let at=start;for(const ch of value){account(ch,at,at+ch.length);at+=ch.length}
 }
 if(stream!==shown && window.raReadingSource?.()?.reader_mode==='markdown'){
  // Align the full rendered paragraph. Never disambiguate a slice by searching for a substring.
  stream=''; starts=[]; ends=[];
  const math=Array.from(node.querySelectorAll('.math-inline'));
  const tokens=/\$[^$\n]+\$|\*\*[^*\n]+\*\*|\*[^*\s\n][^*\n]*?\*|`[^`\n]+`|\\[*_`\[\]]|^>\s+|[\s\S]/gu;
  let mathAt=0;
  for(const m of src.matchAll(tokens)){
   const raw=m[0],a=m.index,b=a+raw.length;
   if(raw.length>1&&raw.startsWith('$')&&math[mathAt])account(math[mathAt++].textContent,a,b);
   else if(a===0&&raw.startsWith('>')&&raw.length>1)continue;
   else if(raw.length>1&&raw.startsWith('\\'))account(raw.slice(1),a,b);
   else if(raw.length>1&&['*','`'].includes(raw[0])){
     const k=raw.startsWith('**')?2:1;
     account(raw.slice(k,-k),a,b)
   }else account(raw,a,b)
  }
  if(stream===shown){
    if((left>0&&starts[left]===starts[left-1])||(right<shown.length&&ends[right-1]===ends[right]))
      throw Error('选择包含部分行内格式或公式。完整选取该标记可获得可采纳候选。');
    return [left===0?0:starts[left],right===shown.length?src.length:ends[right-1]]
  }
 }
 if(stream!==shown)throw Error('显示文字和源文件格式有差异。用“整段分析”可核对完整原文。');
 return [left===0?0:starts[left],right===shown.length?src.length:ends[right-1]]
}
function choose(range,whole=null){
 const ms=window.raReadingSource?.();
 if(!ms?.reading_ready)throw Error('正文仍在加载，请稍后重选。');
 const stream=$('paper-stream');
 if(!whole&&(!stream.contains(range.startContainer)||!stream.contains(range.endContainer)))throw Error('请只在论文正文内选取。');
 const blocks=whole?[whole]:Array.from(stream.querySelectorAll('.ra-reading,.ra-tex')).filter(n=>range.intersectsNode(n));
 const texts=[],regions=[];let interrupted=0;
 const sections=new Map(ms.sections.map(s=>[s.id,s]));
 for(const n of blocks){
  const wrap=n.closest('.para-wrap'),sec=wrap.dataset.secId,idx=Number(wrap.dataset.paraIdx);
  const r=sections.get(sec)?.paragraphs[idx]?.reading;
  if(!r||r.kind!=='text'){interrupted++;continue}
  const span=whole?[0,r.tex.length]:mapVisible(n,r.tex,range,n.classList.contains('ra-tex'));
  if(!span)continue;
  const [a,b]=span;
  const chosen=r.tex.slice(a,b);
  if(!chosen.trim())continue;
  regions.push({sec,idx,start:Array.from(r.tex.slice(0,a)).length,end:Array.from(r.tex.slice(0,b)).length});
  texts.push(chosen)
 }
 if(!texts.length||texts.join('').trim().length<(ms.reader_mode==='markdown'?1:2))throw Error('请选取正文中的句子或段落。图表请用专门的批注入口。');
 return {before:texts.join('\n\n'),regions,content:ms.content_hash,interrupted}
}
function markTarget(t){
 if(t.stale||t.status==='applied')return false;
 const ms=window.raReadingSource?.();
 if(!ms||!t.parts?.length||ms.content_hash!==t.content)return false;
 const targets=t.parts.map(x=>document.getElementById('block-'+x.sec)?.querySelector('.para-wrap[data-para-idx="'+x.idx+'"]'));
 if(targets.some(n=>!n))return false;
 targets.forEach(n=>n.classList.add('ra-anchor'));
 targets[0].scrollIntoView({block:'center',behavior:'smooth'});return true
}
let currentDraft=0;
async function startDraft(source){
 if(!source||source.error){tip(source?.error||'请在正文选择一段或连续多段');return}
 const serial=++currentDraft;
 creating=true;show(true);
 const quote=readingText(source.before,'ra-quote');
 const input=field('例如，理顺模型结构和输入输出，保留全部公式、数字与引文。');
 const scope=small('正在核对源文件…');
 const back=btn('返回建议列表',()=>{currentDraft++;creating=false;poll(true)});
 const create=async auto=>{
  if(serial!==currentDraft||sending)return;
  if(!input.value.trim()){input.focus();tip('请先填写修改要求');return}
  sending=true;
  try{
   const t=await api('/create',{...source,request:input.value});
   await openRequest(t);
   if(auto)await setup(null,t);else await copyTask(t)
  }finally{sending=false}
 };
 let sending=false;
 const send=btn('选择模型并分析',()=>create(true),'solid'),share=btn('交给当前对话或其他智能体',()=>create(false));
 send.disabled=share.disabled=true;
 const count=source.regions.length||source.before.split(/\n\n/).length;
 body.replaceChildren(title('已选正文 · '+count+' 段'),scope,quote,codeDetails(source.before),
  ...(count>1||source.interrupted?[small('按原序分析选中文字。跨过的图表、图注、标题和段间空白会留在原位。')]:[]),
  title('修改要求'),input,send,share,small('同一份选文与要求可交给 1 至 3 位智能体。选择平台并确认后才发送。'),back);
 panel.scrollTop=0;getSelection().removeAllRanges();input.focus();
 try{
  if(source.analysis_only)throw Error(source.notice||'未建立可写定位');
  const anchor=await api('/resolve',source);
  if(serial!==currentDraft)return;
  source.base=anchor.base;scope.textContent=lineInfo(anchor)+' · 已核对';
  send.disabled=share.disabled=false
 }catch(e){
  if(serial!==currentDraft)return;
  scope.classList.add('ra-risk');
  if(/已变化|已变更|不同版本|已更新|当前可审阅/.test(e.message)){
    scope.textContent=e.message+' 请复制要求，重新选取当前稿。';
    send.replaceWith(btn('复制修改要求',()=>copy(input.value)));share.remove();return
  }
  source.analysis_only=true;
  scope.textContent=isMarkdown()?'可直接提交，复制结果后回到「编辑」粘贴。':'仅分析，不可写入。'+e.message;
  if(!isMarkdown()){send.textContent='选择模型 · 仅分析';share.textContent='交给当前对话 · 仅分析'}
  send.disabled=share.disabled=false
 }
}
function installParagraphActions(){
 const stream=$('paper-stream');
 function attach(){
  for(const n of stream.querySelectorAll('.ra-part-text')){
   const wrap=n.closest('.para-wrap');if(!wrap||wrap.querySelector('.ra-whole'))continue;
   const b=btn('整段分析',()=>startDraft(choose(null,n)),'ra-whole');
   b.setAttribute('aria-label','整段分析');let group=wrap.querySelector(':scope > .scope-tools')
   if(!group){group=document.createElement('div');group.className='scope-tools';wrap.append(group)}
   b.className='btn-ghost btn-xs ra-whole';group.append(b)
  }
 }
 attach();new MutationObserver(attach).observe(stream,{childList:true})
}
document.addEventListener('DOMContentLoaded',installParagraphActions,{once:true});
