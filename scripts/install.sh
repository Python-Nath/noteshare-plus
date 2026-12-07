#!/bin/sh
# Download NotesShare+ and install the selected method on Linux or macOS.
set -eu

fail() { printf '%s\n' "$*" >&2; exit 1; }

mode=${1:-python}
case "$mode" in
    python|docker|pyinstaller|nuitka) ;;
    *) fail "Usage: sh install.sh [python|docker|pyinstaller|nuitka]" ;;
esac
[ "$#" -le 1 ] || fail "Pass only one installation method."
command -v git >/dev/null || fail "Install Git, then run this installer again."
command -v curl >/dev/null || fail "Install curl, then run this installer again."
os=$(uname -s)
case "$os" in
    Linux) platform=linux ;;
    Darwin) platform=macos ;;
    *) fail "Use the PowerShell installer on Windows." ;;
esac
if [ "$mode" = docker ] && [ "$platform" != linux ]; then
    fail "The Docker server installer requires Linux with systemd. On macOS choose python or an executable."
fi
if [ "$mode" = python ]; then
    python_bin=${PYTHON_BIN:-python3}
    command -v "$python_bin" >/dev/null || fail "Install Python 3.13 or later first."
    "$python_bin" -c 'import sys; sys.exit(sys.version_info < (3, 13))' ||
        fail "Install Python 3.13 or later first."
fi

repository_api=https://api.github.com/repositories/1364426687
metadata=$(curl -fsSL "$repository_api")
project_url=$(printf '%s\n' "$metadata" | sed -n 's/^[[:space:]]*"html_url": "\(https:\/\/github\.com\/Python-Nath\/[A-Za-z0-9._-]*\)",$/\1/p')
[ -n "$project_url" ] || fail "Unable to resolve the GitHub project."
root=${NOTESHARE_PLUS_HOME:-"$HOME/noteshare-plus"}
if [ -e "$root" ]; then
    [ -d "$root/.git" ] || fail "The installation directory is already in use: $root"
    origin=$(git -C "$root" remote get-url origin)
    case "$origin" in
        "$project_url"|"$project_url.git"|https://github.com/Python-Nath/sharing-revisions-notes-site.git|git@github.com:Python-Nath/sharing-revisions-notes-site.git|git@github.com:Python-Nath/noteshare-plus.git) ;;
        *) fail "The installation directory belongs to another repository: $root" ;;
    esac
    [ "$(git -C "$root" branch --show-current)" = main ] || fail "Switch the existing NotesShare+ checkout to main first."
    [ -z "$(git -C "$root" status --porcelain --untracked-files=no)" ] || fail "The existing checkout has local changes."
    git -C "$root" pull --ff-only origin main
else
    git clone --single-branch --branch main "$project_url.git" "$root"
fi
cd "$root"

case "$mode" in
    python)
        exec "$python_bin" scripts/install-python.py --init-owner --start
        ;;
    docker)
        if ! docker compose version >/dev/null 2>&1; then
            sh deploy/install-docker-engine.sh
        fi
        docker info >/dev/null 2>&1 || fail "Enable Docker access for this account, then run the installer again."
        exec sh init-server.sh --init-owner
        ;;
esac

case $(uname -m) in
    x86_64|amd64) arch=x86_64 ;;
    arm64|aarch64) arch=arm64 ;;
    *) fail "No standalone archive for this architecture. Choose python." ;;
esac
[ "$platform" != linux ] || [ "$arch" = x86_64 ] || fail "Linux standalone archives target x86-64. Choose python for ARM."
binary="noteshare-plus-$mode-$platform-$arch"
archive="$binary.tar.gz"
release=$(curl -fsSL "$repository_api/releases/latest")
tag=$(printf '%s\n' "$release" | sed -n 's/^[[:space:]]*"tag_name": "\(v[0-9][0-9.]*\)",$/\1/p')
[ -n "$tag" ] || fail "No versioned standalone release is available."
base="$project_url/releases/download/$tag"
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
curl -fsSL "$base/$archive" -o "$scratch/$archive"
curl -fsSL "$base/SHA256SUMS" -o "$scratch/SHA256SUMS"
expected=$(awk -v name="$archive" '$2 == name || $2 == "./" name { print $1 }' "$scratch/SHA256SUMS")
if command -v sha256sum >/dev/null; then
    actual=$(sha256sum "$scratch/$archive" | awk '{ print $1 }')
else
    actual=$(shasum -a 256 "$scratch/$archive" | awk '{ print $1 }')
fi
[ "$actual" = "$expected" ] || fail "SHA-256 verification failed for $archive."
tar -xzf "$scratch/$archive" -C "$scratch" "$binary"
NOTESHARE_PLUS_BIN_DIR="$PWD/bin" sh packaging/install-executable.sh "$scratch/$binary"
rm -rf -- "$scratch"
trap - EXIT
"./bin/$binary" --data-dir ./instance ensure-owner
printf '%s\n' 'Open http://127.0.0.1:8000/accueil'
exec "./bin/$binary" --data-dir ./instance
