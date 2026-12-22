"""Local Windows file and child-process ownership primitives."""
from ctypes import WinDLL, Structure, POINTER, byref, sizeof, c_size_t, c_int64, WinError
from ctypes.wintypes import DWORD, HANDLE, BOOL, LPCWSTR, LPVOID
import os,sys,subprocess,msvcrt,threading
from pathlib import Path
k=WinDLL('kernel32',use_last_error=True)
def bind(name,r,*a):
    f=getattr(k,name);f.argtypes=list(a);f.restype=r;return f
open_file=bind('CreateFileW',HANDLE,LPCWSTR,DWORD,DWORD,LPVOID,DWORD,DWORD,HANDLE)
close=bind('CloseHandle',BOOL,HANDLE)
def locked_update(p,old,new):
    # Deny both other writes and renames until the validation and flush complete.
    h=open_file(str(p),0xc0000000,0,None,3,0x00200000,None)
    if h==HANDLE(-1).value:raise ValueError('源文件正被使用或不可写，请关闭写入程序后重试')
    try:fd=msvcrt.open_osfhandle(h,os.O_BINARY|os.O_RDWR)
    except Exception:close(h);raise
    with os.fdopen(fd,'r+b',buffering=0) as f:
        if f.read()!=old:raise ValueError('另一处刚保存了主稿，已取消写入')
        def write(b):
            f.seek(0)
            if f.write(b)!=len(b):raise IOError('保存不完整')
            f.truncate();os.fsync(f.fileno());f.seek(0)
            if f.read()!=b:raise IOError('写后检查失败')
        try:write(new)
        except Exception:
            write(old)
            raise

class Basic(Structure):
    _fields_=[('per_process',c_int64),('per_job',c_int64),('flags',DWORD),('min',c_size_t),
              ('max',c_size_t),('active',DWORD),('affinity',c_size_t),('priority',DWORD),('scheduling',DWORD)]
class Limits(Structure):
    _fields_=[('basic',Basic),('io',c_int64*6),('memory',c_size_t*4)]
create=bind('CreateJobObjectW',HANDLE,LPVOID,LPCWSTR)
assign=bind('AssignProcessToJobObject',BOOL,HANDLE,HANDLE)
limits=bind('SetInformationJobObject',BOOL,HANDLE,DWORD,LPVOID,DWORD)
terminate=bind('TerminateJobObject',BOOL,HANDLE,DWORD)
_lock=threading.RLock()
_live={}
_stopping=False
def shutdown():
    global _stopping
    with _lock:
        _stopping=True
        processes=list(_live.values())
        for job in _live:terminate(job,1)
    for p in processes:
        try:p.wait(timeout=3)
        except subprocess.TimeoutExpired:pass
def process_alive(pid):
    if not isinstance(pid,int) or pid<=0:return False
    h=bind('OpenProcess',HANDLE,DWORD,BOOL,DWORD)(0x1000,False,pid)
    if not h:return False
    try:
        code=DWORD()
        ok=bind('GetExitCodeProcess',BOOL,HANDLE,POINTER(DWORD))(h,byref(code))
        return bool(ok and code.value==259)
    finally:
        close(h)

def _escape_vbs(s):
    return str(s).replace('"','""')

