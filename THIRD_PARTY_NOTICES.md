# Third-party notices

FolioArc builds on the public FolioLab 2.7.1 distribution. Changes include the single-page file panel, a local MCP bridge, client adapters, history migration, PDF backend and packaging. The MIT grant in the root applies to original FolioArc code. Retain all notices when redistributing.

- [Scientific Project Viewer](https://github.com/deathcats4/scientific-project-viewer/tree/31f82c8487923b1012455f7ad59126d8d0169056), MIT. See [upstream license](folioarc/scripts/vendor/LICENSE). Bundled viewer modules and templates were adapted for local integration.
- PaperDiff Studio components, MIT. See [notice](folioarc/scripts/vendor/scripts/PAPERDIFF_LICENSE.txt).
- [latex2mathml](https://github.com/roniemartinez/latex2mathml/tree/3.81.1), [MIT](licenses/latex2mathml-MIT.txt).
- The Windows x64 distribution includes the unchanged [CPython 3.12.16 standalone archive](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215) and pinned wheels from [PyPI](https://pypi.org/). See [the runtime digest](https://github.com/Supernova239/FolioArc/blob/v3.3.0/tools/windows-runtime.lock), [the dependency lock](https://github.com/Supernova239/FolioArc/blob/v3.3.0/tools/windows-py312.lock), runtime/LICENSE.txt and distribution notices in runtime/Lib/site-packages. Python, Tk, native libraries, fonts and PDFium retain their respective terms.
- The Linux x86-64 distribution includes the unchanged [CPython 3.12.16 standalone archive](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215) and binary wheels from PyPI. The runtime contains its own license files. Each wheel retains its distribution metadata and license notices. See the [runtime digest](https://github.com/Supernova239/FolioArc/blob/v3.3.0/tools/linux-runtime.lock) and [exact wheel versions and hashes](https://github.com/Supernova239/FolioArc/blob/v3.3.0/tools/linux-py312.lock). These components retain their original licensing terms.
- Agent executables, Office, Pandoc, TeX distributions, external OCR models and sign-in state are not supplied. Installing optional packages may download software with separate licenses.

Screenshots show synthetic documents. The sample citation is a display fixture, not a research reference.
