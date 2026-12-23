#!/usr/bin/env bash
# Keep paths supplied by the caller relative to the caller's directory.
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "$0")" && pwd -P)
venv="$root/.folioarc-linux"
python="$venv/bin/python"
req="$root/requirements.txt"
scripts="$root/folioarc/scripts"

case "${1:-}" in
  -h|--help)
    printf '%s\n' 'FolioArc.sh [--no-open] [--demo | FILE ...]' \
      'FolioArc.sh --setup | --status | --stop' \
      'Without a file, launch the desktop chooser. --no-open prints a loopback URL.'
    exit 0 ;;
esac
if [[ ! -x "$python" ]]; then
    base=${FOLIOARC_PYTHON:-python3.12}
    if ! "$base" -c 'import sys; sys.exit(sys.version_info[:2] != (3,12))' 2>/dev/null; then
        echo 'Python 3.12 is required. Set FOLIOARC_PYTHON to its executable.' >&2
        exit 1
    fi
    "$base" -m venv "$venv" || { echo 'Install the Python 3.12 venv module and retry.' >&2; exit 1; }
fi
if ! "$python" -c 'import pip, sys; sys.exit(sys.version_info[:2] != (3,12))'; then
    echo 'Check Python 3.12 and venv. Remove only the generated .folioarc-linux directory to rebuild.' >&2
    exit 1
fi
if ! cmp -s "$req" "$venv/installed.txt"; then
    "$python" -m pip install --disable-pip-version-check --only-binary=:all: -r "$req" >&2
    cp -- "$req" "$venv/installed.txt"
fi
case "${1:-}" in
    --setup) "$python" -m pip check; exit ;;
esac
exec "$python" -B -X utf8 "$scripts/launcher.py" "$@"
