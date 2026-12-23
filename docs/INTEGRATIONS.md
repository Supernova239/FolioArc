# 智能体接入指南（MCP + Skill）

[中文首页](../README.md) · [English](../README.en.md) · [Linux 指南](LINUX.md)

| 使用场景 | 推荐入口 |
| --- | --- |
| 在已有 AI 对话中打开论文、接收选文与回传候选 | 启动台 → **接入智能体** |
| 在看板内直接向多个已登录客户端并行派发 | 看板智能体设置 → **配置本机** |
| 纯本地离线阅读、批注、编辑与版本对照 | 启动台 → **打开文件 / 体验离线样稿** |

---

## 1. 一键接入客户端与切换项目

1. 打开 FolioArc 启动台，切换到 **接入智能体**（或运行 `FolioArc.sh --connect` / `FolioArc.cmd --connect`）。
2. 自动检测本机 **Codex、Antigravity、Claude Code、Cursor、Gemini CLI**；勾选要接入的客户端。
3. 在「授权项目目录」中选择**论文根目录**（例如入口为 `论文目录/latex/main.tex` 时选择 `论文目录`）。
4. 点击 **接入 / 切换项目**，在弹窗中核对 MCP 配置与 Skill 写入路径后确认。系统会自动执行连接自检。
5. **首次接入或移动软件目录后**重启对应客户端；仅切换授权项目时，下一次调用即生效，未勾选的客户端保持原项目不变。

![FolioArc 接入智能体界面](connect.png)

在对话中使用相对路径打开授权目录内的文稿：

```text
请调用 folioarc_open 打开 latex/main.tex，先打开看板等我选段。
```

---

## 2. 将选文交给原对话

在看板划选正文 → 点击 **AI 分析** → 填写修改要求 → 在请求卡片点击 **交给原对话**，核对发送范围后复制本轮交接指令，粘贴到正在使用的对话窗口。

示例附言：

```text
给出两种写法：第一种最小精简，第二种优化论证顺序。保留数字、单位、公式、引文与限定词，通过 folioarc_submit 送回看板等我确认。
```

### 交接时序

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="mcp-handoff.dark.svg">
  <img alt="作者将交接指令粘贴到原对话，对话经 MCP 读取授权选文并回传候选，作者在看板预览确认后更新主稿与历史。" src="mcp-handoff.svg">
</picture>

- 每个交接码绑定当前项目与轮次，有效期 **30 分钟**，单次提交可包含多项候选。
- `folioarc_submit` 仅写入看板候选列表，**不会直接修改磁盘源文件**；所有写入均须作者在看板预览确认。

[查看完整时序图](mcp-handoff.svg) · [桥接源码](../folioarc/scripts/bridge.py) · [采纳闸门](../folioarc/scripts/proposal_server.py)

### 六项 MCP 工具

| MCP 工具 | 参数 | 作用 |
| --- | --- | --- |
| `folioarc_open` | `file` | 打开授权项目内的指定相对路径文件，返回本地看板地址。 |
| `folioarc_read` | `ticket` | 读取本轮交接码授权的选文、要求、上下文与版本基准。 |
| `folioarc_comments` | `ticket` | 读取与该交接码关联的批注内容。 |
| `folioarc_submit` | `ticket`, `agent`, `options` | 回传候选列表（每项含 `title`、`after`、`why`、`recommended`）。 |
| `folioarc_status` | `ticket` | 查询请求状态、已收候选数量与原稿是否变动。 |
| `folioarc_cancel` | `ticket` | 撤销本次交接码，已收到的候选继续保留。 |

---

## 3. 从看板并行派发

在看板智能体设置中点 **配置本机**，检测或选择本机已安装且登录的命令行客户端（Codex / Claude Code / Antigravity）。选择模型与推理强度并核对发送内容后确认派发。先返回的方案可先预览采纳，后续返回的方案仍保留对照。

---

## 4. 其他 stdio MCP 客户端手动配置

将占位符替换为本机绝对路径（Windows 首次启动后解释器为 `runtime/python.exe`；Linux 运行 `./FolioArc.sh --setup` 后解释器为 `.folioarc-linux/bin/python`）。无桌面会话可设置 `FOLIOARC_NO_OPEN=1`。

```json
{
  "mcpServers": {
    "folioarc": {
      "command": "<python executable>",
      "args": ["-B", "-X", "utf8", "<folioarc/scripts/bridge.py>", "--root", "<project directory>"]
    }
  }
}
```

---

**English Summary** — Open **接入智能体** in the FolioArc hub, select your clients (Codex, Antigravity, Claude Code, Cursor, or Gemini CLI), pick a manuscript project root, inspect the preview, and confirm. Restart newly registered clients, then ask your chat to call `folioarc_open`. Use **交给原对话** in the review board to issue a 30-minute scoped ticket; the chat reads with `folioarc_read` and proposes edits with `folioarc_submit`, while all source writes require explicit author confirmation in the board.
