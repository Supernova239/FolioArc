# FolioArc

Read a manuscript, attach comments to passages and compare independent edits in one local review board. The author approves proposed changes and can revisit earlier versions.

[**Windows x64 download**](https://github.com/Supernova239/FolioArc/releases/download/v3.3.0/FolioArc-3.3.0-windows-x64.zip) · [**Linux x64 download**](https://github.com/Supernova239/FolioArc/releases/download/v3.3.0/FolioArc-3.3.0-linux-x64.tar.gz) · [MCP quick start](docs/INTEGRATIONS.md) · [中文](README.md)

[Start a review](#start-a-review) · [Architecture](#architecture) · [Connect a conversation](#connect-a-conversation) · [Supporting documents](#work-with-supporting-documents) · [Repository map](#repository-map) · [From source](#from-source)

![Two revisions of a synthetic manuscript in FolioArc](docs/compare.png)

### Start a review

1. On Windows x64, extract the ZIP to a writable folder and double-click `FolioArc.cmd`. Both x64 release packages include a verified Python 3.12 runtime and pinned dependencies for a fully offline first launch. Keep the `offline/` folder. Model clients, accounts, Office, OCR extensions and full TeX toolchains are optional and separate. On Linux x64, follow the [Linux quick start](#linux-quick-start). Open the built-in example for offline review. The interface is in Chinese.
2. Select text, write a comment or link related passages. Use the pending list to review multiple comments.
3. Review the selected context and choose your configured agents. Compare alternatives as they arrive. You can accept an early result and keep later proposals for reference.
4. Approve the preview to write an edit. Use Ctrl+Z to undo, Ctrl+Y to redo and **存为版本** to keep a milestone.

### Linux quick start

Ubuntu 20.04, 22.04 and 24.04 x86-64 use the same offline archive. Download the Linux x64 asset and run these commands from a writable directory.

```bash
tar -xzf FolioArc-3.3.0-linux-x64.tar.gz
cd FolioArc-3.3.0
./FolioArc.sh
```

The launcher verifies the bundled Python 3.12 runtime and installs dependencies offline in `.folioarc-linux/`. No administrator access or system Python is required. Pass document paths to open files. Without a display, the same command prints a sample URL for a browser on the same host. Use `--status` or `--stop` for the last bound project. Keep the port private. For MCP use the absolute path to `.folioarc-linux/bin/python` after setup.

[Linux guide (Chinese)](docs/LINUX.md) · [Checksums](https://github.com/Supernova239/FolioArc/releases/download/v3.3.0/SHA256SUMS.txt) · [Browser and integration tests](https://github.com/Supernova239/FolioArc/blob/v3.3.0/tests/browser_flow.py)

### Architecture

![Manuscripts and file groups share the local board. The author compares returned proposals and approves an edit before the source and version history are updated.](docs/architecture.en.svg)

Start at the board in the center. The two routes on the right let you continue a discussion in an existing chat or request independent edits from several clients. Dashed arrows carry proposals back to the board. Once you approve an edit, FolioArc backs up the original, writes the change and records it in the version history.

[Open full-size diagram](docs/architecture.en.svg) · [MCP handoff sequence (Chinese)](docs/INTEGRATIONS.md#交接时序) · [Find the code](#repository-map)

### Connect a conversation

Choose **接入智能体** in the launcher. Select any combination of Codex, Antigravity, Claude Code, Cursor and Gemini CLI. Pick the project folder and click **一键接入 / 切换项目**. Confirm the MCP and Skill paths. Restart the selected clients after initial setup. For later switches choose another folder or a recent project. The next MCP call uses that folder for the selected clients. Ask it to “Use folioarc_open to open latex/main.tex.” Use **交给原对话** to pass a board request back to the conversation. The ticket scopes access to the selected material and expires in 30 minutes. Paste a separate handoff into each chat. Follow its read and submission status, reopen the last handoff in the same tab and compare proposals before approving edits.

For direct generation from the board, use **配置本机** to register a local, signed-in Codex, Claude Code or Antigravity client. A provider may process submitted content remotely.

### Work with supporting documents

Open Files with Alt+4 and return to the manuscript with Alt+1. Review LaTeX and Markdown, compare versions, edit Markdown, inspect tables and images, navigate PDFs or use Word tracked changes. Linux supports importing an edited Office copy. Automatic Word proofs require desktop Word on Windows. New file groups use working copies. Export the selected version to share it. Saving the primary manuscript can update its source.

### Repository map

- [`FolioArc.cmd`](https://github.com/Supernova239/FolioArc/blob/v3.3.0/FolioArc.cmd) and [`FolioArc.sh`](https://github.com/Supernova239/FolioArc/blob/v3.3.0/FolioArc.sh) · Windows and Linux launchers
- [`folioarc/`](folioarc/) · Application and agent skill
  - [`SKILL.md`](folioarc/SKILL.md) and [`agents/`](folioarc/agents/) · Skill instructions and client metadata
  - [`scripts/`](folioarc/scripts/) · Review board, local server, agent connections and version history
  - [`assets/example/`](folioarc/assets/example/) · Offline LaTeX manuscript with multiple chapters
  - [`references/`](folioarc/references/) · Chinese manual in Markdown and HTML
- [`docs/`](docs/) · Integration guide, architecture diagrams and screenshots
- [`tools/`](https://github.com/Supernova239/FolioArc/tree/v3.3.0/tools) · Runtime setup, manual generation and release checks
- [`tests/`](https://github.com/Supernova239/FolioArc/tree/v3.3.0/tests) and [`.github/workflows/`](https://github.com/Supernova239/FolioArc/tree/v3.3.0/.github/workflows) · Automated tests and cross-platform checks
- [`licenses/`](licenses/) and [third-party notices](THIRD_PARTY_NOTICES.md) · Dependency licenses

<details>
<summary>Find source files by feature</summary>

| Feature | Entry points |
| --- | --- |
| Open a manuscript and start the local server | [launcher.py](folioarc/scripts/launcher.py) → [official.py](folioarc/scripts/official.py) |
| Board layout and themes | [folio_workbench.html](folioarc/scripts/folio_workbench.html) · [folio_tokens.css](folioarc/scripts/folio_tokens.css) |
| File groups and working copies | [files_panel.js](folioarc/scripts/files_panel.js) · [filehub.py](folioarc/scripts/filehub.py) · [studio.py](folioarc/scripts/studio.py) |
| MCP configuration and selection handoff | [connect.py](folioarc/scripts/connect.py) · [bridge.py](folioarc/scripts/bridge.py) |
| Direct agent requests | [providers.py](folioarc/scripts/providers.py) · [adapters.py](folioarc/scripts/adapters.py) |
| Preview, approval and version recovery | [proposal_server.py](folioarc/scripts/proposal_server.py) · [revisions.py](folioarc/scripts/revisions.py) · [timeline.py](folioarc/scripts/timeline.py) |

</details>

### From source

Source archives omit the offline runtime. Linux users can run `bash FolioArc.sh` with curl and internet access. In a virtual environment with Python 3.12 and Tk, run `python -m pip install -r requirements.txt` followed by `python -B -X utf8 folioarc/scripts/launcher.py`.

[Release assets and checksums](https://github.com/Supernova239/FolioArc/releases/tag/v3.3.0) · [Security](SECURITY.md) · [Contributing](https://github.com/Supernova239/FolioArc/blob/v3.3.0/CONTRIBUTING.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
