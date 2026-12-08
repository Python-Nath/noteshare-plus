#!/bin/sh
# Install Docker Engine and its Compose plugin from Docker's APT repository.
set -eu

. /etc/os-release
case "${ID:-}" in
    debian) distribution=debian; version=${VERSION_CODENAME:?} ;;
    ubuntu) distribution=ubuntu; version=${UBUNTU_CODENAME:-${VERSION_CODENAME:?}} ;;
    *) echo "Use Docker's official installation guide for this OS." >&2; exit 1 ;;
esac

sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
key=$(mktemp)
trap 'rm -f -- "$key"' EXIT
curl -fsSL "https://download.docker.com/linux/$distribution/gpg" -o "$key"
sudo install -m 0644 "$key" /etc/apt/keyrings/docker.asc
architecture=$(dpkg --print-architecture)
printf 'Types: deb\nURIs: https://download.docker.com/linux/%s\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' \
    "$distribution" "$version" "$architecture" | sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker compose version
