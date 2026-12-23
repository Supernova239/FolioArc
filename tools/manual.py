"""Generate the local, read-only illustrated tour from the maintained Markdown guide."""
from pathlib import Path
from html import escape

root = Path(__file__).resolve().parents[1]
manual = root / 'folioarc' / 'references' / '使用手册.md'
body = []
for line in manual.read_text(encoding='utf8').splitlines():
    if not line or line.startswith('# '):
        continue
    if line.startswith('## '):
        body.append('<h2>' + escape(line[3:]) + '</h2>')
    else:
        body.append('<p>' + escape(line) + '</p>')

html = """<!DOCTYPE html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FolioArc · 离线操作指南</title>
<style>
*,*::before,*::after{box-sizing:border-box}
body{margin:0;background:#F5F4F0;color:#18181B;font:15.5px/1.8 "Inter","PingFang SC","Microsoft YaHei UI","Segoe UI",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
main{max-width:1020px;margin:auto;padding:28px 5vw 84px}
header{display:flex;align-items:center;justify-content:space-between;gap:12px;border-bottom:1px solid #E5E4DF;padding-bottom:14px;margin-bottom:24px}
.brand{display:inline-flex;align-items:center;gap:10px;font-weight:600;font-size:15px;color:#18181B}
.logo{width:28px;height:28px;border-radius:7px;background:#1F4E73;color:#fff;display:inline-grid;place-items:center}
.logo svg{width:16px;height:16px}
.tag{font-size:12.5px;color:#71717A;padding:3px 10px;border-radius:999px;background:#FFFFFF;border:1px solid #E5E4DF}
h1{font-size:clamp(24px,3vw,34px);line-height:1.3;letter-spacing:-0.02em;margin:0 0 18px}
h2{font-size:19px;color:#1F4E73;margin:2.2em 0 0.6em;letter-spacing:-0.01em}
.card{background:#FFFFFF;border:1px solid #E5E4DF;border-radius:12px;padding:18px;box-shadow:0 1px 3px rgba(24,24,27,0.05)}
nav{display:inline-flex;align-items:center;gap:4px;flex-wrap:wrap;padding:3px;border-radius:8px;background:#F0EFEA;border:1px solid #E5E4DF}
button{cursor:pointer;border:0;color:#71717A;background:transparent;padding:6px 13px;border-radius:6px;font:500 13px/1 inherit;transition:all .14s}
button:hover{color:#18181B}
button[aria-pressed=true]{background:#FFFFFF;color:#18181B;font-weight:600;box-shadow:0 1px 2px rgba(24,24,27,0.06)}
#caption{min-height:1.8em;color:#3F3F46;font-size:13.5px;margin:12px 0}
img{display:block;width:100%;height:auto;border:1px solid #E5E4DF;border-radius:8px;background:#FAF9F6}
.meta{font-size:12.5px;color:#71717A;margin:12px 0 0}
section{max-width:760px;margin:32px auto 0}
section p{color:#3F3F46}
a{color:#1F4E73;text-decoration:none}a:hover{text-decoration:underline}
</style>
<main>
<header><span class="brand"><span class="logo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3V4z"/><path d="M9 9h6M9 13h4"/></svg></span>FolioArc</span><span class="tag">离线操作指南</span></header>
<h1>从选中一句话，到回看每一次修改</h1>
<div class="card">
<nav aria-label="四步演示"></nav>
<p id="caption" aria-live="polite"></p>
<img alt="合成稿实测截图" width="1440" height="868" src="../../docs/tex-first.png">
<p class="meta">截图均来自内置合成样稿，离线指南不连接模型，也不写入文稿。<a href="../../docs/INTEGRATIONS.md">智能体接入</a> · <a href="../../docs/LINUX.md">Linux 指南</a></p>
</div>
<section>""" + '\n'.join(body) + """</section></main>
<script>
const steps=[
  ['01 打开主稿','tex-first','启动 FolioArc 打开离线样稿，或运行 ./FolioArc.sh --demo。正文、目录与工作栏同页呈现。'],
  ['02 划选与批注','select','划选原句后点击选区批注或 AI 分析，清晰核对原文与授权发送范围。'],
  ['03 对照修订','compare','在文件视图或对照模式中并行比较两版差异，AI 候选同样预览确认后再写入。'],
  ['04 撤销与历史','history','随时撤销、重做或回溯分支，按需固定里程碑版本并支持恢复整版。']
];
const nav=document.querySelector('nav'),img=document.querySelector('img');
steps.forEach(([name,file,text],i)=>{
  const b=document.createElement('button');b.textContent=name;nav.append(b);
  b.onclick=()=>{
    for(const n of nav.children)n.setAttribute('aria-pressed',String(b===n));
    img.src='../../docs/'+file+'.png';img.alt=name;
    document.getElementById('caption').textContent=text;
  };
  if(!i)b.click();
});
</script></html>"""
manual.with_suffix('.html').write_text(html + '\n', encoding='utf8')
