
// Keep upstream paragraph keys and file identity in both modes.
var raSourceView=false;
function raReading(ms){return !!(ms&&ms.reading_ready&&!ms.is_readonly&&!state.bilingual&&state.mode==='clean'&&!raSourceView)}
function raHeading(ms,sec){return raReading(ms)?(sec.reading_heading||sec.heading).replace(/--/g,'–'):sec.heading}
function raModeBar(ms){
 if(!ms.reading_ready)return '<span class="ra-unresolved">正文暂不可用 · TeX</span>';
 const items=['排版','TeX'].map((label,i)=>{
   const active=Number(raSourceView)===i;
   return '<button type="button" data-ra-mode="'+i+'" aria-pressed="'+active+'" class="'+(active?'is-active':'')+'">'+label+'</button>'
 });
 const pdf=ms.reading_pdf?'<a href="/paper/latest.pdf" class="ra-pdf-link" title="上次编译的单栏 PDF，未编译的改动请在正文查看">PDF 校样 ↗</a>':'';
 return '<span class="seg ra-mode-switch" aria-label="阅读格式">'+items.join('')+'</span>'+pdf+raFocusButton()
}
function raAnchor(){
 const viewport=document.getElementById('reader-scroll');
 const top=viewport.getBoundingClientRect().top+12;
 const elements=[...viewport.querySelectorAll('.para-wrap')];
 const visible=elements.find(n=>n.getBoundingClientRect().bottom>top && n.getBoundingClientRect().height>0);
 if(!visible||viewport.scrollTop<3)return null;
 const rect=visible.getBoundingClientRect();
 return {sec:visible.dataset.secId,idx:visible.dataset.paraIdx,pct:Math.max(0,(top-rect.top)/Math.max(1,rect.height)),gap:Math.max(rect.top-top,0)}
}
function raRestore(anchor){
 const viewport=document.getElementById('reader-scroll');
 if(!anchor){viewport.scrollTop=0;return}
 const node=[...viewport.querySelectorAll('.para-wrap')].find(n=>n.dataset.secId===anchor.sec&&n.dataset.paraIdx===anchor.idx)
    || document.getElementById('block-'+anchor.sec);
 if(node){
   const r=node.getBoundingClientRect();
   viewport.scrollTop+=r.top-viewport.getBoundingClientRect().top-12+anchor.pct*r.height-anchor.gap;
 }
}
document.addEventListener('click',function(e){
 const b=e.target.closest('[data-ra-mode]');if(!b)return;
 e.preventDefault();e.stopImmediatePropagation();
 if(raSourceView===Boolean(+b.dataset.raMode))return;
 const anchor=raAnchor();
 raSourceView=Boolean(+b.dataset.raMode);
 document.getElementById('sel-pill').style.display='none';
 renderReaderBar();renderOutline();renderPaperStream();
 raRestore(anchor);
 document.querySelector('[data-ra-mode="'+Number(raSourceView)+'"]')?.focus({preventScroll:true})
},true);

// A reading-only presentation switch. No change to saved comments or active AI jobs.
function raFocusButton(){
 const on=document.getElementById('view-review').classList.contains('ra-focus-on');
 return '<button type="button" class="ra-focus" aria-pressed="'+on+'" title="隐藏目录和批注栏，按 Esc 返回">'+(on?'退出专注':'专注阅读')+'</button>'
}
function raSetFocus(enabled){
 const a=raAnchor();
 document.getElementById('view-review').classList.toggle('ra-focus-on',enabled);
 const button=document.querySelector('.ra-focus');
 if(button){button.textContent=enabled?'退出专注':'专注阅读';button.setAttribute('aria-pressed',String(enabled))}
 raRestore(a)
}
document.addEventListener('click',e=>{
 if(e.target.closest('.ra-focus')){raSetFocus(!document.getElementById('view-review').classList.contains('ra-focus-on'));return}
 if(document.getElementById('view-review').classList.contains('ra-focus-on')&&
    e.target.closest('#btn-toggle-rail,.para-add-btn,[data-scope],[data-open-fig-cmt],#sel-pill button,#ra-toggle,[data-view]')){
  raSetFocus(false);
  if(e.target.closest('#btn-toggle-rail')&&state.railOpen)e.stopImmediatePropagation()
  if(e.target.closest('#ra-toggle')&&!document.getElementById('ra-panel').hidden)e.stopImmediatePropagation()
 }
},true);
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!document.querySelector('dialog[open]')&&document.getElementById('view-review').classList.contains('ra-focus-on'))raSetFocus(false)
});
// Use only already-rendered, source-matched MathML. Never parse proposal strings as HTML.
function raPrepareReading(){
 const stream=document.getElementById('paper-stream');
 window.raReadingSource=()=>currentMs();
 function indexDocument(){
  for(const im of stream.querySelectorAll('.inline-fig img')){
   im.loading='eager';im.decoding='async';
   const cap=im.closest('.para-wrap')?.querySelector('.ra-caption');
   if(cap)im.setAttribute('aria-label',cap.textContent.slice(0,100));
  }
 }
 indexDocument();
 new MutationObserver(indexDocument).observe(stream,{childList:true});
}
document.addEventListener('DOMContentLoaded',raPrepareReading,{once:true});
