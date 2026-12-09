#!/bin/sh
# Keep site data in the invoking user's home and run the packaged server.
set -eu
data_dir=${SITE_DATA_DIR:-"${XDG_DATA_HOME:-"$HOME/.local/share"}/noteshare-plus"}
if [ "${1:-}" = setup ]; then
    shift
    set -- ensure-owner "$@"
fi
exec /usr/lib/noteshare-plus/server --data-dir "$data_dir" "$@"
