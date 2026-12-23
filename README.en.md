<div align="center">

# FolioArc

**Local-First Academic Manuscript Review & Multi-Agent Editing Workbench**

Read manuscripts, anchor comments, compare independent AI revisions, and navigate version history in one unified local workspace.<br/>
Every edit passes through explicit author preview and approval—with full undo, redo, and branch recovery.

<p>
  <a href="https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-windows-x64.zip"><strong>Download Windows x64</strong></a>
  &nbsp;·&nbsp;
  <a href="https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-linux-x64.tar.gz"><strong>Download Linux x64</strong></a>
  &nbsp;·&nbsp;
  <a href="https://www.bilibili.com/video/BV1s2UXzaEoF/"><strong>Demo Video (Bilibili)</strong></a>
  &nbsp;·&nbsp;
  <a href="docs/INTEGRATIONS.md">MCP Quick Start</a>
  &nbsp;·&nbsp;
  <a href="README.md">中文文档</a>
</p>

<p>
  <a href="https://www.bilibili.com/video/BV1s2UXzaEoF/"><img alt="Bilibili Demo" src="https://img.shields.io/badge/Bilibili-Live%20Demo%2001%3A15-FB7299?style=flat-square&logo=bilibili&logoColor=white"></a>
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20x64-1F4E73?style=flat-square">
  <img alt="Offline Ready" src="https://img.shields.io/badge/Install-Offline%20Ready-2E7D52?style=flat-square">
  <img alt="MCP" src="https://img.shields.io/badge/Protocol-MCP%20%2B%20Skill-3F3F46?style=flat-square">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-71717A?style=flat-square">
</p>

</div>

