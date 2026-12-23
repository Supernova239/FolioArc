#!/usr/bin/env bash
# Resolve the application without changing how user document paths are interpreted.
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "$0")" && pwd -P)
envdir="$root/.folioarc-linux"
python="$envdir/bin/python"
lock="$root/tools/linux-py312.lock"
runtime="$root/tools/linux-runtime.lock"
offline="$root/offline"
case "${1:-}" in
    -h|--help)
        printf '%s\n' 'FolioArc.sh [--no-open] [--demo | FILE ...]' \
          'FolioArc.sh --setup | --connect | --status | --stop' \
          'No arguments: open the desktop chooser or print a local sample URL without a display.'
        exit 0 ;;
esac
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    echo 'This package requires x86-64 Linux.' >&2
    exit 1
fi
# The portable environment must not inherit another Python installation.
unset PYTHONHOME PYTHONPATH PYTHONUSERBASE VIRTUAL_ENV
export PYTHONNOUSERSITE=1
release=$(awk -F= '/^PRETTY_NAME=/{gsub(/"/,"",$2); print $2}' /etc/os-release 2>/dev/null || echo Linux)
stamp=$(cat "$lock" "$runtime" | sha256sum | cut -d' ' -f1)
ready() {
    [[ -x "$python" && -f "$envdir/.installed" && $(<"$envdir/.installed") == "$stamp" ]]
}
if ! ready; then
    (
        flock -x 9
        if ready; then exit 0; fi
        if [[ -e "$envdir" || -L "$envdir" ]]; then
            echo 'An older or incomplete environment exists. Extract FolioArc to a fresh folder.' >&2
            exit 1
        fi
        echo "FolioArc | $release | setting up private Python 3.12" >&2
        stage=$(mktemp -d "$root/.folioarc-setup-XXXXXXXX")
        trap 'rm -rf -- "$stage"' EXIT
        if [[ -n "${FOLIOARC_PYTHON:-}" ]]; then
            "$FOLIOARC_PYTHON" -I -c 'import sys; sys.exit(sys.version_info[:2] != (3,12))' ||
                { echo 'FOLIOARC_PYTHON requires Python 3.12.' >&2; exit 1; }
            "$FOLIOARC_PYTHON" -I -m venv "$stage/python"
        else
            read -r expected url < "$runtime"
            archive="$offline/python.tar.gz"
            if [[ ! -d "$offline" ]]; then
                archive="$stage/python.tar.gz"
                curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --connect-timeout 25 "$url" -o "$archive"
            fi
            actual=$(sha256sum < "$archive")
            [[ "${actual%% *}" == "$expected" ]] || { echo 'Python checksum mismatch.' >&2; exit 1; }
            tar -xzf "$archive" -C "$stage" --no-same-owner
        fi
        exe="$stage/python/bin/python"
        source=(--index-url https://pypi.org/simple)
        if [[ -d "$offline" ]]; then
            source=(--no-index --find-links "$offline/wheels")
        fi
        export PIP_CONFIG_FILE=/dev/null
        "$exe" -I -B -m pip --isolated install --disable-pip-version-check --only-binary=:all: \
            --require-hashes --no-cache-dir --no-compile --no-warn-script-location --progress-bar off \
            "${source[@]}" -r "$lock" >&2
        "$exe" -I -B -m pip check >&2
        "$exe" -I -B -c 'import sys, lxml.etree, PIL.Image, pypdf, pypdfium2, pdfminer.high_level, tomlkit, latex2mathml.converter, matplotlib; assert sys.version_info[:2] == (3, 12)'
        printf '%s\n' "$stamp" > "$stage/python/.installed"
        mv -T -- "$stage/python" "$envdir"
    ) 9>"$root/.folioarc-setup.lock"
fi
if [[ "${1:-}" == --setup ]]; then
    printf 'FolioArc | %s | %s\n' "$release" "$python"
    "$python" -V
    exec "$python" -I -B -m pip check
fi
if [[ -z "${DISPLAY:-}" ]]; then
    export FOLIOARC_NO_OPEN=1
    if (( $# == 0 )); then set -- --demo; fi
fi
exec "$python" -B -X utf8 "$root/folioarc/scripts/launcher.py" "$@"
