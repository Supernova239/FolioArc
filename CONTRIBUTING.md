# Building and contributing

Use a Python 3.12 virtual environment. Install `requirements-dev.txt` and run `python -B -X utf8 -m unittest discover -s tests`. Regenerate the offline manual with `python -B -X utf8 tools/manual.py` after editing its source. Run `python -B -X utf8 tools/audit.py` before opening a pull request.

## Reproduce the Linux review tests

Use an Ubuntu 24.04 x86-64 environment with Python 3.12, venv and Tk. From the repository root, run the following with a fresh output directory. The packager reads **committed HEAD** via Git. Commit local changes in your development branch before testing a packaged build.

```bash
sudo apt install python3.12-venv python3-tk xvfb xauth fonts-noto-cjk pandoc libtk8.6 libreoffice-writer
python -m pip install -r requirements-dev.txt playwright==1.56.0
python -m playwright install chromium
python tools/package.py dist
(cd dist && sha256sum -c SHA256SUMS.txt)
APP="$(mktemp -d)/FolioArc test"
mkdir "$APP"
tar -xzf dist/*-linux-x64.tar.gz --strip-components=1 -C "$APP"
"$APP/FolioArc.sh" --setup
xvfb-run -a "$APP/.folioarc-linux/bin/python" -B tests/linux_desktop.py "$APP"
env -u DISPLAY python -B tests/browser_flow.py "$APP"
```

The desktop test opens a synthetic sample. The browser suite exercises comments, MCP, author approval, undo and redo, working copies and LibreOffice import. Two test executables emulate streaming command-line clients without model credentials. Inspect `build/screens/` after the run. On Windows, use the same browser script with the extracted Windows app directory and `FOLIOARC_TEST_BROWSER=msedge` to exercise shared review flows.

## Distribution

`tools/package.py` creates a Linux tarball with an executable launcher, a Windows ZIP with the setup scripts, and `SHA256SUMS.txt`. The CI workflow retains the build after the Linux review tests pass. Verify the extracted Windows ZIP separately. Publish the exact tested files from the tagged revision. Keep user documents, client settings, runtime environments and review state out of the archives. Check dependency licenses and notices.

Keep samples synthetic. Submit reproducible steps and redacted diagnostics. Preserve author confirmation for edits to source material. Use the existing three themes and outline icons. Avoid app-wide filters on manuscript graphics.
