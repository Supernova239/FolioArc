"""Exercise the Linux launcher and its offline sample inside a disposable display."""
import os
import subprocess
import sys
import tempfile
import tkinter as tk
from PIL import ImageGrab
from pathlib import Path
from unittest.mock import patch

app = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(app / 'folioarc/scripts'))


def widgets(window):
    for child in window.winfo_children():
        yield child
        yield from widgets(child)


with tempfile.TemporaryDirectory() as d:
    os.environ.update(FOLIOARC_HOME=d, BROWSER='/bin/true', CODEX_HOME=str(Path(d) / 'client'))
    os.environ.pop('SPVPLUS_ID', None)
    import launcher

    loop = tk.Tk.mainloop
    errors = []

    def launch(window):
        window.update()
        assert window.title() == 'FolioArc' and window.winfo_viewable()
        screens = Path.cwd() / 'build/screens'
        screens.mkdir(parents=True, exist_ok=True)
        x, y = window.winfo_rootx(), window.winfo_rooty()
        ImageGrab.grab((x, y, x + window.winfo_width(), y + window.winfo_height())).save(screens / 'launcher.png')
        buttons = {c.cget('text'): c for c in widgets(window) if isinstance(c, tk.Button)}
        assert '接入智能体' in buttons
        window.after(100, buttons['体验离线样稿'].invoke)
        window.after(50000, window.destroy)
        loop(window)

    script = str(app / 'FolioArc.sh')
    try:
        with patch.object(tk.Tk, 'mainloop', launch), patch('tkinter.messagebox.showerror', side_effect=lambda *a: errors.append(a)):
            launcher.main()
        assert not errors, errors
        info = subprocess.check_output([script, '--status'], text=True, timeout=20)
        assert 'LIVE_URL=http://127.0.0.1:' in info
        print('PASS Linux Tk launcher, open sample and status')
    finally:
        subprocess.run([script, '--stop'], timeout=20, check=True)
