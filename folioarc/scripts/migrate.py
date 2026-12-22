"""Copy a stopped FolioLab profile. Never modify the old installation or manuscript."""
import argparse, hashlib, json, os, re, shutil, sqlite3, tempfile, zlib
from contextlib import closing
from pathlib import Path
from settings import SPACE, require, save, validate, digest

def check_db(p):
    with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as db:
        require(db.execute('pragma integrity_check').fetchone()==('ok',),'数据库校验失败')
        tables={v[0] for v in db.execute("select name from sqlite_master where type='table'")}
        if 'pending' in tables:require(not db.execute('select 1 from pending').fetchone(),'有未完成的原稿写入，请先恢复旧版')
        if 'versions' not in tables:return
        require(not db.execute("select 1 from meta where k='pending'").fetchone(),'存在未完成的版本保存')
        ids=set()
        for idx,data in db.execute("select id,data from versions order by id"):
            row=json.loads(data)
            require(not row.get('parent') or row['parent'] in ids,'版本父节点缺失')
            ids.add(idx)
            for h in row['files'].values():
                require(re.fullmatch('[a-f0-9]{64}',h),'存档编号异常')
                obj=p.parent/'objects'/h
                b=obj.read_bytes() if obj.exists() else zlib.decompress(obj.with_suffix('.z').read_bytes())
                require(digest(b)==h,'历史对象校验失败')
        if ids:
            cursor=json.loads(db.execute("select data from meta where k='cursor'").fetchone()[0])
            require(cursor['version'] in ids and all(v in ids for v in cursor.get('redo',[])),'历史指针失效')

def remap_copies(dbfile,source,target):
    # Only the private copy directory changes. External manuscript paths keep their identity.
    from timeline import dump
    with closing(sqlite3.connect(dbfile)) as db,db:
        row=db.execute("select data from meta where k='files'").fetchone()
        if not row:return
        paths=[Path(x) for x in json.loads(row[0])]
        copies=source/'copies'
        new=[target/'copies'/p.relative_to(copies) if p.is_relative_to(copies) else p for p in paths]
        if paths!=new:
            db.execute("update meta set data=? where k='files'",(dump(list(map(str,new))),))

def migrate(src,dst=SPACE):
    src=Path(src).resolve(strict=True)
    dst=Path(dst).resolve()
    require(not src.is_relative_to(dst) and not dst.is_relative_to(src),'请分开新旧目录')
    require((src/'projects').is_dir() or (src/'desks').is_dir() or (src/'md_sessions').is_dir(),'请选择旧版状态目录')
    dst.parent.mkdir(parents=True,exist_ok=True)
    report={'copied':0,'same':0,'draft_files':0,'databases':0,'conflicts':[],'browser':'仅浏览器内、未同步至旧看板的草稿需从旧窗口补导'}
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        temp=Path(tmp)
        groups=[]
        for folder in ('projects','md_sessions','desks'):
            if not (src/folder).exists():continue
            for item in (src/folder).iterdir():
                if not item.is_dir():continue
                require(item.resolve()==item,'不复制链接')
                groups.append(item.relative_to(src))
        for group in groups:
            source=src/group
            files={}
            for p in source.rglob('*'):
                require(p.resolve()==p,'不复制重定向目录')
                if not p.is_file():continue
                if p.name=='live.json':
                    state=json.loads(p.read_bytes())
                    if 'closed' not in state:
                        from platform_io import process_alive
                        require(not process_alive(state.get('pid')),'请先在旧版保存并停止对应的看板')
                    continue
                if p.name in ('stop.request','running','url','server.log') or p.name.endswith(('.lock','-shm')):continue
                if p.name.endswith(('-wal','-journal')):
                    require(not p.stat().st_size,'请先关闭旧版数据库')
                    continue
                rel=p.relative_to(src)
                dest=temp/rel
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(p,dest)
                files[rel]=digest(dest.read_bytes())
                if p.name.endswith('.drafts.json'):report['draft_files']+=1
            for rel,h in files.items():
                require(h==digest((src/rel).read_bytes()),'旧版正在写入，已取消')
                if rel.name=='binding.json':
                    require(h[:24]==rel.parent.name,'旧版项目 ID 异常')
                    validate(json.loads((temp/rel).read_bytes()))
                if rel.suffix in ('.sqlite','.sqlite3'):
                    check_db(temp/rel)
                    if rel.name=='history.sqlite' and group.parts[0]=='desks':
                        remap_copies(temp/rel,source,dst/group)
                        check_db(temp/rel)
                        files[rel]=digest((temp/rel).read_bytes())
                    report['databases']+=1
            target=dst/group
            if target.exists():
                if all((dst/p).is_file() and digest((dst/p).read_bytes())==h for p,h in files.items()):report['same']+=1
                else:report['conflicts'].append(group.as_posix())
            elif files:
                target.parent.mkdir(parents=True,exist_ok=True)
                (temp/group).rename(target)
                report['copied']+=1
        if not (dst/'active').exists() and (src/'active').exists():
            key=(src/'active').read_text().strip()
            if re.fullmatch('[0-9a-f]{24}',key) and (dst/'projects'/key/'binding.json').exists() and 'projects/'+key not in report['conflicts']:
                save(dst/'active',key.encode())
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',nargs='?')
    args=parser.parse_args()
    if not args.source:
        from tkinter import Tk,filedialog,messagebox
        root=Tk();root.withdraw()
        args.source=filedialog.askdirectory(title='选择已停止的 FolioLab 状态目录',initialdir=str(Path(os.getenv('LOCALAPPDATA',''))/'SPVPlus'))
        if args.source:
            try:
                r=migrate(args.source)
                messagebox.showinfo('FolioArc',f"导入 {r['copied']} 组，已有 {r['same']} 组，跳过冲突 {len(r['conflicts'])} 组。\n{r['browser']}")
            except Exception as exc:messagebox.showerror('迁移未完成',str(exc))
    else:print(json.dumps(migrate(args.source),ensure_ascii=False))
