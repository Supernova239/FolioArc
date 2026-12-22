async function plotUI(){
 if(!latest())throw Error('请切回当前版本')
 const field=(s,type='text')=>{let n=text('input');n.type=type;n.value=s;return n}
 let box=text('div'),color=field('#166a70','color'),e=curr().e,out=text('div')
 async function preview(act,config,source=K){
  out.replaceChildren(text('small','正在生成预览…'))
  let v=await api(act,{config:{...config,color:color.value},source})
  let img=new Image();img.src=v.img
  out.replaceChildren(img,card(v.path),card(JSON.stringify(v.recipe,null,2)))
  if(v.option){S=await api('state');lists();out.append(btn('与当前图件比较',async()=>{closeD();await compare(v.option)},'main'))}
 }
 let fields=Object.entries(S.files).filter(([k,p])=>['csv','tsv','xlsx'].includes(p.e))
 if(fields.length){
  let src=text('select'),x=text('select'),y=text('select'),err=text('select'),group=text('select'),kind=text('select'),sample=card(''),xlabel=field(''),ylabel=field(''),title=field(''),mm=field(150,'number')
  fill(src,fields.map(([k,p])=>[k,p.name]),K);fill(kind,[['line','折线'],['bar','柱形'],['point','散点']],'line')
  async function load(){let d=await api('chart-data',{k:src.value}),rows=d.fields.map((s,i)=>[String(i),s]);fill(x,rows,'0');fill(y,rows,'1')
  for(let f of [err,group])fill(f,[['-1','不使用'],...rows],'-1');sample.textContent=d.count+' 行数据 · XLSX 默认首表\n'+d.head.map(x=>x.join('  ')).join('\n')}
  src.onchange=wrap(load);await load();box.append(line('数据源',src,kind),sample,line('横轴',x,'纵轴',y,'误差列',err,'分组',group),line('横轴标题',xlabel,'纵轴标题',ylabel),line('图题',title,'宽度 mm',mm),btn('重绘并导出 SVG、PDF、PNG 及脚本',()=>preview('chart-draw',{kind:kind.value,x:+x.value,y:+y.value,err:+err.value,group:+group.value,mm:+mm.value,xlabel:xlabel.value,ylabel:ylabel.value,title:title.value},src.value),'main'))
 }
 if(e==='svg'){
  let objs=await api('chart-svg'),sel=text('select'),label=field(''),attr=text('select')
  fill(sel,objs.map(o=>[o.idx,o.kind+' · '+o.idx+' · '+o.label]),'');fill(attr,[['stroke','轮廓'],['fill','填色 / 文字']],'stroke')
  box.append(text('h3','矢量对象'),line(sel,attr,'新文字',label),btn('预览对象修改',()=>preview('chart-edit',{idx:+sel.value,text:label.value,attr:attr.value})))
 }else if(['png','jpeg','jpg'].includes(e)){
  let a=field('20,20,220,140')
  box.append(text('h3','标注原始像素区域'),line('左、上、右、下',a),btn('生成标注副本',()=>preview('chart-region',{box:a.value.split(',').map(Number)})))
 }
 dialog('科研图表 · '+curr().name,line('主色',color),box,out)
}
async function visual(o){
 let a=await api('compare',{a:o.base,b:o.id});let grid=text('div','','two')
 for(let [key,label] of [['a','修改前'],['b','修改后']]){let n=text('div',label),im=new Image();im.src=a.rows.find(r=>r[key]?.img)[key].img;n.append(im);grid.append(n)}
 dialog(o.title,grid,card(JSON.stringify(o.recipe,null,2)),o.base===S.version?btn('确认采纳并生成图件版本',async()=>{await api('chart-adopt',{id:o.id,confirm:true});closeD();await refresh(true)},'main'):text('p','基准已变化，保留为历史候选'))
}
