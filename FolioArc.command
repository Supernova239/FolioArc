#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec ./runtime/bin/python3 -B -E -s -X utf8 folioarc/scripts/launcher.py "$@"