[![FolioArc 75-second live demo on Bilibili](docs/demo-video.png)](https://www.bilibili.com/video/BV1s2UXzaEoF/)

<p align="center">
  <sub>Click the cover to watch the <a href="https://www.bilibili.com/video/BV1s2UXzaEoF/">75-second walkthrough on Bilibili</a> (hub &amp; MCP setup, selection constraints, parallel dual-agent proposals, diff approval, undo &amp; redo) · <a href="docs/hero.png">Full workbench screenshot</a></sub>
</p>

> Note: The application interface is in Chinese.

---

## Highlights

| Capability | Details |
| --- | --- |
| **Local-First & Approval Gate** | Manuscripts and comments stay local. Agents and MCP tools only submit proposals; nothing touches disk until you preview the diff and approve. |
| **Dual AI Workflows** | Hand off a passage back to your **existing chat via MCP** (30-minute scoped ticket) or **dispatch in parallel** to local CLI clients and compare options side by side. |
| **Reversible Version Tree** | Granular `Ctrl+Z` / `Ctrl+Y` undo & redo for daily edits, milestone snapshots (**存为版本**), branching history, and full-version restore. |
| **Single-Page Multi-Format Review** | Press `Alt+4` to inspect Word (DOCX tracked copies), PDFs, tables, figures, and references alongside your manuscript; `Alt+1` returns to the main draft. |
| **Three Editorial Themes** | Day, Sepia, and Night themes with color-accurate scientific figures (never inverted in dark mode), clean math rendering, and three-line tables. |

---

## Quick Start

Both x64 release archives bundle a standalone Python 3.12 runtime and hash-verified wheels for **completely offline setup**—no administrator rights or system Python required.

| Platform | Setup & Launch |
| --- | --- |
| **Windows x64** | Extract [`FolioArc-windows-x64.zip`](https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-windows-x64.zip) to a writable folder and double-click `FolioArc.cmd`. |
| **Linux x64** | One shared offline archive for Ubuntu 20.04, 22.04, and 24.04 x86-64: [`FolioArc-linux-x64.tar.gz`](https://github.com/Supernova239/FolioArc/releases/latest/download/FolioArc-linux-x64.tar.gz). [Linux guide (Chinese)](docs/LINUX.md) |

```bash
tar -xzf FolioArc-linux-x64.tar.gz
cd FolioArc
./FolioArc.sh
```

> On headless Linux hosts, `./FolioArc.sh` starts the built-in sample and prints a loopback URL. Pass document paths directly with `./FolioArc.sh "/path/to/main.tex"`. Verify archives with [`SHA256SUMS.txt`](https://github.com/Supernova239/FolioArc/releases/latest/download/SHA256SUMS.txt).

### Unified Hub & Review Views

| Unified Local Hub | One-Click Agent Setup (MCP + Skill) |
| --- | --- |
| ![FolioArc unified hub](docs/launcher.png) | ![FolioArc MCP and Skill registration](docs/connect.png) |
| **Selection & Inline Actions** | **Side-by-Side Diff Compare** |
| ![Passage selection and actions](docs/select.png) | ![Split revision comparison](docs/compare.png) |

---

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture.en.dark.svg">
  <img alt="FolioArc local review architecture: manuscripts and file groups share one local board, existing chats and local CLI clients return proposals, and author approval gates all writes and history." src="docs/architecture.en.svg">
</picture>

Start from the local review board in the center. On the left, primary **LaTeX / Markdown** files link directly while **supporting file groups** use safe working copies. On the right, two optional routes—**Existing Chat (MCP stdio)** and **Local CLI Clients**—return proposals over dashed lines. All edits pass through the **Author Preview & Approval Gate** before backing up the source, writing changes, and recording version history.

[Full-size diagram](docs/architecture.en.svg) · [MCP handoff sequence](docs/INTEGRATIONS.md#交接时序) · [Repository map](#repository-map)

---

## Connect Your AI Chat (MCP + Skill)

Open **接入智能体** in the FolioArc hub. FolioArc detects local installations of **Codex, Antigravity, Claude Code, Cursor, and Gemini CLI**. Select one or more clients, choose your manuscript root directory, preview the exact configuration targets, and confirm.

After restarting the client, open any file under the authorized project root:

```text
Use FolioArc's folioarc_open to open latex/main.tex.
```

- **Hand off to existing chat**: Click **交给原对话** on a board request to generate a 30-minute ticket scoped strictly to that selection. The chat reads via `folioarc_read` and returns candidates via `folioarc_submit`.
- **Switch projects cleanly**: Re-open **接入智能体**, select target clients and a new directory, and apply. Unchecked clients retain their original project binding.
- **Direct parallel dispatch**: Register signed-in local Codex, Claude Code, or Antigravity clients in board settings to generate and compare options in parallel.

See [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) for all six MCP tools and manual stdio configuration.

---

## Supporting Documents in One Workspace

Press **`Alt+4`** to manage supporting file groups and **`Alt+1`** to return to your primary manuscript:

- **LaTeX & Markdown**: Reading, anchored comments, redline/split/bilingual modes, passage translation, full Markdown editing.
- **Word & PDF**: DOCX working-copy editing and diff import (Windows desktop Word adds proofs and legacy conversion); page-by-page PDF viewing, text lookup, and annotation export.
- **Tables, Figures & Citations**: CSV/XLSX inspection, figure evolution compare, inline citation lookup, local PDF evidence search, and opt-in DOI metadata checks.

---

## Repository Map

- [`FolioArc.cmd`](FolioArc.cmd) · [`FolioArc.sh`](FolioArc.sh) — Windows and Linux launchers
- [`folioarc/`](folioarc/) — Application runtime, UI, and agent skill
  - [`SKILL.md`](folioarc/SKILL.md) · [`agents/`](folioarc/agents/) — Skill specification and metadata
  - [`scripts/`](folioarc/scripts/) — Unified hub, review board, local server, MCP bridge, and version engine
  - [`assets/example/`](folioarc/assets/example/) — Multi-chapter synthetic LaTeX sample
  - [`references/`](folioarc/references/) — Chinese manual (Markdown & offline HTML)
- [`docs/`](docs/) — Integration guide, Linux guide, adaptive SVG diagrams, and screenshots
- [`tools/`](tools/) — Offline runtime locks, manual generator, privacy audit, and packager
- [`tests/`](tests/) · [`.github/workflows/`](.github/workflows/) — Unit, browser, and Ubuntu matrix tests

<details>
<summary>Find source files by feature</summary>

| Feature | Entry points |
| --- | --- |
| Unified launcher & local hub | [launcher.py](folioarc/scripts/launcher.py) · [hub.py](folioarc/scripts/hub.py) · [hub.html](folioarc/scripts/hub.html) |
| Workbench layout & design tokens | [folio_workbench.html](folioarc/scripts/folio_workbench.html) · [folio_tokens.css](folioarc/scripts/folio_tokens.css) · [folio_ui.css](folioarc/scripts/folio_ui.css) |
| File groups & working copies | [files_panel.html](folioarc/scripts/files_panel.html) · [files_panel.js](folioarc/scripts/files_panel.js) · [filehub.py](folioarc/scripts/filehub.py) |
| MCP registration & selection handoff | [connect.py](folioarc/scripts/connect.py) · [bridge.py](folioarc/scripts/bridge.py) |
| Direct local agent dispatch | [providers.py](folioarc/scripts/providers.py) · [adapters.py](folioarc/scripts/adapters.py) |
| Preview, approval & version recovery | [proposal_server.py](folioarc/scripts/proposal_server.py) · [revisions.py](folioarc/scripts/revisions.py) · [timeline.py](folioarc/scripts/timeline.py) |

</details>

---

## Run From Source

GitHub source archives omit the bundled offline runtime. In a Python 3.12 virtual environment:

```sh
python -m pip install -r requirements.txt
python -B -X utf8 folioarc/scripts/launcher.py
```

---

<p align="center">
  <a href="https://github.com/Supernova239/FolioArc/releases/latest">Latest Release &amp; Checksums</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="CONTRIBUTING.md">Contributing</a> ·
  <a href="SECURITY.md">Security</a> ·
  <a href="LICENSE">MIT License</a> ·
  <a href="THIRD_PARTY_NOTICES.md">Third-Party Notices</a>
</p>
