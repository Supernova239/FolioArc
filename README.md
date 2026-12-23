<div align="center">

# FolioArc

**本地优先的科研论文审阅与多智能体改稿工作台**

在一张统一看板上阅读论文、划选批注、对照多路 AI 改写与管理版本历史。<br/>
所有修改均由作者预览确认后落盘，随时可撤销、重做或回溯任意分支。

<p>
  <a href="https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-windows-x64.zip"><strong>下载 Windows x64</strong></a>
  &nbsp;·&nbsp;
  <a href="https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-linux-x64.tar.gz"><strong>下载 Linux x64</strong></a>
  &nbsp;·&nbsp;
  <a href="https://www.bilibili.com/video/BV1s2UXzaEoF/"><strong>演示视频（B 站）</strong></a>
  &nbsp;·&nbsp;
  <a href="docs/INTEGRATIONS.md">MCP 接入指南</a>
  &nbsp;·&nbsp;
  <a href="folioarc/references/使用手册.md">使用手册</a>
  &nbsp;·&nbsp;
  <a href="README.en.md">English</a>
</p>

<p>
  <a href="https://www.bilibili.com/video/BV1s2UXzaEoF/"><img alt="Bilibili Demo" src="https://img.shields.io/badge/Bilibili-%E5%AE%9E%E6%9C%BA%E6%BC%94%E7%A4%BA%2001%3A15-FB7299?style=flat-square&logo=bilibili&logoColor=white"></a>
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20x64-1F4E73?style=flat-square">
  <img alt="Offline Ready" src="https://img.shields.io/badge/Install-Offline%20Ready-2E7D52?style=flat-square">
  <img alt="MCP" src="https://img.shields.io/badge/Protocol-MCP%20%2B%20Skill-3F3F46?style=flat-square">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-71717A?style=flat-square">
</p>

</div>

