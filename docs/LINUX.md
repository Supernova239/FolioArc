# 在 Ubuntu 上使用 FolioArc

[中文首页](../README.md) · [English quick start](../README.en.md#linux-quick-start) · [MCP 接入](INTEGRATIONS.md)

## 下载和启动

Ubuntu 20.04、22.04、24.04 的 **x86-64** 电脑共用 [FolioArc-3.3.0-linux-x64.tar.gz](https://github.com/Supernova239/FolioArc/releases/download/v3.3.0/FolioArc-3.3.0-linux-x64.tar.gz)。在本人的可写目录解压。请使用普通用户，保留整个目录结构。

```bash
tar -xzf FolioArc-3.3.0-linux-x64.tar.gz
cd FolioArc-3.3.0
./FolioArc.sh
```

在桌面选择「体验离线样稿」试用，或点「打开文件」选自己的文稿。在没有图形桌面的环境中，同一命令会在本机启动样稿服务，打印回环地址。

![Ubuntu 20.04 上实测的桌面启动器](linux-launcher.png)

首次启动会校验随包提供的 CPython 3.12.16 和 21 个依赖包，在解压目录内创建 `.folioarc-linux/`，后续启动复用该环境。安装无需网络、管理员权限、系统 Python 或虚拟环境管理器。也可先单独运行 `./FolioArc.sh --setup`，确认系统版本、解释器位置和依赖检查结果。

下载时可另存 [SHA256SUMS.txt](https://github.com/Supernova239/FolioArc/releases/download/v3.3.0/SHA256SUMS.txt)，在下载目录执行 `sha256sum -c --ignore-missing SHA256SUMS.txt`，核对 Linux 压缩包一行显示 `OK`。GitHub 自动生成的 Source code 压缩包只包含源码，若从源码使用 `bash FolioArc.sh`，需联网获取运行环境并备好 curl。

## 打开自己的文件

| 操作 | 在解压目录中执行 |
| --- | --- |
| 打开合成稿 | `./FolioArc.sh --demo` |
| 打开一份主稿 | `./FolioArc.sh "/path/to/main.tex"` |
| 同时审阅多份资料 | `./FolioArc.sh ./paper.md ./proof.pdf ./table.csv` |
| 只打印本机地址 | `./FolioArc.sh --no-open ./paper.md` |
| 查看最近绑定项目或停止对应看板 | `./FolioArc.sh --status` 或 `./FolioArc.sh --stop` |

主稿保存会写入源文件。文件组的修改保存在工作副本中，在「查看来源」核对路径，选定版本后再导出。要保留多个项目各自的最近使用记录，可为各组命令设置不同的 `FOLIOARC_HOME`。

读取终端输出的 `LIVE_URL`。打开文件组时使用包含 `#files/` 的完整 `FILES_URL`。浏览器与服务应在同一主机上使用。请保留回环地址，不公开或转发端口。

## 桌面和扩展

- 桌面启动器需要图形会话和 X11 或 XWayland。最小化系统可使用 `--no-open`。交互式审阅使用本机浏览器。中文显示为方框时，可安装 `fonts-noto-cjk`。
- 看板优先使用支持沙箱的 Pandoc。缺少 Pandoc 或版本过旧时，内置转换器会渲染常用公式。遇到无法转换的内容时可核对 TeX 源码。
- PDF 可逐页查看，CSV 可直接核对。安装桌面办公软件后，可在 DOCX 的「Office 副本编辑」中通过 `xdg-open` 启动关联应用。保存并关闭副本，回看板点「取回并核对」，确认后更新文件组的工作稿。复杂域、样式与修订请在原应用复核。
- 需要 OCR、完整 TeX 编译、第三方智能体或联网检索时，按用途准备相应软件、模型或网络权限。

## 向智能体交接

在桌面启动器点「接入智能体」，或运行 `./FolioArc.sh --connect`。勾选客户端，选择项目根目录，点「一键接入 / 切换项目」。核对 MCP 与 Skill 路径后确认。手动配置 stdio MCP 时，运行 `./FolioArc.sh --setup` 后将 `command` 设为安装目录下 `.folioarc-linux/bin/python` 的绝对路径，`args` 见[接入指南](INTEGRATIONS.md)。无桌面会话可为 MCP 进程设置 `FOLIOARC_NO_OPEN=1`。

1. 让智能体调用 `folioarc_open`，传入项目内的相对路径。
2. 在看板核对选文和要求，点「交给原对话」。浏览器禁用剪贴板时，可手动复制选中的交接指令。
3. 候选返回后在看板对照，确认采纳才会写回主稿。用「撤销」或「重做」切换编辑状态。

从看板直接派发时，在「配置本机」中选择已安装和登录的命令行客户端。客户端更新后如果提示程序变动，请重新核对路径。

## 升级与备份

先保存草稿并停止对应看板。将新版解压到新的可写目录，保留原稿和状态目录。默认状态目录为 `~/.local/state/FolioArc/folioarc`。设置 `XDG_STATE_HOME` 时改用其下的 `FolioArc/folioarc`，显式设置 `FOLIOARC_HOME` 时使用其下的 `folioarc`。如需切换 MCP 安装路径，先从旧启动器移除连接，切换后重新登记。

若出现安装文件校验失败，请核对下载摘要并重新解压到新目录。启动器会保留已有的旧环境。仅在需要自行管理解释器时，首次启动前指定 `FOLIOARC_PYTHON=/path/to/python3.12`，该解释器须支持 venv 和相应的桌面组件。

## 如何复核本版

[验证工作流](https://github.com/Supernova239/FolioArc/actions/workflows/verify.yml) 只构建一次，三个 Ubuntu 官方 x86-64 容器分别校验并解压同一个包。每个版本先以非 root 用户在断网、无系统 Python 的容器里试运行，再在配备桌面依赖的容器中用 Xvfb、Chromium 和 LibreOffice 测试合成文档。

| Ubuntu 用户空间 | glibc | 公式环境 | 离线启动 | 审阅流程 |
| --- | --- | --- | --- | --- |
| 20.04.6 LTS | 2.31 | Pandoc 2.5，走内置转换 | 通过 | 通过 |
| 22.04.5 LTS | 2.35 | 未安装 Pandoc | 通过 | 通过 |
| 24.04.5 LTS | 2.39 | Pandoc 3.1.3 | 通过 | 通过 |

- TeX 正文与 MathML、划选批注、刷新后回读。
- stdio MCP 六个工具、交接取消和重复提交、写入前确认、撤销重做及重启后恢复。
- DOCX、PDF、CSV 和 Markdown 同页切换、版本对照、恢复整版与原文件核对。
- LibreOffice 无界面读写 DOCX 后取回副本，预览并确认导入。
- 两个本地测试进程按 Codex 和 Antigravity 的接口格式并行返回流式内容，验证候选保存，不使用真实模型账号。

下图左侧是初始版本，右侧是手动编辑后的草稿。

![Ubuntu 上的文件组版本对照](linux-compare.png)

复现命令见[开发说明](https://github.com/Supernova239/FolioArc/blob/v3.3.0/CONTRIBUTING.md)。
