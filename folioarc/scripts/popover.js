// Shared renderer for references, diagrams and tables. Never render arbitrary bibliography HTML.
function spvTable(s,rich){
 const make=t=>document.createElement(t),d=make('div');d.style.overflowX='auto'
 let lines=s.trim().split(/\r?\n/);if(!lines.every(x=>/^\s*\|.*\|\s*$/.test(x))){let a=make('pre');a.textContent=s;return a}
 let t=make('table');t.style.cssText='border-collapse:collapse;width:100%;margin:10px 0;font-size:15px'
 for(let [i,line] of lines.entries()){
 let cells=line.trim().slice(1,-1).split(/(?<!\\)\|/);if(cells.every(a=>/^\s*:?-+:?\s*$/.test(a)))continue
 let tr=make('tr');for(let c of cells){let td=make(i?'td':'th');td.style.cssText='white-space:pre-wrap;text-align:left;padding:5px 12px;border-bottom:1px solid #ccdcdc;'+(i?'':'background:#e9f4f3');if(rich)rich(td,c.trim());else td.textContent=c.trim();tr.append(td)}t.append(tr)}
 d.append(t);return d
}
function installReferences({api,meta,jump,classic=false}) {
 const el=(tag,s='')=>{let n=document.createElement(tag);n.textContent=s;return n};
 const pop=el('dialog');pop.id='spv-proof';document.body.append(pop);
 const css=el('style');css.textContent='#spv-proof{font:14px/1.65 var(--fl-font-ui,system-ui);color:var(--fl-ink,#1C1B19);background:var(--fl-surface,#fff);padding:20px 24px;border:1px solid var(--fl-border,#E4E2DC);border-radius:10px;width:min(825px,93vw);max-height:83vh;overflow:auto;overflow-wrap:anywhere;box-shadow:var(--fl-shadow-md,0 10px 30px rgba(0,0,0,.15))}#spv-proof::backdrop{background:var(--fl-backdrop,rgba(0,0,0,.38))}#spv-proof h3{margin:0 0 12px;font-size:17px}#spv-proof button,#spv-proof a{cursor:pointer;background:var(--fl-surface,#fff);border:1px solid var(--fl-border-strong,#CECBC2);border-radius:6px;padding:5px 10px;margin:4px 5px 4px 0;display:inline-block;color:var(--fl-accent,#234E70);font:13px var(--fl-font-ui,system-ui);text-decoration:none}#spv-proof button:hover,#spv-proof a:hover{border-color:var(--fl-accent,#234E70);background:var(--fl-accent-soft,#EBF1F6)}#spv-proof section{border-top:1px solid var(--fl-border,#E4E2DC);padding:13px 0;margin:8px 0}#spv-proof pre{font:13px/1.6 var(--fl-font-mono,monospace);background:var(--fl-subtle,#EEEDE8);color:var(--fl-ink,#1C1B19);white-space:pre-wrap;overflow-wrap:anywhere;padding:12px;border-radius:6px}#spv-proof img{display:block;max-width:100%;margin:auto;max-height:66vh;cursor:zoom-in;background:var(--fl-fig-frame,transparent);padding:var(--fl-fig-pad,0);border-radius:6px;filter:var(--fl-fig-filter,none)}#spv-proof img:hover{filter:none}#spv-proof img.zoom{max-width:none;max-height:none;cursor:zoom-out}#spv-proof strong{display:block;color:var(--fl-warn-ink,#7C4808)}.spv-cite{color:var(--fl-accent,#234E70);text-decoration:underline;text-underline-offset:3px;cursor:pointer}';document.head.append(css)
 function b(s,fn){let n=el('button',s);n.type='button';n.onclick=async e=>{e.preventDefault();n.disabled=true;try{await fn()}catch(e){pop.append(el('strong',e.message))}finally{n.disabled=false}};return n}
 const link=(s,url)=>{let n=el('a',s);if(/^https:\/\//.test(url)){n.href=url;n.target='_blank';n.rel='noreferrer noopener'}return n}
 let anchor=null,epoch=0;pop.addEventListener('close',()=>{if(!pop.open)epoch++})
 function open(title){let c=b('关闭',()=>pop.close());c.style.float='right';pop.replaceChildren(c,el('h3',title));pop.scrollTop=0;if(!pop.open)pop.showModal()}
 function big(src){let m=new Image();m.src=src;m.onclick=()=>m.classList.toggle('zoom');return m}
 function refs(raw){let out=[];for(let k of raw.replace(/\\cite\w*\{|\}|\[|\]/g,'').split(/[,，]/)){let m=k.match(/^\s*(\d+)\s*[-–]\s*(\d+)\s*$/);if(m&&+m[2]-m[1]<50){for(let i=+m[1];i<=+m[2];i++)out.push(''+i)}else if(k.trim())out.push(k.trim())}return out}
 function returnTo(n){pop.close();n.scrollIntoView({block:'center'});n.animate([{background:'#ffe898'},{background:'transparent'}],1600)}
 function context(n,v){let p=n?.closest('.para,.ra-reading,.para-body,.spv22-extra')||n?.parentElement;if(!p)return '';let rg=document.createRange();rg.selectNodeContents(p);rg.setEndBefore(n);let before=rg.toString(),after=p.textContent.slice(before.length+v.length);return before.split(/[。！？；;\n]|(?<=\.)\s/).pop()+v+after.split(/[。！？；;\n]|\.\s/)[0]}
 function showProof(container,res){
  if(res.flags?.length)container.append(el('p','需复核 · '+res.flags.join(' · ')))
  container.append(el('strong',res.status||res.support||'待核对'))
  if(res.pdfDigest)container.append(el('small','已检索 '+res.checkedBlocks+' 段 · 仅供找证据，需阅读原文判断论断。'))
  if(res.fulltext)container.append(link('打开公开全文 ↗',res.fulltext))
  if(res.Crossref||res.OpenAlex)for(let k of ['Crossref','OpenAlex']){
   let m=res[k];container.append(el('b',k),el('pre',typeof m==='string'?m:[m?.title,m?.match===false?'DOI 不一致':'',m?.retracted?'已撤稿':'',m?.update?.length?'存在更正或更新':'',m?.abstract||'未取得摘要'].filter(Boolean).join('\n')))
   if(m?.open_access?.oa_url?.startsWith('https://'))container.append(link('开放版本 ↗',m.open_access.oa_url))
  }
  for(let m of res.items||[]){if(Array.isArray(m)){container.append(el('pre',m.join(' · ')));continue}
   let node=el('section');node.append(el('b',m.label+' · 检索分 '+Math.round(m.score*100)+'%'),el('strong',m.flags.join(' · ')),el('pre',m.excerpt))
   if(m.pdfPage&&res.pdfDigest){
    let view=el('div');node.append(b('查看原页',async()=>{if(view.childElementCount){view.replaceChildren();return}
     try{let r=await api('open-page',{digest:res.pdfDigest,page:m.pdfPage-1});view.replaceChildren(el('div',r.label),big(r.img))}catch(e){view.textContent=e.message}
    }),view)
   }
   if(classic&&m.k==='paper')node.append(b('查看原页',async()=>{let r=await api('reader-page',{digest:m.digest,page:m.page});node.append(el('div',r.label),big(r.img))}))
   else if(m.k!=null)node.append(b('查看原页',()=>{pop.close();jump(m.k,'',m.page)}));container.append(node)
  }
 }
 if(classic)window.spvRefTools={context,ids:refs,proof:showProof}
 async function popup(v,n){
  let ticket=++epoch;anchor=n;let ctx=context(n,v),ids=refs(v),isFig=/^(?:图|表|Fig(?:ure)?\.?|Table|!\[|\\(?:includegraphics|ref|eqref))/i.test(v)
  if(n?.tagName==='IMG'){open('图件预览');pop.append(big(n.src),b('返回正文',()=>returnTo(n)));return}
  open(isFig?'图表预览 · '+v:'参考文献'+(v?' · '+v:''))
  try{
   const state=await meta(n,v);if(ticket!==epoch||!pop.open)return;const base=state.base||state.version,where={base,k:state.k||'0'}
   if(state.unlinked){
    pop.append(el('strong','此版本没有独立存档的引用映射，请回到对应版本核对。'),b('回到原句',()=>returnTo(n)));return
   }
   if(state.historical){
    pop.append(el('small','只读基线 · 按该版编译记录显示'))
    if(isFig){
     const fig=v.match(/^(?:图|Fig(?:ure)?\.?)\s*(\d+)/i)
     const found=fig&&state.pictures?.filter(f=>new RegExp('^fig(?:ure)?[ _.-]*0*'+fig[1]+'(?!\\d)','i').test(f.name))
     if(found?.length===1)pop.append(big(found[0].src))
     else pop.append(el('strong','请在只读基线核对该图表，未用当前稿替代。'))
     pop.append(b('回到原句',()=>returnTo(n)));return
    }
   }
   if(isFig){
    let number=+(v.match(/\d+/)?.[0]||0),kind=/^(?:表|Table)|\{tab[:_]/i.test(v)?'table':'image',target=v.match(/\]\(([^)]+)\)/)?.[1]||v.match(/\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}/)?.[1]||'',label=v.match(/\\(?:eq)?ref\{([^}]+)\}/)?.[1]||''
    if(classic){
     const type=kind==='table'?'表':'图'
     const nodes=[...document.querySelectorAll(kind==='table'?'#paper-stream table':'#paper-stream .para-wrap img,#paper-stream figure img')].filter(x=>!x.closest('.spv22-extra'))
     const cap=x=>x.closest('.para-wrap,figure')?.querySelector('.ra-caption')
     const resolved=label?state.labels?.[label]:number
     const exact=nodes.filter(x=>{
      let c=cap(x),t=c?.querySelector('b')?.textContent.trim()||x.alt||''
      if(label&&c?.dataset.refLabel)return c.dataset.refLabel===label
      if(target)return x.src?.split('/').pop()===target.split('/').pop()
      let m=t.match(/^(图|表|Figure|Table|Fig\.?)\s*0*(\d+)(?!\d)/i)
      return !!m&&String(resolved)===m[2]&&((type==='表')===/^(表|Table)$/i.test(m[1]))
     })
     const display=x=>{
      let area=el('div'),c=cap(x)
      if(c){let header=c.cloneNode(true);header.querySelectorAll('.spv-cite').forEach(m=>m.replaceWith(document.createTextNode(m.textContent)));area.append(header)}
      if(kind!=='table'){area.append(big(x.src));return area}
      let div=el('div');div.className='spv-table-wrap';let grid=x.cloneNode(true)
      grid.querySelectorAll('[id]').forEach(m=>m.removeAttribute('id'));grid.querySelectorAll('button,.spv-cite').forEach(m=>m.replaceWith(document.createTextNode(m.textContent)))
      div.append(grid);area.append(div)
      let note=x.closest('.para-wrap')?.querySelector('.ra-table-note')
      if(note)area.append(el('small',note.textContent))
      return area
     }
     if(!exact.length&&nodes.length===1&&!cap(nodes[0])) {pop.append(el('small','当前正文仅有这一项，请核对编号。'),display(nodes[0]),b('跳至正文图表',()=>returnTo(nodes[0])));return}
     if(exact.length===1){let x=exact[0];pop.append(display(x),b('跳至正文图表',()=>returnTo(x)),b('回到原句',()=>returnTo(n)));return}
     if(nodes.length){pop.append(el('strong','请按图题或表题确认对应项'));nodes.forEach((x,i)=>pop.append(b('候选 '+(i+1),()=>{pop.append(display(x),b('定位',()=>returnTo(x)))})));return}
    }
    let args={...where,target,number,kind,label};let hits=await api('asset',args)
    if(!hits.length)pop.append(el('strong','未找到已打开的图表。请将相应素材与正文一起打开。'))
    for(let hit of hits){let box=el('section');box.append(el('b',hit.name),el('small',hit.exact?' · 文件对应':' · 请核对编号和来源'))
     function draw(x){if(x.img)box.append(big(x.img));if(x.s)box.append(spvTable(x.s));box.append(b('打开源文件',()=>{pop.close();jump(x.k,x.key||'',0)}),b('回到原句',()=>returnTo(n)))}
     if(hit.img||hit.s)draw(hit);else box.append(b('展开预览',async()=>draw((await api('asset',{...args,select:hit.k})).find(x=>x.k===hit.k))))
     pop.append(box)
    }return
   }
   let lib=state.refs||[]
   if(state.historical){
    lib=Object.entries(state.index||{}).filter(([num,r])=>ids.includes(num)||ids.includes(r.key)).map(([num,r])=>({...r,numbers:[num],keys:[r.key],s:'['+num+'] '+r.text}))
   }else if(classic){
    const lines=[...document.querySelectorAll('.ra-refs li')].map(x=>({s:x.textContent,numbers:[x.textContent.match(/\[(\d+)\]/)?.[1]],doi:x.textContent.match(/10\.\d{4,9}\/[-A-Za-z0-9._;()/+:]+/)?.[0]?.replace(/[.,;]+$/,'')||'',node:x}))
    if(lines.length)lib=lines.map(r=>{let m=state.index?.[r.numbers[0]];return m?{...r,...m,keys:[m.key],doi:m.ambiguous?'':m.doi||r.doi}:r})
   }
   let input=el('textarea');input.value=ctx.trim();input.placeholder='需要核对的完整论断，内容仅留在本机';input.style.cssText='width:100%;min-height:64px;color:black'
   pop.append(el('small','核对原句 · 联网仅查询 DOI 或公开文献链接，论断在本机比较。'),input)
   let matched=0
   for(let [i,r] of lib.entries()){
    let exact=ids.some(id=>r.numbers?.includes(id)||r.keys?.includes(id))
    if(v&&!exact&&!(ids.includes(String(i+1))&&!lib.some(x=>x.numbers?.includes(String(i+1)))))continue
    matched++
    let item=el('section'),proof=el('div');item.append(el('b',r.title||'参考文献 '+(r.key||i+1)),el('pre',r.s))
    if(!exact&&v||r.ambiguous)item.append(el('strong','题录为顺序候选或存在冲突，请先核实引用对应关系'))
    if(classic&&!state.historical&&!r.node&&exact){
      let matches=[...document.querySelectorAll('#paper-stream .para-body')].filter(x=>x.textContent.includes(r.s.trim()))
      if(matches.length===1)r.node=matches[0]
    }
    if(r.node)item.append(b('定位题录',()=>returnTo(r.node)))
    else if(r.k!=null)item.append(b('定位题录',()=>{pop.close();jump(r.k,r.block||'',0)}))
    let seq=0
    let run=async act=>{let id=++seq;proof.replaceChildren(el('small','正在核对…'));try{let res=await api(act,{...where,doi:r.doi,openURL:r.openURL,claim:input.value,key:v,title:r.title});if(id!==seq)return;proof.replaceChildren();showProof(proof,res)}catch(e){if(id===seq)proof.replaceChildren(el('strong',e.message))}}
    input.addEventListener('input',()=>{seq++;proof.replaceChildren()})
    if(!r.doi&&r.openURL&&!r.ambiguous)item.append(b('核对开放全文',()=>run('deep')))
    if(r.doi)item.append(link('DOI ↗','https://doi.org/'+r.doi),b('联网深核',()=>run('deep')),b('查 Zotero',()=>run('zotero')))
    if(classic){
     const check=async pick=>{let file=await api(pick?'reader-attach':'reader-local');if(!file.name&&!pick)file=await api('reader-attach');if(file.name)await run('reader-evidence')}
     if(!r.doi)item.append(el('small','题录未提供 DOI · 可查本地文献 '))
     item.append(b('查本地全文',()=>check(false)),b('选择文献 PDF',()=>check(true)))
    }else item.append(b('查本地全文',()=>run('evidence')))
    item.append(b('复制题录',()=>navigator.clipboard.writeText(r.s)),proof)
    if(n){let points=[...document.querySelectorAll('.ref,.spv-cite')].filter(a=>a.getClientRects().length&&(!classic||((a.closest('[data-edition]')?.dataset.edition||window.spvCurrentEdition)===(n.closest('[data-edition]')?.dataset.edition||window.spvCurrentEdition)))&&!a.closest('#spv-proof,.ra-refs')&&!r.node?.contains(a)&&!(a.closest('[data-i]')?.id==='p'+(classic?-1:R.findIndex(x=>x.b.id===r.block))&&r.k===where.k)&&refs(a.textContent).some(id=>r.numbers?.includes(id)||r.keys?.includes(id)||(!exact&&ids.includes(id))));for(let [i,a] of points.entries())item.append(b('正文 '+(i+1),()=>returnTo(a)))}
    pop.append(item)
    if(!classic&&exact&&!r.ambiguous&&ids.length===1&&v&&ctx.trim()&&Object.values(state.files||{}).some(f=>f.e==='pdf')){
     let auto=el('div');item.insertBefore(auto,proof)
     auto.append(el('small','正在检索已打开的本地 PDF…'))
     let q=input.value
     api('evidence',{...where,doi:r.doi,claim:q,key:v}).then(res=>{
      auto.replaceChildren();if(q!==input.value||!res.items?.length)return
      auto.append(el('small','本地跨文件检索 · 请核对来源是否为该引文'))
      showProof(auto,{...res,items:res.items.slice(0,1)})
     }).catch(()=>auto.replaceChildren())
     input.addEventListener('input',()=>auto.remove(),{once:true})
     item.addEventListener('click',e=>{if(e.target.tagName==='BUTTON'&&!auto.contains(e.target))auto.remove()})
    }
   }
   if(!matched)pop.append(el('strong','未找到对应题录，请随稿打开 BibTeX、RIS 或排版后的参考文献列表。'))
   if(n)pop.append(b('回到原句',()=>returnTo(n)))
  }catch(e){pop.append(el('strong',e.message))}
 }
 return popup
}


