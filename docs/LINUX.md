# 在 Linux 上使用 FolioArc

[中文首页](../README.md) · [English quick start](../README.en.md#linux-quick-start) · [MCP 接入](INTEGRATIONS.md)

## 选择启动方式

![Ubuntu 24.04 下的桌面启动器](linux-launcher.png)

| 使用场景 | 在解压目录中执行 |
| --- | --- |
| 用桌面启动器选择文稿、设置智能体 | `./FolioArc.sh` |
| 用合成稿练习，保留原样稿 | `./FolioArc.sh --demo` |
| 打开 Markdown 或 LaTeX 主稿 | `./FolioArc.sh "/path/to/main.tex"` |
| 把几份资料作为一个文件组打开 | `./FolioArc.sh ./paper.md ./proof.pdf ./table.csv` |
| 输出本机地址，交给同一主机上的浏览器使用 | `./FolioArc.sh --no-open --demo` |
| 查看最近绑定项目的地址或停止该看板 | `./FolioArc.sh --status` 或 `./FolioArc.sh --stop` |

主稿保存会写入源文件。文件组里的修改保存在工作副本中，在「查看来源」核对路径，选定版本后导出。要保留多份项目独立的最近使用记录，可为每组命令指定各自的 `FOLIOARC_HOME`。

## 首次安装

在 Ubuntu 24.04 x86-64 上准备 Python 3.12 和 venv。桌面选择器用 Tk，TeX 公式渲染用 Pandoc，中文显示建议安装 CJK 字体。浏览器与办公软件按需准备。

```bash
sudo apt install python3.12 python3.12-venv python3-tk pandoc fonts-noto-cjk
tar -xzf FolioArc-3.1.0-linux-x64.tar.gz
cd FolioArc-3.1.0
./FolioArc.sh --demo
```

请在本人可写的目录解压，以普通用户启动。首次运行会联网安装 Python 依赖到解压目录下的 `.folioarc-linux/`。也可以先执行 `./FolioArc.sh --setup` 安装和检查依赖。若 Python 不在搜索路径，用 `FOLIOARC_PYTHON=/path/to/python3.12 ./FolioArc.sh --setup`。使用自动生成的源码 ZIP 时，可用 `bash FolioArc.sh --demo` 启动。

## 没有图形桌面时

使用 `--no-open` 并提供文件路径或 `--demo`，无需启动 Tk。读取终端中的 `LIVE_URL`，打开文件组时使用包含 `#files/` 的完整 `FILES_URL`。两种地址都指向运行 FolioArc 的主机。请在可信、隔离的用户环境使用，保持回环地址，不公开或转发端口。桌面选文件窗口需要图形环境，无桌面时在启动命令中列出文件。

## 向智能体交接

桌面用户在启动器点「接入智能体」，选择项目根目录并检查连接配置。手动配置 stdio MCP 时，运行 `./FolioArc.sh --setup` 后将 `command` 设为安装目录下 `.folioarc-linux/bin/python` 的绝对路径，`args` 按[接入指南](INTEGRATIONS.md)填写。客户端和看板使用同一份本机状态。无桌面会话可为 MCP 进程设置 `FOLIOARC_NO_OPEN=1`。

1. 让智能体调用 `folioarc_open`，传入项目内相对路径。
2. 在看板核对选文和要求，点「交给原对话」。浏览器不允许写剪贴板时，手动复制选中的交接指令。
3. 候选返回后在看板对照，确认采纳才会写回主稿。点击「撤销」或「重做」移动到先前或后续状态。

从看板直接派发时，在「配置本机」中选择自己信任、已安装和登录的命令行客户端。客户端更新后如果提示程序变动，重新核对路径。模型、网络和账号权限由相应客户端提供。

## Office 与 PDF

安装桌面办公软件后，可在 DOCX 的「Office 副本编辑」中创建副本。Linux 使用 `xdg-open` 调用关联应用。编辑保存、关闭副本，再回看板点「取回并核对」，确认后更新文件组的工作稿。复杂域、样式与修订应在原应用复核。Windows 桌面 Word 提供的自动校样和旧格式转换不在 Linux 界面显示。

PDF 可以逐页查看，CSV 可直接核对数据。若样稿里的公式显示为源码，检查 `pandoc --version`，安装 Pandoc 后重启看板。

## 升级与备份

先保存草稿，停止对应看板。把新包解压到独立目录，重新运行 `--setup`，保留原稿和状态目录。默认状态目录为 `~/.local/state/FolioArc/folioarc`。设置 `XDG_STATE_HOME` 时改用其下的 `FolioArc/folioarc`，显式设置 `FOLIOARC_HOME` 时使用其下的 `folioarc`。切换安装路径前从旧启动器移除 MCP 连接，切换后重新登记。

## 如何复核本版

[验证工作流](https://github.com/Supernova239/FolioArc/actions/workflows/verify.yml) 会解压 Linux 发布包，在 Xvfb 中运行 Tk 启动器，在无显示环境中驱动 Chromium。测试只使用临时合成文档。

- TeX 正文与 MathML、划选批注、刷新后回读。
- stdio MCP 六个工具、交接取消和重复提交、写入前确认、撤销重做及重启后恢复。
- DOCX、PDF、CSV 和 Markdown 同页切换、版本对照、恢复整版与原文件核对。
- LibreOffice 无界面转换 DOCX 后取回副本，预览并确认导入。
- 两个本地测试进程按 Codex 和 Antigravity 的接口格式并行返回流式内容。测试覆盖客户端进程与候选保存，不使用真实模型账号。

下图展示同一份文件在修改前后的对照，左侧为初始版本，右侧为手动编辑后的草稿。

![Ubuntu 上的文件组版本对照](linux-compare.png)

复现命令见[开发说明](https://github.com/Supernova239/FolioArc/blob/main/CONTRIBUTING.md)。