def _spawn_via_schtasks(args,cwd,log_path):
    """Run detached outside any restricted parent Job Object via current-user one-shot task."""
    import tempfile,uuid
    task_name='SPVPlus_Detached_'+uuid.uuid4().hex[:10]
    cmd_line=subprocess.list2cmdline([str(x) for x in args])
    log_s=str(log_path) if log_path else ''
    vbs_dir=Path(tempfile.gettempdir())
    vbs=vbs_dir/(task_name+'.vbs')
    runner_cmd=f'cmd.exe /c cd /d "{cwd}" && {cmd_line}'+(f' >> "{log_s}" 2>&1' if log_s else '')
    vbs.write_text('Set sh = CreateObject("WScript.Shell")\r\n'
                   f'sh.Run "{_escape_vbs(runner_cmd)}", 0, False\r\n',encoding='utf-16')
    try:
        subprocess.run(['schtasks','/create','/tn',task_name,'/tr',f'wscript.exe //B //Nologo "{vbs}"',
                        '/sc','ONCE','/st','00:00','/f'],
                       stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                       creationflags=subprocess.CREATE_NO_WINDOW,timeout=15,check=True)
        subprocess.run(['schtasks','/run','/tn',task_name],
                       stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                       creationflags=subprocess.CREATE_NO_WINDOW,timeout=15,check=True)
    finally:
        def _cleanup():
            import time
            time.sleep(4)
            subprocess.run(['schtasks','/delete','/tn',task_name,'/f'],
                           stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW,timeout=10)
            try:vbs.unlink(missing_ok=True)
            except OSError:pass
        threading.Thread(target=_cleanup,daemon=True).start()
    return None

def spawn_detached(args,cwd,log_path=None):
    """Spawn a windowless process completely detached from the caller's console/Job Object."""
    DETACHED=0x00000008
    NEW_GROUP=0x00000200
    BREAKAWAY=0x01000000
    NO_WINDOW=0x08000000
    cmd=[str(x) for x in args]
    cwd_s=str(cwd)
    out_f=Path(log_path).open('ab') if log_path else None
    try:
        try:
            return subprocess.Popen(
                cmd,cwd=cwd_s,stdin=subprocess.DEVNULL,
                stdout=out_f or subprocess.DEVNULL,stderr=out_f or subprocess.DEVNULL,
                creationflags=DETACHED|NEW_GROUP|BREAKAWAY|NO_WINDOW,close_fds=True)
        except OSError:
            return _spawn_via_schtasks(cmd,cwd_s,log_path)
    finally:
        if out_f:out_f.close()

local_task=threading.local()
def isolated(args,cwd,source,timeout):
    # The gate blocks on the first input byte until assigned to our private job.
    gate="import sys,subprocess; data=sys.stdin.buffer.read(); sys.exit(subprocess.run(sys.argv[1:],input=data).returncode if data else 1)"
    job=create(None,None)
    if not job:raise WinError()
    p=None
    try:
        info=Limits();info.basic.flags=0x2000
        if not limits(job,9,byref(info),sizeof(info)):raise WinError()
        with _lock:
            if _stopping:raise ValueError('服务即将关闭')
            p=subprocess.Popen([sys.executable,'-B','-X','utf8','-c',gate,*args],cwd=cwd,
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
            if not assign(job,HANDLE(int(p._handle))):
                e=WinError();p.kill();p.communicate();raise e
            _live[job]=p
        cancel=getattr(local_task,'stop',None)
        finished=threading.Event()
        def watcher():
            while not finished.wait(.1):
                if cancel.is_set():
                    with _lock:
                        if _live.get(job) is p:terminate(job,1)
                    return
        if cancel:threading.Thread(target=watcher,daemon=True).start()
        try:
            listener=getattr(local_task,'listener',None)
            if not listener:out,err=p.communicate(input=source,timeout=timeout)
            else:
                values=[[],[]]
                def pump(i,f):
                    for row in iter(f.readline,b''):
                        values[i].append(row)
                        if i==0:
                            try:listener(row)
                            except Exception:pass
                readers=[threading.Thread(target=pump,args=(i,f),daemon=True) for i,f in enumerate((p.stdout,p.stderr))]
                for r in readers:r.start()
                try:
                    p.stdin.write(source);p.stdin.close()
                    p.wait(timeout=timeout)
                except BaseException:
                    terminate(job,1);p.wait(timeout=5);raise
                finally:
                    for r in readers:r.join(2)
                out,err=map(b''.join,values)
            if cancel and cancel.is_set():raise ValueError('已停止')
        except subprocess.TimeoutExpired:
            terminate(job,1);p.wait(timeout=5);raise
        finally:finished.set()
        return subprocess.CompletedProcess(args,p.returncode,out,err)
    finally:
        with _lock:_live.pop(job,None);close(job)
