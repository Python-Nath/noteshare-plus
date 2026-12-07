#!/bin/sh
# Compatibility entry point for existing server installations.
set -eu
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec sh "$script_dir/deploy-revision.sh" "$@"
