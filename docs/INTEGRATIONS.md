# 用智能体打开 FolioArc，或在看板中派发修改

| 想做什么 | 入口 |
| --- | --- |
| 在现有对话中打开论文、接收选文和返回候选 | 启动器 → 接入智能体 |
| 在看板中选择一个或多个模型，直接生成建议 | 智能体设置 → 配置本机 |
| 在本地阅读、批注、编辑、对照和撤销 | 启动器 → 打开文件或体验离线样稿 |

## 1　从对话打开项目

1. 启动 FolioArc，在「接入智能体」中选择客户端，例如 Codex。
2. 点「选择项目并预览」，选择**论文根目录**。如果入口是 `论文目录/latex/main.tex`，这一步选「论文目录」。
3. 核对程序路径、项目范围和要写入的 MCP 配置，确认并重启该客户端。打开新对话，检查工具列表中有 `folioarc_open`。
4. 用下面这句话打开入口文件。

> 请调用 folioarc_open 打开 latex/main.tex。先打开看板，等我选段。

也可以打开项目根目录里的 Markdown 文件。

> 用 FolioArc 打开 draft.md。

使用已授权目录内的相对路径。可以通过本机启动器再次预览配置来切换项目。移除连接时选择相同客户端，点「移除 FolioArc 接入」。

## 2　把选文交给当前对话

在看板选中正文，点「AI 分析」，填入要求。在对应请求中点「交给原对话」，核对选文、意见与选填的邻文或上一轮方案。点「确认并复制交接指令」，粘贴到刚才的对话。自动复制不可用时，在弹窗中手动复制已选中的指令。

下面是一段可以附在交接指令后的要求。

> 给出两种写法。第一种只精简句子，第二种调整论证顺序。保留数字、单位、公式、引文和限定词。通过 folioarc_submit 送回看板，等我确认。

### 交接时序

![作者把交接指令粘贴到原对话。对话通过 MCP 读取选文并回传候选，作者在看板中对照并确认采纳。](mcp-handoff.svg)

浅蓝区域是原对话通过 MCP 请求选文、提交候选的过程。`folioarc_submit` 返回成功时，候选已经出现在看板的请求中。主稿写入由作者在看板确认。

[放大时序图](mcp-handoff.svg) · [交接码与工具实现](../folioarc/scripts/bridge.py) · [预览和采纳](../folioarc/scripts/proposal_server.py) · [系统架构](../README.md#系统架构)

### 交接码与工具

每个交接码绑定当前项目和轮次，有效期 30 分钟，可提交一次，单次可含多项候选。独立审阅时为不同对话分别生成交接码。只把码发给有权读取这段文字的对话。

| MCP 工具 | 参数 | 功能 |
| --- | --- | --- |
| `folioarc_open` | `file` | 打开项目内的指定文件，返回本地看板地址。 |
| `folioarc_comments` | `ticket` | 读取此交接码关联的批注。 |
| `folioarc_read` | `ticket` | 读取选文、要求、已允许的上下文和版本依据。 |
| `folioarc_submit` | `ticket`、`agent`、`options` | 回传候选，每项包含 `title`、`after`、`why` 和布尔值 `recommended`。 |
| `folioarc_status` | `ticket` | 查询处理状态、候选数量和原稿是否变化。 |
| `folioarc_cancel` | `ticket` | 撤销这一次交接，保留已收到的方案。 |

采纳只在作者看板完成。点击候选预览对照，确认后保存。若原文已变动，重新选取当前正文发起请求。

## 3　从看板直接并行派发

在「配置本机」里检测客户端，或用文件选择器定位可信程序。使用已登录的本地客户端。选定模型和推理强度后，核对要发送的内容并确认。多个智能体各自生成，先返回的方案可先采纳。选择「停止」只影响对应的生成任务。模型服务可能在远端处理获准内容。

## 其他 stdio 客户端

把下列示例中的占位符替换为绝对路径。Windows 首次启动后，解释器是解压目录里的 `runtime/python.exe`。Ubuntu 20.04、22.04、24.04 x86-64 用户解压同一个 Linux 离线包，先运行 `./FolioArc.sh --setup`，解释器是安装目录里的 `.folioarc-linux/bin/python`。无桌面运行时可为 MCP 服务设置环境变量 `FOLIOARC_NO_OPEN=1`，使用返回的本机地址。详见 [Linux 指南](LINUX.md)。`--root` 指向你的文稿项目。

```json
{
  "mcpServers": {
    "folioarc": {
      "command": "<python executable>",
      "args": ["-B","-X","utf8","<folioarc/scripts/bridge.py>","--root","<project directory>"]
    }
  }
}
```

**English quick start**　In the launcher, select 接入智能体, pick your client and preview a single project root. Confirm and restart the client. Ask it to call `folioarc_open` with a relative filename. To hand off a selection, choose 交给原对话 in the review board, inspect the context and paste the generated instruction into that conversation. Use `folioarc_read` with the ticket and return proposals with `folioarc_submit`. The author approves edits in the board.
