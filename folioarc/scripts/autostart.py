"""Manage optional Windows login autostart (Startup folder .vbs, zero admin needed)."""
from __future__ import annotations
import os, sys, argparse
from pathlib import Path

HOME = Path(__file__).resolve().parent
STARTUP = Path(os.environ.get('APPDATA', '')) / r'Microsoft\Windows\Start Menu\Programs\Startup'
VBS_NAME = os.environ.get('SPV_AUTOSTART_NAME', 'FolioArc-Review.vbs')
TARGET_PY = os.environ.get('SPV_ENTRY_SCRIPT', str(HOME / 'run.py'))
TARGET_ARGS = os.environ.get('SPV_ENTRY_ARGS', 'open --no-open')


def vbs_path() -> Path:
    if os.name!="nt":raise ValueError("开机启动仅适用于 Windows")
    return STARTUP / VBS_NAME


def _esc(s: str) -> str:
    return s.replace('"', '""')


def build_vbs(python_exe: str | None = None, entry_script: str | None = None, entry_args: str | None = None) -> str:
    py = python_exe or sys.executable
    script = entry_script or TARGET_PY
    args = entry_args if entry_args is not None else TARGET_ARGS
    cmd = f'"{py}" -B -X utf8 "{script}" {args}'.strip()
    return (
        'Option Explicit\r\n'
        'Dim sh\r\n'
        'Set sh = CreateObject("WScript.Shell")\r\n'
        f'sh.CurrentDirectory = "{_esc(str(Path(script).resolve().parent))}"\r\n'
        f'sh.Run "{_esc(cmd)}", 0, False\r\n'
    )


def status() -> dict:
    if os.name!="nt":return {"enabled":False,"supported":False}
    p = vbs_path()
    return {'enabled': p.is_file(), 'path': str(p), 'target': TARGET_PY}


def enable() -> dict:
    STARTUP.mkdir(parents=True, exist_ok=True)
    p = vbs_path()
    p.write_text(build_vbs(), encoding='utf-16')
    return status()


def disable() -> dict:
    p = vbs_path()
    if p.exists():
        p.unlink()
    return status()


def toggle() -> dict:
    return disable() if status()['enabled'] else enable()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='审阅看板开机自启开关（用户启动目录 VBS，无需管理员）')
    ap.add_argument('action', choices=['status', 'enable', 'disable', 'toggle'], nargs='?', default='status')
    args = ap.parse_args(argv)
    res = {'status': status, 'enable': enable, 'disable': disable, 'toggle': toggle}[args.action]()
    state = '已开启' if res['enabled'] else '已关闭'
    print(f'开机自启：{state}')
    print(f'启动项路径：{res["path"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
