# 在 Ubuntu 上使用 FolioArc

[中文首页](../README.md) · [English Quick Start](../README.en.md#quick-start) · [MCP 接入](INTEGRATIONS.md)

## 下载与离线启动

Ubuntu 20.04、22.04、24.04 x86-64 共用同一个离线压缩包 [`FolioArc-linux-x64.tar.gz`](https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-linux-x64.tar.gz)。请以普通用户解压到可写目录并保留完整目录结构：

```bash
tar -xzf FolioArc-linux-x64.tar.gz
cd FolioArc
./FolioArc.sh
```

首次启动自动校验包内独立 Python 3.12 与固定哈希依赖，并在解压目录内创建 `.folioarc-linux/`，**全程无需联网、sudo 或系统 Python**。也可单独运行 `./FolioArc.sh --setup` 核对初始化状态。

下载 [`SHA256SUMS.txt`](https://github.com/Supernova239/FolioArc/releases/latest/download/SHA256SUMS.txt) 后可执行校验：

```bash
sha256sum -c --ignore-missing SHA256SUMS.txt
```

![FolioArc 统一工作台启动页](linux-launcher.png)

---

## 常用启动命令

| 目标 | 在 `FolioArc/` 目录中执行 |
| --- | --- |
| 打开统一启动台（无桌面时自动启动样稿） | `./FolioArc.sh` |
| 直接打开内置合成样稿 | `./FolioArc.sh --demo` |
| 打开单份主稿 | `./FolioArc.sh "/path/to/main.tex"` |
| 同时打开多份资料进入文件组 | `./FolioArc.sh ./paper.md ./proof.pdf ./table.csv` |
| 仅启动服务并打印本机地址 | `./FolioArc.sh --no-open ./paper.md` |
| 直达智能体接入配置页 | `./FolioArc.sh --connect` |
| 查看状态或停止最近绑定的看板 | `./FolioArc.sh --status` / `./FolioArc.sh --stop` |

- 读取终端输出的 `LIVE_URL`（多文件组请使用含 `#files/` 的完整 `FILES_URL`）。
- 服务仅监听回环地址 `127.0.0.1`，请勿向外网转发端口。
- 需为多个项目隔离最近记录时，可分别设置独立的 `FOLIOARC_HOME`。

---

## 桌面、公式与办公文档

- **图形与字体**：桌面启动台优先以本机 Chromium/Edge 应用窗打开（不可用时自动使用系统浏览器）。中文若显示方框，安装 `fonts-noto-cjk` 即可。
- **公式渲染**：优先调用支持沙箱的 Pandoc；缺失或版本过旧时自动回退至内置公式转换器。
- **DOCX 副本回读**：安装 LibreOffice 等办公软件后，可在文件栏使用「Office 副本编辑」通过 `xdg-open` 编辑并保存关闭，返回看板点「取回并核对」预览差异后导入。

---

## 升级与数据目录

更新时请先保存草稿并执行 `./FolioArc.sh --stop`，将新压缩包解压到新的可写目录即可。默认状态目录位于 `~/.local/state/FolioArc/folioarc`（支持 `XDG_STATE_HOME` 与 `FOLIOARC_HOME` 覆盖），原稿与历史数据均保持独立不受影响。

若移动安装路径，建议先在「接入智能体」中移除旧登记，再从新目录重新一键接入。

---

## Ubuntu 跨版本自动验证矩阵

[GitHub Actions 验证工作流](https://github.com/Supernova239/FolioArc/actions/workflows/verify.yml) 单次构建共享离线包，并分别在 Ubuntu 20.04 / 22.04 / 24.04 官方容器中执行断网无系统 Python 离线启动，以及 Xvfb + Chromium + LibreOffice 端到端审阅验证：

| Ubuntu LTS | glibc | 公式环境 | 断网离线安装 | 端到端审阅与 MCP |
| --- | --- | --- | --- | --- |
| 20.04.6 LTS | 2.31 | Pandoc 2.5（自动走内置转换） | 通过 | 通过 |
| 22.04.5 LTS | 2.35 | 未安装 Pandoc（内置转换） | 通过 | 通过 |
| 24.04.5 LTS | 2.39 | Pandoc 3.1.3 | 通过 | 通过 |

![Ubuntu 上的多文件版本对照](linux-compare.png)

本地复现命令见 [CONTRIBUTING.md](../CONTRIBUTING.md)。
