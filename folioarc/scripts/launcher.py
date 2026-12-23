"""Small, offline entry point. Opens the unified web hub or directly launches the review board."""
import os
import sys
from pathlib import Path
from settings import SPACE


def open_files(files, auto=True):
    paths = [Path(p).resolve(strict=True) for p in files]
    if len(paths) == 1 and paths[0].suffix.lower() in ('.md', '.tex'):
        import run
        p = paths[0]
        root = p.parent.parent if p.parent.name.lower() in ('latex', 'tex', 'manuscript') else p.parent
        run.setup(['--root', str(root), '--main', p.relative_to(root).as_posix()])
        return run.cmd('official.py', 'open', *(() if auto else ('--no-open',)))
    from filehub import launch
    return launch(paths, auto)


def main():
    args = sys.argv[1:]
    if args in (['--status'], ['--stop']):
        if not (SPACE / 'active').is_file():
            print('尚未打开项目。')
            return 0
        import run
        return run.cmd('official.py', args[0][2:])
    auto = '--no-open' not in args and os.getenv('FOLIOARC_NO_OPEN') != '1'
    print_url = '--print-url' in args
    args = [a for a in args if a not in ('--no-open', '--print-url')]
    if args == ['--connect']:
        import hub
        return hub.serve(initial_tab='connect', auto_open=auto, print_url=print_url)
    if args == ['--hub']:
        import hub
        return hub.serve(initial_tab='start', auto_open=auto, print_url=print_url)
    if args == ['--demo']:
        import run
        sys.argv = ['run.py', 'demo'] + ([] if auto else ['--no-open'])
        return run.main()
    if args:
        return open_files(args, auto)
    if not auto and not print_url:
        sys.exit('请指定文稿路径或 --demo。')
    if sys.platform.startswith('linux') and not os.getenv('DISPLAY') and not print_url:
        sys.exit('未检测到图形桌面。请用 FolioArc.sh --no-open 文件路径 或 --no-open --demo。')
    import hub
    return hub.serve(initial_tab='start', auto_open=auto, print_url=print_url)


if __name__ == '__main__':
    sys.exit(main())
