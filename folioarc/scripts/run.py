"""SPV Plus | Windows local launcher."""
from version import VERSION
import sys,os,shutil,subprocess,hashlib,json,argparse,re
from pathlib import Path
from settings import HERE,PRIVATE,SPACE,APP,bind,load,require,save,path_for
def pandoc():
    p=shutil.which('pandoc') or str(Path.home()/'AppData/Local/Pandoc/pandoc.exe')
    return p if Path(p).is_file() else ''
def show():
    print('工具',APP,VERSION,'\nPython',sys.version.split()[0],'\nPandoc',pandoc() or '缺失，数学公式将显示源文','\n本地状态',SPACE)
    if (SPACE/'active').exists():
        c,r,p=load()
        print('当前主稿',r/c['main'],'\n本项目状态',p)
        for k in ('fig','pdf','aux','bbl'):
            print(k,c[k] if c[k] and (r/c[k]).exists() else '未配置或尚未生成')
        if c['main'].lower().endswith('.tex'):
            import providers
            print('本地已发现的模型目录', {k:len(v['models']) for k,v in providers.catalog().items()})
def setup(args):
    ap=argparse.ArgumentParser()
    for k in ('root','main','fig','base','pdf','aux','bbl'):ap.add_argument('--'+k)
    a=ap.parse_args(args)
    if not a.root:
        from tkinter import Tk,filedialog
        w=Tk();w.withdraw()
        if PRIVATE:
            f=filedialog.askdirectory(title='选择项目根目录，内含 latex、FIGURES 及规则文件')
            if not f:return False
            a.root=f
        else:
            f=filedialog.askopenfilename(title='选择主文件。跨目录工程请用 bind --root 和 --main',filetypes=[('Manuscript','*.tex *.md *.docx')])
            if not f:return False
            f=Path(f)
            a.root=f.parent.parent if f.parent.name.lower() in ('latex','tex','manuscript') else f.parent
            a.main=f.relative_to(a.root).as_posix()
        w.destroy()
    root=Path(a.root).resolve(strict=True)
    main=path_for(root,a.main or ('latex/main.tex' if PRIVATE else 'main.tex'),must=True)
    figure=a.fig or ('FIGURES' if PRIVATE else next((n for n in ('FIGURES','figures','figs','images') if (root/n).is_dir()),''))
    fig=path_for(root,figure,folder=True,must=bool(figure))
    c=dict(root=str(root),main=main,fig=fig,base=str(Path(a.base).resolve(strict=True)) if a.base else '')
    for k in ['aux','bbl','pdf']:
        val=getattr(a,k)
        if not val:
            default=Path(main).with_suffix('.'+k)

            val=default
        c[k]=path_for(root,val)
    return bind(c)
def cmd(script,*args):
    return subprocess.call([sys.executable,'-I','-B','-X','utf8','-c','import runpy,sys;sys.path.insert(0,sys.argv.pop(1));sys.argv.pop(0);runpy.run_path(sys.argv[0],run_name="__main__")',str(HERE),str(HERE/script),*args],cwd=HERE)
def main():
    op,*args=sys.argv[1:] or ['open']
    if op=='studio':return cmd('boot2.py',*args)
    if op=='mcp':return cmd('bridge.py',*args)
    if op=='migrate':return cmd('migrate.py',*args)
    if op=='doctor':return show()
    if op=='classic':
        return subprocess.call([sys.executable,'-B','-E','-s','-X','utf8',str(HERE/'vendor/scripts/scan_project.py'),*args])
    if op=='bind':setup(args);return
    if op=='demo':
        import uuid
        target=SPACE.parent/'Samples'/(APP+'-'+uuid.uuid4().hex[:10])
        for dest in ('draft','baseline'):shutil.copytree(HERE.parent/'assets'/'example',target/dest)
        setup(['--root',str(target/'draft'),'--base',str(target/'baseline')])
        op='open'
    if op=='register':
        parser=argparse.ArgumentParser()
        for k in __import__('client_setup').NAMES:parser.add_argument('--'+k)
        paths=parser.parse_args(args)
        require(any(vars(paths).values()),'指定客户端参数及可信程序的绝对路径')
        import client_setup
        setup_client=client_setup.Setup()
        choices={}
        for k,v in vars(paths).items():
            if not v:continue
            path,stamp=client_setup.inspect_exe(k,Path(v))
            choices[k]=setup_client.offer(k,path,stamp,client_setup.record(k))['ticket']
        print('已登记',', '.join(setup_client.save(choices)['saved']))
        return
    if op=='open-md':return cmd('md_viewer.py','open',*args)
    if op=='autostart':return cmd('autostart.py',*(args or ['status']))
    if op in ('stop','status') and not (SPACE/'active').exists():return cmd('md_viewer.py','stop-all' if op=='stop' else 'status')
    if op=='open' and not (SPACE/'active').exists():
        if not setup([]):return
    c,root,folder=load()
    if op=='stop':
        r=cmd('official.py','stop')
        cmd('md_viewer.py','stop-all')
        return cmd('board.py','stop') or r
    if op=='status':
        r=cmd('official.py',op)
        cmd('md_viewer.py','status')
        return cmd('status.py') or r
    if op in ('open','share','comments'):return cmd('official.py',op,*args)
    if op=='history':require(c['base'],'请先用 bind --base 指定历史基准')
    if op in ('new','last','history','round-comments'):
        return cmd('board.py','comments' if op=='round-comments' else op,*args)
    if op in ('ai','refresh'):
        require(c['main'].lower().endswith(('.tex','.md')),'增强建议支持 LaTeX 或 Markdown')
        return cmd('suggest.py',*args) if op=='ai' else cmd('providers.py')
    raise ValueError('可选命令 bind / open / open-md / autostart / demo / doctor / comments / new / last / history / status / stop / share / ai / register / refresh')
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:sys.exit('操作未完成。'+str(e))
