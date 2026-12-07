#!/bin/sh
# Install a previously extracted Linux or macOS executable for the current user.
set -eu

if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
    echo "Usage: sh packaging/install-executable.sh PATH_TO_EXTRACTED_EXECUTABLE" >&2
    exit 2
fi
binary=$(basename "$1")
case "$binary" in
    revision-notes-*-linux-*|revision-notes-*-macos-*) ;;
    *) echo "Select a Linux or macOS release executable." >&2; exit 2 ;;
esac
destination="${REVISION_NOTES_BIN_DIR:-$HOME/.local/bin}"
mkdir -p "$destination"
install -m 0755 "$1" "$destination/$binary"
printf '%s\n' "Installed $destination/$binary"
