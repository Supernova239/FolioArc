# FolioArc · 研序

Read a manuscript, attach comments to passages and compare independent edits in one local review board. The author approves proposed changes and can revisit earlier versions.

[**Windows x64 download**](https://github.com/Supernova239/FolioArc/releases/download/v3.0.0/FolioArc-3.0.0-windows-x64.zip) · [MCP quick start](docs/INTEGRATIONS.md) · [中文](README.md)

![Two revisions of a synthetic manuscript in FolioArc](docs/compare.png)

### Start a review

1. Extract the ZIP to a writable folder and double-click `FolioArc.cmd`. The first launch downloads Python and pinned packages into that folder and checks their hashes. Open the built-in example for offline review. The interface is in Chinese.
2. Select text, write a comment or link related passages. Use the pending list to review multiple comments.
3. Review the selected context and choose your configured agents. Compare alternatives as they arrive. You can accept an early result and keep later proposals for reference.
4. Approve the preview to write an edit. Use Ctrl+Z to undo, Ctrl+Y to redo and **存为版本** to keep a milestone.

### Connect a conversation

Choose **接入智能体** in the launcher, select your client, preview the project directory and confirm. Restart that client. Ask it to “Use folioarc_open to open latex/main.tex.” Use **交给原对话** to pass a board request back to the conversation. The ticket scopes access to the selected material and expires in 30 minutes.

For direct generation from the board, use **配置本机** to register a local, signed-in Codex, Claude Code or Antigravity client. A provider may process submitted content remotely.

### Work with supporting documents

Open Files with Alt+4 and return to the manuscript with Alt+1. Review LaTeX and Markdown, compare versions, edit Markdown, inspect tables and images, navigate PDFs or use Word tracked changes. Native Word operations require desktop Word on Windows. New file groups use working copies. Export the selected version to share it. Saving the primary manuscript can update its source.

### From source

In an environment with Python 3.12 and Tk, run `python -m pip install -r requirements.txt` followed by `python -B -X utf8 folioarc/scripts/launcher.py`.

[Release assets and checksums](https://github.com/Supernova239/FolioArc/releases/tag/v3.0.0) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
