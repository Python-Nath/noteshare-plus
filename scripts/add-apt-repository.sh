#!/usr/bin/env bash
# Register the NotesShare+ archive using a dedicated APT keyring.
set -euo pipefail

main() (
    if [ "$(id -u)" -ne 0 ]; then
        printf '%s\n' 'Run this script with sudo to configure APT.' >&2
        return 1
    fi
    if ! command -v apt-get >/dev/null || ! command -v dpkg >/dev/null; then
        printf '%s\n' 'This installer requires Debian or Ubuntu with APT.' >&2
        return 1
    fi
    if [ "$(dpkg --print-architecture)" != amd64 ]; then
        printf '%s\n' 'The NotesShare+ APT archive currently provides amd64 packages.' >&2
        return 1
    fi
    for tool in curl gpg; do
        if ! command -v "$tool" >/dev/null; then
            printf 'Install %s with APT and run this command again.\n' "$tool" >&2
            return 1
        fi
    done

    local repository=https://raw.githubusercontent.com/Python-Nath/noteshare-plus/apt
    local expected=0E1714B3B0791A309BEA082CC94A701225D7FADD
    local keyring=/etc/apt/keyrings/noteshare-plus.asc
    local sources=/etc/apt/sources.list.d/noteshare-plus.sources
    local scratch fingerprint
    scratch=$(mktemp -d)
    trap 'rm -rf -- "$scratch"' EXIT
    mkdir -m 0700 "$scratch/gnupg"
    curl --proto '=https' -fsSL "$repository/noteshare-plus.asc" -o "$scratch/key.asc"
    fingerprint=$(gpg --homedir "$scratch/gnupg" --batch --with-colons --show-keys "$scratch/key.asc" |
        awk -F: '$1=="pub" {keys++} $1=="fpr" && !first {first=$10} END {if(keys==1 && first) print first; else exit 1}')
    if [ "$fingerprint" != "$expected" ]; then
        printf '%s\n' 'The archive signing key does not match the NotesShare+ fingerprint.' >&2
        return 1
    fi

    cat > "$scratch/source" <<SOURCE
Types: deb
URIs: $repository
Suites: stable
Components: main
Architectures: amd64
Signed-By: $keyring
SOURCE
    install -d -m 0755 /etc/apt/keyrings
    install -m 0644 "$scratch/key.asc" "$keyring"
    install -m 0644 "$scratch/source" "$sources"
    apt-get update -o "Dir::Etc::sourcelist=$sources" -o 'Dir::Etc::sourceparts=-'
    printf '\n%s\n' 'NotesShare+ APT repository added. Install with: sudo apt install noteshare-plus'
)

main "$@"
