"""Service locks, file updates and child ownership scoped to this process."""
import os, sys, subprocess, threading, time, tempfile, signal, stat
from pathlib import Path

if os.name == "nt":
    from windows_io import locked_update, isolated, spawn_detached, process_alive, local_task, shutdown
    import msvcrt
    def lock_file(f):
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
else:
    import fcntl
    local_task = threading.local()
    guard = threading.RLock()
    live = set()
    closing = False

    def lock_file(f):
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def process_alive(pid):
        if not isinstance(pid, int) or pid <= 0:
            return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def locked_update(path, old, new):
        path = Path(path)
        with path.open("rb") as f:
            lock_file(f)
            original = os.fstat(f.fileno())
            if f.read() != old:
                raise ValueError("文件已改变，请重新核对")
            fd, name = tempfile.mkstemp(dir=path.parent, prefix=".folio-")
            try:
                with os.fdopen(fd, "wb") as out:
                    os.fchmod(fd, stat.S_IMODE(original.st_mode))
                    out.write(new)
                    out.flush()
                    os.fsync(out.fileno())
                if not os.path.samestat(original, path.lstat()) or path.read_bytes()!=old:
                    raise ValueError("文件已被替换")
                os.replace(name, path)
                dfd = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(dfd)
                finally:
                    os.close(dfd)
            finally:
                Path(name).unlink(missing_ok=True)

    def spawn_detached(args, cwd, log_path=None):
        with open(log_path or os.devnull, "ab") as output:
            return subprocess.Popen(args, cwd=cwd, stdin=subprocess.DEVNULL,
                stdout=output, stderr=output, start_new_session=True)

    def terminate(p):
        with guard:
            if p in live and p.poll() is None:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def shutdown():
        global closing
        with guard:
            closing = True
            for p in tuple(live):
                terminate(p)

    def isolated(args,cwd,source,timeout):
        with guard:
            if closing:
                raise ValueError("服务正在退出")
            p=subprocess.Popen(args,cwd=cwd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE,start_new_session=True)
            live.add(p)
        stop=getattr(local_task, "stop", None)
        listener=getattr(local_task, "listener", None)
        stdout,stderr=[],[]
        end=time.monotonic()+timeout
        overflow=threading.Event()
        def writer():
            try:
                with p.stdin:
                    p.stdin.write(source)
            except (OSError,ValueError):
                pass
        def drain(pipe,buf,notify):
            size=0
            with pipe:
                for line in iter(lambda:pipe.readline(2_000_000),b''):
                    size+=len(line)
                    if size>16_000_000:
                        overflow.set()
                        continue
                    buf.append(line)
                    if notify:
                        notify(line)
        workers=[threading.Thread(target=fn,args=av,daemon=True) for fn,av in
                 [(writer,()),(drain,(p.stdout,stdout,listener)),(drain,(p.stderr,stderr,None))]]
        try:
            for th in workers: th.start()
            while p.poll() is None:
                if stop and stop.is_set(): raise ValueError("已停止")
                if overflow.is_set(): raise ValueError("客户端输出过大")
                if time.monotonic()>end: raise subprocess.TimeoutExpired(args,timeout)
                time.sleep(.04)
            for th in workers: th.join(timeout=2)
            if overflow.is_set() or any(t.is_alive() for t in workers): raise ValueError("未收到完整回复")
            return subprocess.CompletedProcess(args,p.returncode,b''.join(stdout),b''.join(stderr))
        finally:
            terminate(p)
            p.wait(timeout=5)
            with guard: live.discard(p)
