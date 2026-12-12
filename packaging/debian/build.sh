#!/usr/bin/env bash
# Create a Debian package from the checked Linux PyInstaller release archive.
set -euo pipefail
if [ "$#" -ne 3 ] || [[ ! "$1" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    printf '%s\n' 'Usage: bash packaging/debian/build.sh VERSION RELEASE_ARCHIVE OUTPUT_DEB' >&2
    exit 2
fi
version=$1
archive=$2
output=$3
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
install -d "$scratch/root/DEBIAN" "$scratch/root/usr/bin" "$scratch/root/usr/lib/noteshare-plus" \
    "$scratch/root/usr/share/doc/noteshare-plus"
tar -xOzf "$archive" noteshare-plus-pyinstaller-linux-x86_64 > "$scratch/root/usr/lib/noteshare-plus/server"
chmod 0755 "$scratch/root/usr/lib/noteshare-plus/server"
install -m 0755 "$source_dir/launcher.sh" "$scratch/root/usr/bin/noteshare-plus"
{
    printf '%s\n\n' 'Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/' \
        'Upstream-Name: NotesShare+' 'Source: https://github.com/Python-Nath/noteshare-plus' \
        'Files: *' 'Copyright: 2026 Python-Nath' 'License: MIT'
    sed 's/^/ /' "$source_dir/../../LICENSE"
} > "$scratch/root/usr/share/doc/noteshare-plus/copyright"
size=$(du -sk "$scratch/root/usr" | cut -f1)
cat > "$scratch/root/DEBIAN/control" <<CONTROL
Package: noteshare-plus
Version: $version
Section: web
Priority: optional
Architecture: amd64
Depends: libc6 (>= 2.39), ca-certificates
Installed-Size: $size
Maintainer: NotesShare+ <apt@noteshare-plus.invalid>
Homepage: https://github.com/Python-Nath/noteshare-plus
Description: Self-hosted revision notes website
 Create and share revision notes through a local or self-hosted web server.
 Run noteshare-plus setup to create the owner, then noteshare-plus to start it.
CONTROL
dpkg-deb --root-owner-group -Zgzip --build "$scratch/root" "$output"
