#!/usr/bin/env bash
set -euo pipefail
source /etc/os-release
[[ "$ID" == ubuntu && "$VERSION_ID" == "$2" ]]
export LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive
echo "$PRETTY_NAME $(uname -m) $(getconf GNU_LIBC_VERSION)"
app="/tmp/FolioArc test"
mkdir "$app"
tar xzf /dist/*-linux-x64.tar.gz --strip-components=1 -C "$app"
start="$app/FolioArc.sh"
if [[ "$1" == offline ]]; then
    [[ $(id -u) != 0 ]]
    if command -v python3 || command -v pandoc; then exit 1; fi
    export FOLIOARC_HOME=/tmp/review
    # Corruption must leave a fresh launch retryable without editing installed state.
    mv "$app/offline/python.tar.gz" "$app/offline/original.tar.gz"
    printf 'incomplete' > "$app/offline/python.tar.gz"
    if "$start" --setup >/tmp/bad.log 2>&1; then exit 1; fi
    grep -q 'Python checksum mismatch' /tmp/bad.log
    [[ ! -e "$app/.folioarc-linux" ]]
    mv "$app/offline/original.tar.gz" "$app/offline/python.tar.gz"
    echo 'PASS damaged runtime rejected before installation'
    # Plain launch performs setup without a display, network, root or system Python.
    "$start"
    "$app/.folioarc-linux/bin/python" -I -c 'import sys;print(sys.executable);assert sys.prefix=="/tmp/FolioArc test/.folioarc-linux"'
    initial=$(stat -c '%i:%y' "$app/.folioarc-linux/.installed")
    "$start" --status | grep 'LIVE_URL=http://127.0.0.1:'
    "$start" --stop
    "$start" --setup
    "$start" --no-open --demo
    "$start" --stop
    if command -v python3; then exit 1; fi
    [[ $(stat -c '%i:%y' "$app/.folioarc-linux/.installed") == "$initial" ]]
    echo 'PASS offline install, no system Python, headless sample and warm restart'
    exit 0
fi
cd /work
sound=libasound2
if [[ "$VERSION_ID" == 24.04 ]]; then sound=libasound2t64; fi
apt-get update -qq
apt-get install -y --no-install-recommends xvfb xauth fonts-noto-cjk ca-certificates \
  libreoffice-writer libx11-6 libxft2 libxss1 libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 \
  libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 \
  libpango-1.0-0 libcairo2 "$sound" libatspi2.0-0 libxcb1 >/tmp/apt.log
if [[ "$VERSION_ID" != 22.04 ]]; then
    apt-get install -y --no-install-recommends pandoc >>/tmp/apt.log
    pandoc --version | head -1
fi
"$start" --setup
python="$app/.folioarc-linux/bin/python"
xvfb-run -a "$python" -B /tests/linux_desktop.py "$app"
"$python" -I -m venv /tmp/qa
export PATH="/tmp/qa/bin:$PATH"
python -m pip install --disable-pip-version-check --quiet playwright==1.56.0 python-docx==1.2.0 reportlab==5.2.0
python -m playwright install chromium --only-shell
env -u DISPLAY python -B /tests/browser_flow.py "$app"