[![FolioArc 75 秒实机演示（点击前往 B 站观看）](docs/demo-video.png)](https://www.bilibili.com/video/BV1s2UXzaEoF/)

<p align="center">
  <sub>点击上方封面观看 <a href="https://www.bilibili.com/video/BV1s2UXzaEoF/">B 站 75 秒实机演示</a>（入口接入 · 划选约束 · 双路并行改写 · Diff 核对写入 · 一键撤销重做） · <a href="docs/hero.png">查看主看板全图</a></sub>
</p>

---

## 核心特性

| 能力 | 说明 |
| --- | --- |
| **本地优先与确认闸门** | 文稿与批注全量留存本机；任何智能体或 MCP 工具仅回传候选，必须经作者预览差异并确认后方写入源文件。 |
| **双轨 AI 协作** | 既可将单轮选文通过限时交接码送回**原对话（MCP）**继续讨论，也可从看板向多个已登录本机客户端**并行派发**并排比选。 |
| **可逆版本树** | 日常编辑支持细粒度 `Ctrl+Z` / `Ctrl+Y` 撤销重做；关键节点「存为版本」固定里程碑，支持分支回溯与整版恢复。 |
| **单页多格式审阅** | `Alt+4` 同页打开 Word（DOCX 修订副本回读）、PDF、表格、图件与文献资料，`Alt+1` 一键返回主稿。 |
| **三套编辑部主题** | 内置白天纸感、护眼暖米、夜晚深炭三档主题；夜间模式保持科研插图原色不反色，公式与三线表高对比渲染。 |

---

## 30 秒快速开始

Windows 与 Linux 平台包均内置独立 Python 3.12 及哈希校验依赖，**可断网完成首次初始化**，不改动系统环境，也无需管理员权限。

| 平台 | 下载与启动 |
| --- | --- |
| **Windows x64** | 下载并解压 [`FolioArc-windows-x64.zip`](https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-windows-x64.zip) 到可写目录，双击 `FolioArc.cmd` 即可打开统一工作台。 |
| **Linux x64** | Ubuntu 20.04 / 22.04 / 24.04 共用离线包 [`FolioArc-linux-x64.tar.gz`](https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-linux-x64.tar.gz)，解压后执行下方命令。[Linux 完整指南](docs/LINUX.md) |

```bash
tar -xzf FolioArc-linux-x64.tar.gz
cd FolioArc
./FolioArc.sh
```

> 无图形桌面环境下运行 `./FolioArc.sh` 会自动启动内置离线样稿并打印本机访问地址；也可以直接传入文稿路径 `./FolioArc.sh "/path/to/main.tex"`。核对包完整性可下载 [`SHA256SUMS.txt`](https://github.com/Supernova239/FolioArc/releases/latest/download/SHA256SUMS.txt)。

### 统一启动台与审阅工作流

| 统一工作台首页 | 一键接入智能体（MCP + Skill） |
| --- | --- |
| ![FolioArc 统一启动台](docs/launcher.png) | ![FolioArc 接入智能体](docs/connect.png) |
| **划选正文与即时批注** | **改前改后左右对照** |
| ![划选批注与操作浮层](docs/select.png) | ![双栏版本对照视图](docs/compare.png) |

1. **打开文稿**：选择主稿或多份资料，或点击「体验离线样稿」快速上手。
2. **划选批注**：选中句子或连续段落，添加「选区批注」「关联批注」或在「待办」中批量管理。
3. **比较候选**：发起「AI 分析」或「交给原对话」，先返回的方案可先对照采纳，后续方案继续保留参考。
4. **确认落盘**：核对数字、公式、引文与限定词后确认写入，按 `Ctrl+Z` 撤销或点「存为版本」留档。

---

## 系统架构

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture.zh.dark.svg">
  <img alt="FolioArc 本地审阅架构：主稿与文件组共用本地看板，原对话和本机客户端返回候选，作者确认后更新主稿并记录版本历史。" src="docs/architecture.zh.svg">
</picture>

中间为本地审阅看板。左侧接入绑定源文件的 **LaTeX / Markdown 主稿**与使用独立副本的**多格式文件组**；右侧提供**原对话（MCP stdio）**与**本机客户端并行派发**两条可选协作路径，虚线表示仅返回候选。下方「作者预览并确认采纳」是唯一写入闸门，确认后先备份原稿、再写入更新并同步记入版本历史。

[查看完整架构图](docs/architecture.zh.svg) · [查看 MCP 交接时序](docs/INTEGRATIONS.md#交接时序) · [按功能定位源码](#项目结构)

---

## 接入你的 AI 对话（MCP + Skill）

在启动台切换到 **接入智能体**，FolioArc 会自动检测本机已安装的 **Codex、Antigravity、Claude Code、Cursor 与 Gemini CLI**。勾选目标客户端并选择论文根目录，核对配置路径后点击 **接入 / 切换项目** 即可完成登记与连接自检。

首次接入后重启对应客户端，在对话中直接输入：

```text
用 FolioArc 的 folioarc_open 打开 latex/main.tex。
```

- **交给原对话**：在看板的 AI 改稿请求中点「交给原对话」，复制本轮交接指令（有效期 30 分钟，仅授权当前选文）发给正在讨论的对话，候选自动回传看板。
- **即时切换项目**：勾选需要切换的客户端并选择新目录，下一次 MCP 调用即生效，未勾选客户端保持原绑定。
- **本机并行派发**：在看板「智能体设置 → 配置本机」中启用已登录的 Codex、Claude Code 或 Antigravity，直接多路生成方案并排比较。

详见 [MCP 接入与六项工具说明](docs/INTEGRATIONS.md)。

---

## 同页处理多格式资料

按 **`Alt+4`** 切入文件栏添加多份辅助材料，按 **`Alt+1`** 随时回到主稿。

| 资料类型 | 支持能力 |
| --- | --- |
| **LaTeX / Markdown** | 排版阅读、批注锚点、修订/对照/双语视图、选文翻译、版本树；Markdown 支持全文编辑。 |
| **Word / PDF** | DOCX 修订副本编辑与回读、差异预览与导出；PDF 逐页浏览、文本定位与点位批注导出。 |
| **表格 / 图件 / 文献** | CSV/XLSX 核对、图件演进比对、点击引文查题录及本地/联网核验。 |

---

## 项目结构

- [`FolioArc.cmd`](FolioArc.cmd) · [`FolioArc.sh`](FolioArc.sh) — Windows 与 Linux 统一启动入口
- [`folioarc/`](folioarc/) — 主程序、前端界面与智能体技能
  - [`SKILL.md`](folioarc/SKILL.md) · [`agents/`](folioarc/agents/) — 智能体技能规范与元数据
  - [`scripts/`](folioarc/scripts/) — 统一启动台、审阅看板、本地服务、MCP 桥接与版本引擎
  - [`assets/example/`](folioarc/assets/example/) — 离线多章节合成 LaTeX 样稿
  - [`references/`](folioarc/references/) — Markdown 与离线 HTML 操作指南
- [`docs/`](docs/) — 接入指南、Linux 手册、明暗自适应架构图与实机截图
- [`tools/`](tools/) — 离线环境锁定、手册生成、隐私审计与跨平台打包脚本
- [`tests/`](tests/) · [`.github/workflows/`](.github/workflows/) — 单元测试与跨平台自动化回归

<details>
<summary>按功能快速定位源码</summary>

| 功能模块 | 入口文件 |
| --- | --- |
| 统一启动台与入口分发 | [launcher.py](folioarc/scripts/launcher.py) · [hub.py](folioarc/scripts/hub.py) · [hub.html](folioarc/scripts/hub.html) |
| 主看板布局与主题令牌 | [folio_workbench.html](folioarc/scripts/folio_workbench.html) · [folio_tokens.css](folioarc/scripts/folio_tokens.css) · [folio_ui.css](folioarc/scripts/folio_ui.css) |
| 多文件组与工作副本 | [files_panel.html](folioarc/scripts/files_panel.html) · [files_panel.js](folioarc/scripts/files_panel.js) · [filehub.py](folioarc/scripts/filehub.py) |
| MCP 登记与选文交接 | [connect.py](folioarc/scripts/connect.py) · [bridge.py](folioarc/scripts/bridge.py) |
| 本机多智能体派发 | [providers.py](folioarc/scripts/providers.py) · [adapters.py](folioarc/scripts/adapters.py) |
| 预览、确认采纳与版本树 | [proposal_server.py](folioarc/scripts/proposal_server.py) · [revisions.py](folioarc/scripts/revisions.py) · [timeline.py](folioarc/scripts/timeline.py) |

</details>

---

## 从源码运行

GitHub 自动打包的 Source code 不含离线运行环境。使用自备 Python 3.12 虚拟环境运行：

```sh
python -m pip install -r requirements.txt
python -B -X utf8 folioarc/scripts/launcher.py
```

---

<p align="center">
  <a href="https://github.com/Supernova239/FolioArc/releases/latest">最新下载与校验</a> ·
  <a href="CHANGELOG.md">更新日志</a> ·
  <a href="CONTRIBUTING.md">参与开发</a> ·
  <a href="SECURITY.md">安全反馈</a> ·
  <a href="LICENSE">MIT 许可</a> ·
  <a href="THIRD_PARTY_NOTICES.md">第三方声明</a>
</p>
