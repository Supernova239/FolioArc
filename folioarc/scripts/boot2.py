"""Portable installer for native formats, isolated from the installation and manuscripts."""
import sys,os,subprocess,venv,importlib.util
from pathlib import Path
try:from settings import SPACE
except ImportError:SPACE=Path(os.environ['LOCALAPPDATA'])/'SPVPlus'/'local'
home=SPACE/('reader-'+str(sys.version_info.major)+'.'+str(sys.version_info.minor))
packages=['lxml>=5,<7','pillow>=10','pypdfium2>=5','pdfminer.six>=20250506','pypdf>=5','latex2mathml==3.81.1','pywin32;sys_platform=="win32"','rapidocr-onnxruntime==1.4.4','matplotlib>=3.8,<4']
libs=home/('Lib/site-packages' if os.name=='nt' else f'lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages')
def enable():
 if libs.exists():
  import site
  site.addsitedir(str(libs))
def main():
 enable()
 flags=sys.argv[1:]
 if '--install' in flags:
  import tkinter as tk
  from tkinter import messagebox
  w=tk.Tk();w.withdraw()
  if not messagebox.askokcancel('文档与 OCR 扩展','将从 PyPI 安装文档和 OCR 扩展及其依赖。预计数百 MB，实际以平台为准。各包按其发行许可使用，需联网。不会安装 Office 或智能体。\n\n'+'\n'.join(packages)):return
  w.destroy()
  venv.EnvBuilder(with_pip=True).create(home)
  subprocess.check_call([str(home/('Scripts/python.exe' if os.name=='nt' else 'bin/python')),'-m','pip','install',*packages])
  print('扩展依赖已安装，请重新打开看板。');return
 if any(not importlib.util.find_spec(x) for x in ['lxml','PIL','pypdfium2','pdfminer','pypdf','latex2mathml','matplotlib']):
  import tkinter as tk
  from tkinter import messagebox
  t=tk.Tk();t.withdraw()
  if messagebox.askyesno('安装文档扩展','要在当前用户目录安装 Office、公式、PDF 和 OCR 依赖吗？需联网。取消后仍可审阅纯文本。'):
   subprocess.check_call([sys.executable,'-B','-X','utf8',__file__,'--install'])
   enable()
  t.destroy()
 import studio
 args=[x for x in flags if x!='--no-open']
 if not args:
  import tkinter as tk
  from tkinter import filedialog
  root=tk.Tk();root.withdraw();args=filedialog.askopenfilenames(title='选择一份或多份文稿、图表及参考资料');root.destroy()
 if args:studio.serve(args,'--no-open' not in flags)
if __name__=='__main__':main()
