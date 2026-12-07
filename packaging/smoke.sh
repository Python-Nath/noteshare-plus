#!/bin/sh
# Compatibility entry point for Unix users of the original smoke test.
set -eu
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python "$script_dir/smoke.py" "$@"
