"""Small, offline native entry point. Delegates to the one review board."""
import os,sys,subprocess,threading
from pathlib import Path
from settings import HERE,SPACE
from version import VERSION

def open_files(files, auto=True):
    paths=[Path(p).resolve(strict=True) for p in files]
    if len(paths)==1 and paths[0].suffix.lower() in ('.md','.tex'):
        import run
        p=paths[0]
        root=p.parent.parent if p.parent.name.lower() in ('latex','tex','manuscript') else p.parent
        run.setup(['--root',str(root),'--main',p.relative_to(root).as_posix()])
        return run.cmd('official.py','open',*(() if auto else ('--no-open',)))
    from filehub import launch
    return launch(paths,auto)

def main():
    args=sys.argv[1:]
    if args==['--connect']:
        import connect
        return connect.main()
    if args in (['--status'],['--stop']):
        if not (SPACE/'active').is_file():
            print('尚未打开项目。')
            return 0
        import run
        return run.cmd('official.py',args[0][2:])
    auto='--no-open' not in args and os.getenv('FOLIOARC_NO_OPEN')!='1'
    args=[a for a in args if a!='--no-open']
    if args==['--demo']:
        import run
        sys.argv=['run.py','demo']+([] if auto else ['--no-open'])
        return run.main()
    if args:return open_files(args,auto)
    if not auto:sys.exit('请指定文稿路径或 --demo。')
    if sys.platform.startswith('linux') and not os.getenv('DISPLAY'):
        sys.exit('未检测到图形桌面。请用 FolioArc.sh --no-open 文件路径 或 --no-open --demo。')
    import tkinter as tk
    from tkinter import filedialog,messagebox
    w=tk.Tk();w.title("FolioArc")
    w.configure(bg='#FAF9F6');w.resizable(False,False)
    box=tk.Frame(w,bg='#FAF9F6',padx=34,pady=26);box.pack()
    tk.Label(box,text="FolioArc",font=('Georgia',22,'bold'),fg='#234E70',bg='#FAF9F6').pack(anchor='w')
    tk.Label(box,text="科研审阅   /   "+VERSION,fg='#63615B',bg='#FAF9F6').pack(anchor='w',pady=(0,18))
    def start(args):
        if args is None:return
        p=subprocess.Popen([sys.executable,'-B','-X','utf8',*args],cwd=HERE,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        def wait():
            out,_=p.communicate()
            def done():
                if p.returncode:messagebox.showerror('未能打开',out.decode('utf8','replace')[-400:])
                elif args[0] not in ('connect.py','migrate.py','boot2.py'):w.destroy()
            w.after(0,done)
        threading.Thread(target=wait,daemon=True).start()
    def choose():
        files=filedialog.askopenfilenames(title='打开一份或多份文档')
        if files:start(['launcher.py',*files])
    def button(name,fn,primary=False):
        tk.Button(box,text=name,command=fn,relief='flat',padx=16,pady=8,width=30,fg='white' if primary else '#234E70',bg='#234E70' if primary else '#EEEDE8').pack(fill='x',pady=3)
    button('打开文件 · 可多选',choose,True)
    if (SPACE/'active').is_file():button('继续上次审阅',lambda:start(['run.py','open']))
    button('体验离线样稿',lambda:start(['run.py','demo']))
    button('接入智能体',lambda:start(['connect.py']))
    button('文档与 OCR 扩展',lambda:start(['boot2.py','--install']))
    button('导入旧版项目',lambda:start(['migrate.py']))
    w.mainloop()

if __name__=='__main__':sys.exit(main())
