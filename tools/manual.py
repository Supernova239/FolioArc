"""Generate the local, read-only illustrated tour from the maintained Markdown guide."""
from pathlib import Path
from html import escape

root=Path(__file__).resolve().parents[1]
manual=root/'folioarc'/'references'/'使用手册.md'
body=[]
for line in manual.read_text(encoding='utf8').splitlines():
    if not line or line.startswith('# '):continue
    if line.startswith('## '):body.append('<h2>'+escape(line[3:])+'</h2>')
    else:body.append('<p>'+escape(line)+'</p>')
html="""<!DOCTYPE html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FolioArc | 离线操作指南</title>
<style>
body{margin:0;background:#faf9f6;color:#1c1b19;font:16px/1.8 system-ui,sans-serif}
main{max-width:1080px;margin:auto;padding:26px 5vw 80px}header,nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header{justify-content:space-between;border-bottom:1px solid #dedcd6;padding-bottom:12px;color:#234e70}
h1{font-size:clamp(26px,3.1vw,42px);line-height:1.3}h2{font-size:22px;color:#234e70;margin-top:2em}
button{cursor:pointer;border:1px solid #b7bfca;color:#234e70;background:transparent;padding:8px 14px;border-radius:7px;font:inherit;font-size:14px}
button[aria-pressed=true]{background:#234e70;color:#fff}#caption{min-height:2em;color:#234e70}
img{width:100%;height:auto;border:1px solid #dedcd6;border-radius:8px;background:white}section{max-width:790px;margin:auto}a{color:#234e70}
</style>
<main><header><strong>FolioArc</strong><span>v3.3.0　 / 　离线操作指南</span></header>
<h1>从选中一句话，到回看每一次修改</h1>
<nav aria-label="四步演示"></nav><p id="caption" aria-live="polite"></p>
<img alt="合成稿实测截图" width="1440" height="868" src="../../docs/tex-first.png">
<p>实测截图采用两份独立合成稿，对照页显示手动修改。离线指南不连接模型，也不写入文稿。<a href="../../docs/INTEGRATIONS.md">智能体接入</a> · <a href="../../docs/LINUX.md">Linux 指南</a></p>
<section>""" + '\n'.join(body) + """</section></main>
<script>
const steps=[['01　打开主稿','tex-first','从启动器打开离线样稿，或在 Linux 上运行 ./FolioArc.sh --demo。正文、目录和批注显示在同一页。'],['02　划选与批注','select','选中原句，点选区批注或 AI 分析。核对原文和发送范围。'],['03　比较两版','compare','左栏打开文件。A 为初稿，B 为手动修改后的稿件。AI 候选也需核对后确认采纳。'],['04　撤销与历史','history','点历史版本查看来源和分支。用撤销或重做返回相邻状态，不会新增大版本。']];
const nav=document.querySelector('nav'),img=document.querySelector('img');
steps.forEach(([name,file,text],i)=>{const b=document.createElement('button');b.textContent=name;nav.append(b);
 b.onclick=()=>{for(const n of nav.children)n.setAttribute('aria-pressed',String(b===n));img.src='../../docs/'+file+'.png';img.alt=name;document.getElementById('caption').textContent=text};if(!i)b.click()})
</script></html>"""
manual.with_suffix('.html').write_text(html+'\n',encoding='utf8')
