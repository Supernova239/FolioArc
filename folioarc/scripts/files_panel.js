// The existing file rail owns the views. Only one document and one origin are used.
(()=>{
 const host=document.getElementById('fa-files');
 if(!host)return;
 const token=JSON.parse(document.getElementById('workbench-data').textContent).live.csrf_token;
 const archive=document.querySelector('#view-files .fl-page-scroll');
 const rail=document.querySelector('[data-view="files"]');
 const active=()=>host.closest('.fl-view').classList.contains('is-active');
 const root=host.attachShadow({mode:'open'});
 root.innerHTML=/* PANEL_HTML */;
 const group=root.querySelector('#fa-group');
 const msg=root.querySelector('#msg');
 let current='',ready=false;
 const post=async(act,d={})=>{
    const r=await fetch('/api/ai/files',{method:'POST',headers:{'X-SPV-Token':token,'Content-Type':'application/json'},body:JSON.stringify({act,...d})});
    const data=await r.json();if(!r.ok)throw Error(data.error||'文件组不可用');return data;
 };
 async function list(key){
    const options=await post('groups');
    group.replaceChildren(new Option('当前主稿',''),...options.map(o=>new Option(o.name,o.id)));
    if(key&&!options.some(o=>o.id===key))throw Error('文件组与当前项目不一致');
    group.value=key;
 }
 const report=e=>{msg.textContent=e.message;msg.className='err'};
 root.querySelector('#fa-archive').onclick=()=>{archive.hidden=!archive.hidden};
 function mount(){
   const doc=new Proxy(document,{get(d,k){
      if(k==='body'||k==='head')return root;
      if(['getElementById','querySelector','querySelectorAll','addEventListener','removeEventListener'].includes(k))return root[k].bind(root);
      if(k==='hidden')return d.hidden||!active();
      const v=d[k];return typeof v==='function'?v.bind(d):v;
   }});
   const scope=Object.create(null);
   const win=new Proxy(window,{get(w,k){if(k in scope)return scope[k];const v=w[k];return typeof v==='function'?v.bind(w):v},set(w,k,v){scope[k]=v;return true}});
   (function(document,window,getSelection,scrollTo){
     /* PANEL_JS */
     // With no focused shadow control, the browser targets the page or the rail.
     // Keep cursor operations in the visible file group. In-panel events are
     // handled by its editor and must not be dispatched a second time.
     window.addEventListener('keydown',e=>{
       if(!active()||!S||e.defaultPrevented||e.isComposing||e.altKey||
          !(e.ctrlKey||e.metaKey)||e.composedPath().includes(host)||
          e.target?.isContentEditable||e.target?.closest?.('input,select,textarea,[role="textbox"]')||
          root.querySelector('dialog[open]')||host.ownerDocument.querySelector('dialog[open]'))return;
       const key=e.key.toLowerCase();
       const kind=key==='z'?(e.shiftKey?'redo':'undo'):key==='y'&&!e.shiftKey?'redo':null;
       if(kind){e.preventDefault();e.stopImmediatePropagation();historyKey(kind)}
     },true);
     const changeGroup=async key=>{
       if(draft||$('modal').open||Object.values(S?.jobs||{}).some(j=>!j.seconds))throw Error('请先完成当前编辑或任务');
       if(S&&Object.values(await api('jobs')).some(j=>j.seconds===undefined))throw Error('请先完成当前任务');
       const check=await post('state',{group:key});
       loading();current=key;M=!key;lastJob=lastFinished='';K='0';S=check;P=0;O=false;sel=raw=note=null;R=[];
       $('request').value=pendingText.get(current+'|0')||'';$('sel').textContent='尚未选取';$('jobs').replaceChildren();
       await refresh(true);group.value=key;
     };
     const swap=async key=>{
        if(group.disabled)return;
        group.disabled=true;
        const saved=$('request').value;
        pendingText.set(current+'|'+K,saved);

        try{await changeGroup(key)}catch(e){group.value=current;report(e)}finally{group.disabled=false}
     };
     group.onchange=()=>swap(group.value);
     $('fa-choose').onclick=wrap(async()=>{if(draft)return guard();const r=await post('choose');if(r.id){await list(current);await swap(r.id)}});
     $('fa-toggle').onclick=()=>{const aside=root.querySelector('aside');aside.hidden=!aside.hidden;root.querySelector('main').classList.toggle('no-pane',aside.hidden)};
     host.addEventListener('fa-switch',e=>swap(e.detail));
   })(doc,win,()=>root.getSelection?.()||window.getSelection(),()=>host.scrollTop=0);
 }
 async function start(key=''){
   if(!ready){
     ready=true;
     try {await list(key);current=key;mount()}catch(e){
          if(key){await list('');current='';mount();report(e)}
          else{ready=false;report(e)}
     }
   }else{await list(current);if(key&&key!==current)host.dispatchEvent(new CustomEvent('fa-switch',{detail:key}))}
 }
 window.addEventListener('folio-files',()=>start(location.hash.startsWith('#files/') ? location.hash.slice(7) : '').catch(report));
 function route(){
    if(!location.hash.startsWith('#files'))return;
    const key=location.hash.split('/')[1]||'';
    rail.click()
    history.replaceState(null,'',location.pathname+location.search);
 }
 // Keyboard events already handled in the panel never reach the manuscript's undo handler.
 host.addEventListener('keydown',e=>{if(e.defaultPrevented||e.ctrlKey||e.metaKey)e.stopPropagation()});
 addEventListener('hashchange',route);route();
})();
