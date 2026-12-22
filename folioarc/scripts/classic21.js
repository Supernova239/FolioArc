(()=>{
 const init=JSON.parse(document.getElementById('workbench-data').textContent)
 const post=async(act,d={})=>{let res=await fetch('/api/ai/studio',{method:'POST',headers:{'Content-Type':'application/json','X-SPV-Token':init.live.csrf_token},body:JSON.stringify({act,...d})}),v=await res.json();if(!res.ok)throw Error(v.error);return v}
 window.spvPost22=post;window.spvReaderFigures=init.figures||[]
 const pop=installReferences({api:post,meta:async(n,v)=>{
  const ms=window.raReadingSource?.()||init.manuscripts[0]
  const edition=n?.closest('[data-edition]')?.dataset.edition
  if(edition==='frozen')return {...window.spvHistorical,historical:true,base:1}
  if(edition&&edition!==window.spvCurrentEdition)return {unlinked:true,base:1}
  if(ms.reader_mode==='markdown'&&!/^(图|表|Fig|Table)/i.test(v||''))return post('state')
  return {base:1,index:ms.ref_index||{},labels:ms.label_index||{}}
 },jump:()=>{},classic:true})
 const re=/(\[\d+(?:\s*[,，–-]\s*\d+)*\]|(?:Fig(?:ure)?\.?|Table|图|表)\s*\d+|\\(?:cite\w*|ref|eqref)\{[^}]+\})/gi
 function add(){
  const m=document.getElementById('paper-stream');if(!m)return
  for(let p of m.querySelectorAll('.ra-reading,.para-body,.spv22-extra')){
   if(p.closest('.ra-refs'))continue
   let image=p.textContent.trim().match(/^!\[([^\]]*)\]\(([^)]+)\)$/)
   if(image&&!p.querySelector('img')&&!p.nextElementSibling?.classList.contains('spv-illustration')){
    let path=image[2].replace(/^\.\//,'').replace(/\\/g,'/'),available=(init.figures||[]).filter(x=>x.previewable&&x.full_src?.startsWith('/api/asset?'))
    let matches=available.filter(x=>x.rel_path===path)
    if(!matches.length)matches=available.filter(x=>x.name===path.split('/').pop())
    if(matches.length===1){
     let m=new Image();m.src=matches[0].full_src;m.alt=image[1];m.className='spv-illustration';m.style.cssText='display:block;margin:12px auto;max-height:280px;max-width:96%;cursor:zoom-in';p.after(m)
    }
   }
   let w=document.createTreeWalker(p,NodeFilter.SHOW_TEXT),nodes=[],x;while(x=w.nextNode())if(!x.parentElement.closest('math,button,a,.spv-cite,code,pre,textarea,.ra-refs,del')&&x.textContent.search(re)>=0)nodes.push(x)
   for(let node of nodes){let parts=node.textContent.split(re);node.replaceWith(...parts.map((s,i)=>{if(i%2===0)return document.createTextNode(s);let a=document.createElement('span');a.className='spv-cite';a.tabIndex=0;a.setAttribute('role','button');a.textContent=s;return a}))}
  }
 }
 let timer;new MutationObserver(()=>{clearTimeout(timer);timer=setTimeout(add,160)}).observe(document.getElementById('view-review'),{subtree:true,childList:true});add()
 function handle(e){let n=e.target.closest('#paper-stream .spv-cite,#paper-stream img');if(!n||e.type==='click'&&getSelection().toString())return;e.preventDefault();e.stopImmediatePropagation();pop(n.textContent,n)}
 document.addEventListener('click',handle,true);document.addEventListener('keydown',e=>{if(e.key==='Enter')handle(e)},true)
})()
