/* Local text editing. The journal stores changes, not full documents or keystrokes. */
window.folioSteps=function(el,changed){
 let rootKey='',undo=[],redo=[],prior='',before=null,last=0,ime=null,key='',timer,base='',lost=false
 const selection=()=>[el.selectionStart,el.selectionEnd,el.selectionDirection]
 function apply(v,p,a,b){
  if(v.slice(p,p+a.length)!==a)throw Error('文本已变化，请先核对草稿')
  return v.slice(0,p)+b+v.slice(p+a.length)
 }
 function cache(){
  clearTimeout(timer)
  if(!key)return
  try{
   if(undo.length||redo.length)sessionStorage.setItem(key,JSON.stringify({base,undo,redo,sel:selection()}))
   else sessionStorage.removeItem(key)
  }catch{lost=true}
 }
 function notify(){
  clearTimeout(timer);timer=setTimeout(cache,180);changed()
 }
 function start(id,signature,restore=true){
  clearTimeout(timer);undo=[];redo=[];prior=el.value;last=0;ime=before=null;lost=false
  rootKey='fl27:'+id+':';key=rootKey+signature;base=signature
  if(restore)try{
   const data=JSON.parse(sessionStorage.getItem(key))
   if(data&&data.base===base){
    let v=prior;for(const op of data.undo)v=apply(v,op.p,op.a,op.b)
    undo=data.undo;redo=data.redo;el.value=prior=v;el.setSelectionRange(...data.sel)
   }
  }catch{}
  changed()
 }
 function record(type,sel){
  const a=prior,b=el.value
  if(a===b)return
  let p=0,l=a.length,r=b.length
  const bound=sel?Math.min(sel[0],el.selectionStart):Math.min(l,r)
  while(p<bound&&a[p]===b[p])p++
  if(p&&/[\uD800-\uDBFF]/.test(a[p-1]))p--
  while(l>p&&r>p&&a[l-1]===b[r-1]){l--;r--}
  if(l<a.length&&/[\uDC00-\uDFFF]/.test(a[l])){l++;r++}
  const x=a.slice(p,l),y=b.slice(p,r),now=performance.now()
  const kind=/Paste/.test(type)?'粘贴':/Cut/.test(type)?'剪切':/Drop|Drag/.test(type)?'拖放':/format/.test(type)?'格式':x&&y?'替换':x?'删除':y.includes('\n')?'换行':'输入'
  const op={p,a:x,b:y,kind,type,from:sel||[p,l,'none'],to:selection()},prev=undo.at(-1)
  const merge=prev&&last&&now-last<850&&prev.type===type&&prev.kind===kind&&prev.to[0]===op.from[0]&&op.from[0]===op.from[1]
  if(merge&&kind==='输入'&&type==='insertText'&&p===prev.p+prev.b.length){
   prev.b+=y;prev.to=op.to
  }else if(merge&&kind==='删除'&&type==='deleteContentBackward'&&l===prev.p){
   prev.p=p;prev.a=x+prev.a;prev.to=op.to
  }else if(merge&&kind==='删除'&&type==='deleteContentForward'&&p===prev.p){
   prev.a+=x;prev.to=op.to
  }else undo.push(op)
  prior=b;redo=[];last=now;notify()
 }
 function move(k){
  const back=k==='undo',src=back?undo:redo,op=src.at(-1)
  if(!op)return false
  if(ime||el.readOnly)return true
  const t=el.scrollTop,x=el.scrollLeft
  prior=el.value=apply(el.value,op.p,back?op.b:op.a,back?op.a:op.b)
  el.focus({preventScroll:true});el.setSelectionRange(...(back?op.from:op.to))
  el.scrollTop=t;el.scrollLeft=x
  src.pop();(back?redo:undo).push(op);last=0;before=null;notify();return true
 }
 el.addEventListener('compositionstart',()=>{ime=selection();last=0})
 el.addEventListener('compositionend',()=>{const sel=ime;ime=null;record('ime',sel);before=null})
 el.addEventListener('beforeinput',e=>{
  if(e.inputType==='historyUndo'||e.inputType==='historyRedo'){
   e.preventDefault();el.dispatchEvent(new CustomEvent('folio-move',{detail:e.inputType==='historyUndo'?'undo':'redo'}));return
  }
  before=selection()
 })
 el.addEventListener('input',e=>{if(!ime){record(e.inputType||'insert',before);before=null}})
 el.addEventListener('pointerdown',()=>last=0)
 el.addEventListener('keydown',e=>{if(/^(Arrow|Home|End|Page)/.test(e.key))last=0})
 window.addEventListener('pagehide',cache)
 return {start,move,peek:k=>(k==='undo'?undo:redo).at(-1)?.kind,
  ops:()=>{if(ime)throw Error('请先完成输入法选字');record('insert',null);return undo.map(o=>[o.p,o.a,o.b,o.kind])},
  flush:cache,clear(){undo=[];redo=[];cache();key='';before=null;last=0},
  saved(sig){try{sessionStorage.removeItem(key)}catch{}undo=[];last=0;before=null;prior=el.value;key=rootKey+sig;base=sig;cache()},
  get lost(){return lost},get composing(){return !!ime}}
}
