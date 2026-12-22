# FolioArc · 研序

在一张本地看板上阅读论文、关联批注、比较不同智能体的改写。每次采纳都由作者确认，改完可以撤销、重做或回到历史版本。

[**下载 Windows x64 版**](https://github.com/Supernova239/FolioArc/releases/download/v3.0.0/FolioArc-3.0.0-windows-x64.zip)　·　[快速接入 MCP](docs/INTEGRATIONS.md)　·　[中文手册](folioarc/references/使用手册.md)　·　[English](README.en.md)

![研序的左右对照视图。左边是原稿，右边是手动修订版，侧栏可提交批注。](docs/compare.png)

## 第一次使用

1. **打开文稿**　完整解压到可写目录，双击 `FolioArc.cmd`。首次启动会联网下载并校验 Python 和依赖，保存在解压目录。随后可离线使用本地审阅功能。点击「体验离线样稿」即可练习。
2. **批注选段**　选中一句话或连续多段，选择「选区批注」或「关联选句」。在「待办」中定位原文并按需多选。
3. **比较方案**　点「AI 分析」，选择已配置的智能体，核对要发出的材料。先返回的方案可以先采纳，后来的方案仍可对照。
4. **确认保存**　核对数字、公式和引文后确认写入。按 Ctrl+Z 撤销，Ctrl+Y 重做。点「存为版本」记录里程碑。

| 正文与目录 | 划选、批注与翻译 |
| --- | --- |
| ![合成稿阅读界面](docs/tex-first.png) | ![选中一句后出现的操作菜单](docs/select.png) |
| **改前改后对照** | **历史版本与恢复** |
| ![两版正文](docs/compare.png) | ![按版本查看修改来源](docs/history.png) |

## 从对话调用

启动器 → **接入智能体** → 选择客户端 → **选择项目并预览** → 确认。重启所选客户端后，可以直接用下面这句话打开文稿。

> 用研序的 folioarc_open 打开 latex/main.tex。

要把选文交给正在使用的对话，在看板的 AI 改稿请求中点「交给原对话」，将生成的指令粘贴到该对话。看板会收到候选，作者在预览后决定是否采纳。

想在看板里**直接派发给多个模型**，进入智能体设置 →「配置本机」，选择本机已安装且登录的客户端。Codex、Claude Code 和 Antigravity 可生成修改建议。[查看六个 MCP 工具及用法](docs/INTEGRATIONS.md)

## 在同一页处理多种文件

按 **Alt+4** 打开文件栏，添加 Word、PDF、表格、图件和参考资料。按 **Alt+1** 返回正文。

| 材料 | 可执行的操作 |
| --- | --- |
| LaTeX、Markdown | 阅读、修改建议、批注、选文翻译、双语对照、修订与版本比较。Markdown 支持全文编辑。 |
| Word、PDF | DOCX 修订副本、预览和导入。PDF 逐页阅读、文字定位、批注和导出。原生 Word 操作需要 Windows 桌面 Word。 |
| 表格、图件、文献 | 查看表格内容、比较图件、点开引文定位题录，选择本地文献或发起联网查询。 |

主稿保存会修改对应源文件。新建文件组使用工作副本，可在「查看来源」核对路径，再导出指定版本。模型和联网查询按操作使用外部服务。分享稿件前请检查授权范围。

## 从源码运行

准备带 Tk 的 Python 3.12 和虚拟环境。在项目根目录执行以下命令。

```sh
python -m pip install -r requirements.txt
python -B -X utf8 folioarc/scripts/launcher.py
```

[发布与校验文件](https://github.com/Supernova239/FolioArc/releases/tag/v3.0.0) · [迁移与恢复](folioarc/references/使用手册.md) · [更新日志](CHANGELOG.md) · [参与开发](CONTRIBUTING.md) · [安全反馈](SECURITY.md) · [MIT](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)
