// Inside the workbench closure. Capture rendered offsets before the menu takes focus.
window.spvSelection = {
  points(range) {
    const ms=currentMs();
    if (!ms || ms.is_readonly || state.view!=='review') return [];
    const result=[], secs=new Map(ms.sections.map(s=>[s.id,s]));
    for(const n of document.querySelectorAll('#paper-stream .ra-reading,#paper-stream .ra-tex')) {
      if (!range.intersectsNode(n) || n.closest('.compare-col--before,.para-body--del')) continue;
      const w=n.closest('.para-wrap'), s=secs.get(w?.dataset.secId);
      const para=s?.paragraphs.find(p=>p.idx===Number(w.dataset.paraIdx));
      if(!para || para.kind==='delete' || para.target_idx==null || n.querySelector('.sci-table')) continue;
      const fragment=document.createRange();fragment.selectNodeContents(n);
      if(n.contains(range.startContainer))fragment.setStart(range.startContainer,range.startOffset);
      if(n.contains(range.endContainer))fragment.setEnd(range.endContainer,range.endOffset);
      const text=fragment.toString(),quote=text.trim();
      if (!quote) continue;
      const pre=document.createRange();pre.selectNodeContents(n);pre.setEnd(fragment.startContainer,fragment.startOffset);
      const a=pre.toString().length+text.indexOf(quote),b=a+quote.length,full=n.textContent;
      if(full.slice(a,b)!==quote)continue;
      const pt=makeTarget(ms,s,'paragraph',para);
      Object.assign(pt,{quote,char_start:a,char_end:b,prefix:full.slice(Math.max(0,a-24),a),suffix:full.slice(b,b+24)});
      result.push(pt);
    }
    return result;
  },
  open(points,link) {
    const ms=currentMs();
    if (!points.length || state.view!=='review' || ms?.is_readonly ||
        points.some(p=>p.file!==ms?.curr_rel || p.content_hash!==ms.content_hash)) {
      alert('选区版本已变化，请在当前正文重新选择。');return;
    }
    pendingSel=null;
    const first=points[0];
    if(link) {
      const d=state.draftTarget;
      if(state.savingDraft){alert('正在保存上一条批注，请稍后重试。');return}
      if(d && ['paragraph','linked'].includes(d.target_type)) {
        if(d.file!==first.file || staleAnchor(d,ms)){alert('请回到同一份稿件继续关联。');return}
        const all=d.points?d.points.slice():[{...d}];
        const key=p=>JSON.stringify([p.section_id,p.para_index,p.char_start||0,p.char_end||0]);
        const keys=new Set(all.map(key));
        for(const p of points)if(!keys.has(key(p))){all.push(p);keys.add(key(p))}
        if(all.length===(d.points?.length||1)){alert('已关联这些选句。');return}
        d.points=all;d.target_type='linked';rememberReview();renderInspector();
        document.getElementById('cmt-input')?.focus({preventScroll:true});
      }else if(points.length===1)linkPoint(first);
      else beginScope({...first,target_type:'linked',points});
    }else if(points.length===1)beginScope(first);
    else beginScope({...first,target_type:'range',points:[first,points.at(-1)],quote:points.map(p=>p.quote).join('\n\n'),char_start:0,char_end:0,prefix:'',suffix:''});
  }
};
