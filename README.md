# FolioArc

在一张本地看板上阅读论文、关联批注、比较不同智能体的改写。每次采纳都由作者确认，改完可以撤销、重做或回到历史版本。

[**下载 Windows x64 版**](https://github.com/Supernova239/FolioArc/releases/download/v3.3.0/FolioArc-3.3.0-windows-x64.zip) · [**下载 Linux x64 版**](https://github.com/Supernova239/FolioArc/releases/download/v3.3.0/FolioArc-3.3.0-linux-x64.tar.gz) · [快速接入 MCP](docs/INTEGRATIONS.md)　·　[中文手册](folioarc/references/使用手册.md)　·　[English](README.en.md)

[第一次使用](#第一次使用) · [系统架构](#系统架构) · [从对话调用](#从对话调用) · [多文件审阅](#在同一页处理多种文件) · [项目目录](#项目目录) · [从源码运行](#从源码运行)

![FolioArc 的左右对照视图。左边是原稿，右边是手动修订版，侧栏可提交批注。](docs/compare.png)

## 第一次使用

| 平台 | 第一次启动 |
| --- | --- |
| Windows x64 | 解压到可写目录，双击 `FolioArc.cmd`。首次启动从包内校验并安装 Python 3.12 与依赖。 |
| Linux x64 | Ubuntu 20.04、22.04、24.04 共用一个离线包。解压后运行 `./FolioArc.sh`，自动配置独立 Python。[安装与无桌面用法](docs/LINUX.md) |

两个 x64 安装包都能断网完成首次安装。请下载上方平台包，保留 `offline/` 文件夹。第三方智能体和模型账号、Office、OCR 扩展及完整 TeX 编译环境按需另备。

1. **打开文稿**　选择一份主稿或多份文件。点「体验离线样稿」可用合成材料练习。
2. **批注选段**　选中一句话或连续多段，选择「选区批注」或「关联选句」。在「待办」中定位原文并按需多选。
3. **比较方案**　点「AI 分析」，选择已配置的智能体，核对要发出的材料。先返回的方案可以先采纳，后来的方案仍可对照。
4. **确认保存**　核对数字、公式和引文后确认写入。按 Ctrl+Z 撤销，Ctrl+Y 重做。点「存为版本」记录里程碑。

| 正文与目录 | 划选、批注与翻译 |
| --- | --- |
| ![合成稿阅读界面](docs/tex-first.png) | ![选中一句后出现的操作菜单](docs/select.png) |
| **改前改后对照** | **历史版本与恢复** |
| ![两版正文](docs/compare.png) | ![按版本查看修改来源](docs/history.png) |

### Linux 快速开始

在 Ubuntu 20.04、22.04 或 24.04 的 x86-64 电脑上，下载 **Linux x64 版**，在可写的下载目录中执行以下命令。

```bash
tar -xzf FolioArc-3.3.0-linux-x64.tar.gz
cd FolioArc-3.3.0
./FolioArc.sh
```

首次启动从包内校验并安装 Python 3.12 与依赖，无需 sudo、联网或修改系统 Python。桌面环境打开启动器，点击「体验离线样稿」开始。无桌面环境会输出本机样稿地址。也可以用 `./FolioArc.sh "/path/to/main.tex"` 直接打开文稿。

[查看 Linux 验证范围](docs/LINUX.md#如何复核本版) · [下载校验文件](https://github.com/Supernova239/FolioArc/releases/download/v3.3.0/SHA256SUMS.txt)

## 系统架构

![主稿与文件组共用本地看板。原对话和本机客户端返回候选，作者确认后更新主稿并记录历史。](docs/architecture.zh.svg)

从中间的看板开始读。向右有两条可选路径，虚线表示返回的候选。**交给原对话**可以接着已有讨论改稿，**直接派发**可以让多个客户端分别给出方案。向下是采纳流程，作者确认后，看板备份原文、写入修改并记录历史。

[放大架构图](docs/architecture.zh.svg) · [查看 MCP 交接时序](docs/INTEGRATIONS.md#交接时序) · [定位源码](#项目目录)

## 从对话调用

在启动器中点 **接入智能体**。FolioArc 会查找 Codex、Antigravity、Claude Code、Cursor 和 Gemini CLI。勾选一个或多个客户端，选择文稿目录，点 **一键接入 / 切换项目**。核对目录、MCP 和 Skill 的位置后确认。首次接入后重启所选客户端，在对话中输入下面这句话。

> 用 FolioArc 的 `folioarc_open` 打开 latex/main.tex。

要把选文交给正在使用的对话，在看板的 AI 改稿请求中点「交给原对话」，将生成的指令粘贴到该对话。在弹窗看读取和提交进度。关闭弹窗后，可在本轮点「继续上次交接」。给多个对话时，每个对话各生成一条指令。结果在同一请求内对照，由作者确认采纳。

**切换项目**　勾选要切换的客户端，选择最近项目或新目录并确认。下次 MCP 调用使用新目录，其他客户端保持原项目。点「连接自检」核对本机 Skill 与六项 MCP 工具。

想在看板里**直接派发给多个模型**，进入智能体设置 →「配置本机」，选择本机已安装且登录的客户端。Codex、Claude Code 和 Antigravity 可生成修改建议。[查看六个 MCP 工具及用法](docs/INTEGRATIONS.md)

## 在同一页处理多种文件

按 **Alt+4** 打开文件栏，添加 Word、PDF、表格、图件和参考资料。按 **Alt+1** 返回正文。

| 材料 | 可执行的操作 |
| --- | --- |
| LaTeX、Markdown | 阅读、修改建议、批注、选文翻译、双语对照、修订与版本比较。Markdown 支持全文编辑。 |
| Word、PDF | DOCX 修订副本、预览和导入。PDF 逐页阅读、文字定位、批注和导出。Linux 可取回 Office 编辑副本，自动生成 Word 校样需要 Windows 桌面 Word。 |
| 表格、图件、文献 | 查看表格内容、比较图件、点开引文定位题录，选择本地文献或发起联网查询。 |

主稿保存会修改对应源文件。新建文件组使用工作副本，可在「查看来源」核对路径，再导出指定版本。模型和联网查询按操作使用外部服务。分享稿件前请检查授权范围。

## 项目目录

- [`FolioArc.cmd`](https://github.com/Supernova239/FolioArc/blob/v3.3.0/FolioArc.cmd) 和 [`FolioArc.sh`](https://github.com/Supernova239/FolioArc/blob/v3.3.0/FolioArc.sh) · Windows 和 Linux 启动入口
- [`folioarc/`](folioarc/) · 应用与智能体技能
  - [`SKILL.md`](folioarc/SKILL.md) 和 [`agents/`](folioarc/agents/) · 技能说明与客户端元数据
  - [`scripts/`](folioarc/scripts/) · 看板界面、本地服务、智能体接入与版本管理
  - [`assets/example/`](folioarc/assets/example/) · 可离线练习的多章节 LaTeX 样稿
  - [`references/`](folioarc/references/) · Markdown 与 HTML 使用手册
- [`docs/`](docs/) · 接入指南、架构图和操作截图
- [`tools/`](https://github.com/Supernova239/FolioArc/tree/v3.3.0/tools) · 运行环境安装、手册生成与发布检查
- [`tests/`](https://github.com/Supernova239/FolioArc/tree/v3.3.0/tests) 和 [`.github/workflows/`](https://github.com/Supernova239/FolioArc/tree/v3.3.0/.github/workflows) · 自动化测试与跨平台验证
- [`licenses/`](licenses/) 和 [第三方声明](THIRD_PARTY_NOTICES.md) · 依赖许可

<details>
<summary>按功能查找源码</summary>

| 想了解的功能 | 从这里开始 |
| --- | --- |
| 打开文稿与启动本地服务 | [launcher.py](folioarc/scripts/launcher.py) → [official.py](folioarc/scripts/official.py) |
| 看板布局与主题 | [folio_workbench.html](folioarc/scripts/folio_workbench.html) · [folio_tokens.css](folioarc/scripts/folio_tokens.css) |
| 添加文件组与管理工作副本 | [files_panel.js](folioarc/scripts/files_panel.js) · [filehub.py](folioarc/scripts/filehub.py) · [studio.py](folioarc/scripts/studio.py) |
| 配置 MCP 与交接选文 | [connect.py](folioarc/scripts/connect.py) · [bridge.py](folioarc/scripts/bridge.py) |
| 从看板调用智能体 | [providers.py](folioarc/scripts/providers.py) · [adapters.py](folioarc/scripts/adapters.py) |
| 预览、采纳与版本恢复 | [proposal_server.py](folioarc/scripts/proposal_server.py) · [revisions.py](folioarc/scripts/revisions.py) · [timeline.py](folioarc/scripts/timeline.py) |

</details>

## 从源码运行

GitHub 自动生成的源码包不含离线运行环境。Linux 源码用户可联网运行 `bash FolioArc.sh`，需要 curl。若使用自行准备的 Python 3.12 和 Tk，在虚拟环境中执行以下命令。

```sh
python -m pip install -r requirements.txt
python -B -X utf8 folioarc/scripts/launcher.py
```

[发布与校验文件](https://github.com/Supernova239/FolioArc/releases/tag/v3.3.0) · [迁移与恢复](folioarc/references/使用手册.md) · [更新日志](CHANGELOG.md) · [参与开发](https://github.com/Supernova239/FolioArc/blob/v3.3.0/CONTRIBUTING.md) · [安全反馈](SECURITY.md) · [MIT](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)