// Independent selected-text translation. Only the exact visible preview is submitted.
;(()=>{
 const $=s=>document.querySelector(s)
 const node=(tag,t='')=>{let n=document.createElement(tag);n.textContent=t;return n}
 const init=()=>{
 const paper=$('#paper-stream')||$('#paper'), classic=!!$('#paper-stream')
 if(!paper||$('#fl-tr-pick'))return
 const send=(act,d={})=>classic?window.spvPost22(act,d):api(act,d)
 const pick=node('button','翻译选文');pick.id='fl-tr-pick';pick.type='button';pick.title='只翻译选中的文字'
 let bar=classic?$('#sel-pill'):$('#floating')
 if(!bar)return
 bar.append(pick)
 const modal=node('dialog');modal.id='fl-fragment';document.body.append(modal)
 const style=node('style', '#fl-fragment{color:var(--fl-ink,#132e32);background:var(--fl-surface,#fff);border:1px solid var(--fl-border,#99b4b3);border-radius:14px;width:min(1000px,92vw);max-height:87vh;padding:18px;box-sizing:border-box}#fl-fragment::backdrop{background:#13273166}#fl-fragment header,#fl-fragment footer{display:flex;gap:10px;align-items:center;flex-wrap:wrap;position:static;background:transparent;padding:5px 0;height:auto;color:inherit}#fl-fragment header{justify-content:space-between}#fl-fragment button,#fl-fragment select{padding:7px 11px;border-radius:6px;border:1px solid #859896;max-width:100%;cursor:pointer}#fl-fragment .columns{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin:12px 0}#fl-fragment section{overflow:auto;max-height:50vh;min-width:0;border-top:2px solid #669c95;padding:10px 0}#fl-fragment pre{font:16px/1.75 system-ui;white-space:pre-wrap;overflow-wrap:anywhere;color:inherit}#fl-fragment .accept{background:#135957;color:white}#fl-fragment button:disabled{opacity:.6;cursor:wait}#fl-fragment small{color:inherit;display:block;margin:10px 0}#sel-pill #fl-tr-pick:not([hidden]){display:inline-flex;white-space:nowrap}#sel-pill{max-width:96vw;flex-wrap:wrap}')
 document.head.append(style)
 let quote='',generation=0,job='',clock
 function capture(){
  let sel=getSelection()
  if(!sel?.rangeCount||sel.isCollapsed||!paper.contains(sel.anchorNode)||!paper.contains(sel.focusNode)){quote='';pick.hidden=true;if(!classic)bar.hidden=true;return}
  const range=sel.getRangeAt(0),chunks=window.flPieces(range)
  quote=chunks.map(c=>c.value).join('\n\n')
  if(!classic&&chunks.length)window.flChooseStudio?.(chunks,range)
  pick.hidden=!quote;if(!quote)return
  const r=range.getBoundingClientRect()
  if(classic&&bar.style.display!=='flex'){
   for(let b of bar.querySelectorAll('button:not(#fl-tr-pick)')){if(!b.hidden){b.hidden=true;b.dataset.tempHidden='1'}}
   bar.style.display='flex';bar.style.left=Math.max(6,Math.min(r.left,innerWidth-bar.offsetWidth-8))+'px'
   bar.style.top=Math.max(50,Math.min(r.top-44,innerHeight-48))+'px'
  }
 }
 function restore(){bar.querySelectorAll('[data-temp-hidden]').forEach(b=>{b.hidden=false;delete b.dataset.tempHidden})}
 document.addEventListener('mousedown',e=>{if(e.target===pick){e.preventDefault();e.stopImmediatePropagation();return}
  if(!bar.contains(e.target)){restore();if(classic)bar.style.display='none';else bar.hidden=true}},true)
 document.addEventListener('mouseup',e=>{if(!bar.contains(e.target)&&paper.contains(e.target))capture()})
 document.addEventListener('keyup',e=>{if(e.shiftKey&&e.key.startsWith('Arrow'))capture()})
 paper.addEventListener('contextmenu',e=>{capture();if(quote)e.preventDefault()})
 modal.onclose=()=>{generation++;clearTimeout(clock);if(job)send('stop',{id:job}).catch(()=>{});job=''}
 async function open(text){
  const serial=++generation
  const h=node('header'),close=node('button','关闭'),sub=node('small','仅发送下方选文和已配置的术语表。不会覆盖段落译文或写入原稿。'),grid=node('div'),l=node('section'),r=node('section'),out=node('pre','确认后在此显示译文。'),status=node('small','正在读取本机模型…'),foot=node('footer'),select=node('select'),run=node('button','确认翻译选文'),copy=node('button','复制译文')
  grid.className='columns';select.setAttribute('aria-label','翻译模型');run.className='accept';close.onclick=()=>modal.close();run.disabled=copy.disabled=true
  h.append(node('strong','选文翻译 · '+[...text].length+' 字符'),close);l.append(node('b','原文'),node('pre',text));r.append(node('b','译文'),out);grid.append(l,r);foot.append(select,run,copy);modal.replaceChildren(h,sub,grid,foot,status);modal.showModal()
  const profiles=[]
  try{
   const [cat,ctx]=await Promise.all([send('models'),send('fragment-info')])
   if(serial!==generation)return
   for(const [provider,client] of Object.entries(cat))for(const [model,info] of Object.entries(client.models))for(const effort of Object.keys(info.levels)){
    const opt=node('option',[provider,model,effort].join(' / '));opt.value=profiles.length;select.append(opt);profiles.push({provider,model,effort})}
   if(ctx.terms){let d=node('details');d.append(node('summary','随选文发送的术语表'),node('pre',ctx.terms));sub.after(d)}
   status.textContent=profiles.length?'可切换客户端、模型及推理强度。':'请先在智能体设置中配置本机。'
   run.disabled=!profiles.length
   copy.onclick=async()=>{try{await navigator.clipboard.writeText(out.textContent);status.textContent='译文已复制'}catch{status.textContent='请手动选择译文复制'}}
   run.onclick=async()=>{
    if(run.disabled||serial!==generation)return
    run.disabled=true;select.disabled=true;copy.disabled=true;out.textContent='等待模型返回…';status.textContent='正在翻译，关闭窗口会停止本次任务。'
    const id=crypto.randomUUID(),key=id+'-0'
    let fail=e=>{if(serial!==generation)return;status.textContent=e.message;out.textContent='未取得完整译文';run.disabled=false;select.disabled=false}
    try{
     await send('fragment-start',{id,preview:text,termsPreview:ctx.terms,profiles:[profiles[+select.value]]})
     if(serial!==generation){await send('stop',{id:key});return}
     job=key
     const poll=async()=>{try{
       const a=await send('fragment-result',{id:key});if(serial!==generation)return
       if(a.seconds!=null){job='';if(!a.translation)throw Error(a.status);out.textContent=a.translation;copy.disabled=false;status.textContent='已完成 · '+a.seconds+' 秒 · 请核对术语、公式及数字';select.disabled=false;run.disabled=false;run.textContent='重新翻译';return}
       if(a.draft)out.textContent=a.draft;clock=setTimeout(poll,200)
      }catch(e){fail(e)}}
     poll()
    }catch(e){fail(e)}
   }
  }catch(e){status.textContent=e.message}
 }

 document.addEventListener('click',e=>{if(e.target!==pick)return;e.preventDefault();e.stopImmediatePropagation();const text=quote;if(classic)bar.style.display='none';else bar.hidden=true;restore();getSelection().removeAllRanges();if(text)open(text)},true)
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init()
})();

;
// Group fragments by the actual visible lane instead of collecting adjacent UI.
window.flPieces=function(range){
 const main=!!document.querySelector('#paper-stream'),root=document.querySelector(main?'#paper-stream':'#paper')
 const key=main?'.para-wrap':'.para'
 const selector=main?'.spv22-side,.para-body,.spv22-hidden-source>.spv22-extra:not(.spv22-grid)':'.fl-original,.zh,.para:not(.fl-bilingual)'
 const elem=n=>n.nodeType===1?n:n.parentElement
 const lane=n=>{
  let w=n.closest(key)
  if(!main)return (n.closest('.zh')?'译文':'原文')+' '+(w?.dataset.version||'')
  if(n.classList.contains('spv22-side')){
   if(root.dataset.layout==='bi')return '译文'
   return n.parentElement.classList.contains('para-wrap')||n.previousElementSibling?'对照 B':'对照 A'
  }
  if(n.classList.contains('spv22-extra'))return '修订'
  return root.dataset.layout==='split'?'对照 A':'原文'
 }
 let first=elem(range.startContainer).closest(selector),last=elem(range.endContainer).closest(selector)
 let filter=first&&last&&lane(first)===lane(last)?lane(first):''
 const out=[]
 const pair=main?[...document.querySelectorAll('#spv22-tools select')].map(s=>s.selectedOptions[0]?.text.split(' / ')[0]||''):Array.from(['a','b'],id=>document.getElementById(id)?.selectedOptions[0]?.text||'')
 for(let n of root.querySelectorAll(selector)){
  if(!range.intersectsNode(n)||!n.closest(key)||n.matches('.spv22-hidden-source>.para-body')||n.parentElement.closest('.spv22-side')||n.closest('[hidden]'))continue
  let side=lane(n)
  if(filter&&filter!==side)continue
  let cut=document.createRange();cut.selectNodeContents(n)
  if(n.contains(range.startContainer))cut.setStart(range.startContainer,range.startOffset)
  if(n.contains(range.endContainer))cut.setEnd(range.endContainer,range.endOffset)
  let frag=cut.cloneContents()
  frag.querySelectorAll('script,style,button,.scope-tools,.label,.para-add-btn,annotation,annotation-xml,[hidden],small').forEach(x=>x.remove())
  frag.querySelectorAll('br').forEach(x=>x.replaceWith('\n'))
  frag.querySelectorAll('p,li,div,h1,h2,h3,h4,tr').forEach(x=>x.append('\n'))
  frag.querySelectorAll('td,th').forEach(x=>x.append('\t'))
  const value=frag.textContent.replace(/\n{3,}/g,'\n\n').trim()
  if(!value)continue
  let origin=''
  if(main){
   if(side==='修订')origin='修订 '+pair.join(' → ')
   if(side==='译文')origin='双语 · 译文'
   if(side.startsWith('对照'))origin=side+' · '+pair[side.endsWith('A')?0:1]
  }else if(n.closest('.zh')||n.closest('.two')||!n.closest('[data-i]')||document.querySelector('#marks.on')||n.closest('.para')?.dataset.version!==String(window.flCurrentVersion?.())){
   origin=(n.closest('.zh')?'译文':'选文')+' · '+(n.closest('[data-i]')?pair[1]:pair[0])
  }
  out.push({n,wrap:n.closest(key),value,origin})
 }
 return out
}
