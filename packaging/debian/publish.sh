#!/usr/bin/env bash
# Publish the signed APT repository from an existing, verified GitHub release.
set -euo pipefail
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    printf '%s\n' 'Usage: bash packaging/debian/publish.sh vMAJOR.MINOR.PATCH' >&2
    exit 2
fi
tag=$1
version=${tag#v}
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
key_home=${NOTESHARE_APT_SIGNING_HOME:-"${XDG_DATA_HOME:-"$HOME/.local/share"}/noteshare-plus/apt-signing"}
fingerprint=0E1714B3B0791A309BEA082CC94A701225D7FADD
remote=git@github.com:Python-Nath/noteshare-plus.git
asset=noteshare-plus-pyinstaller-linux-x86_64.tar.gz
base="https://github.com/Python-Nath/noteshare-plus/releases/download/$tag"
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT

gpg --homedir "$key_home" --batch --list-secret-keys "$fingerprint" >/dev/null
curl -fsSL "$base/$asset" -o "$scratch/$asset"
curl -fsSL "$base/SHA256SUMS" -o "$scratch/SHA256SUMS"
(
    cd "$scratch"
    awk -v asset="$asset" '$2 == asset || $2 == "./" asset { print; count++ } END { if(count!=1) exit 1 }' SHA256SUMS > asset.sha256
    sha256sum --strict -c asset.sha256
)

git init -q -b apt "$scratch/apt"
cd "$scratch/apt"
git remote add origin "$remote"
if git ls-remote --exit-code origin refs/heads/apt >/dev/null; then
    git fetch --no-tags origin refs/heads/apt
    git reset --hard FETCH_HEAD
else
    status=$?
    if [ "$status" -ne 2 ]; then
        exit "$status"
    fi
fi
package_dir=pool/main/n/noteshare-plus
dist=dists/stable
index="$dist/main/binary-amd64"
mkdir -p "$package_dir" "$index/by-hash/SHA256" "$index/by-hash/SHA512"
package="$package_dir/noteshare-plus_${version}_amd64.deb"
if [ ! -e "$package" ]; then
    bash "$source_dir/build.sh" "$version" "$scratch/$asset" "$package"
fi
dpkg-scanpackages --multiversion pool /dev/null > "$index/Packages"
gzip -n -c "$index/Packages" > "$index/Packages.gz"
for file in "$index/Packages" "$index/Packages.gz"; do
    sha256=$(sha256sum "$file" | cut -d ' ' -f1)
    sha512=$(sha512sum "$file" | cut -d ' ' -f1)
    cp -- "$file" "$index/by-hash/SHA256/$sha256"
    cp -- "$file" "$index/by-hash/SHA512/$sha512"
done

# Generate top-level metadata without including the previous metadata files.
rm -f -- "$dist/Release" "$dist/Release.gpg" "$dist/InRelease"
{
    printf '%s\n' 'Acquire-By-Hash: yes'
    apt-ftparchive -o 'APT::FTPArchive::Release::Origin=NotesShare+' \
        -o 'APT::FTPArchive::Release::Label=NotesShare+' \
        -o 'APT::FTPArchive::Release::Suite=stable' \
        -o 'APT::FTPArchive::Release::Codename=stable' \
        -o 'APT::FTPArchive::Release::Architectures=amd64' \
        -o 'APT::FTPArchive::Release::Components=main' release "$dist"
} > "$scratch/Release"
mv "$scratch/Release" "$dist/Release"
gpg --homedir "$key_home" --batch --local-user "$fingerprint" --armor --export "$fingerprint" > noteshare-plus.asc
gpg --homedir "$key_home" --batch --local-user "$fingerprint" --digest-algo SHA256 \
    --clearsign --output "$dist/InRelease" "$dist/Release"
gpg --homedir "$key_home" --batch --local-user "$fingerprint" --digest-algo SHA256 \
    --armor --detach-sign --output "$dist/Release.gpg" "$dist/Release"
gpg --homedir "$key_home" --verify "$dist/InRelease"
git add -- dists pool noteshare-plus.asc
git -c user.name='NotesShare+ Releases' -c user.email='apt@noteshare-plus.invalid' commit -m "Publish NotesShare+ $tag to APT"
git push origin HEAD:refs/heads/apt
