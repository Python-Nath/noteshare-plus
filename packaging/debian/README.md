# Debian and Ubuntu packages

The [APT installation commands](../../README.md#apt-repository-for-debian-and-ubuntu) register the public [APT branch](https://github.com/Python-Nath/noteshare-plus/tree/apt) through a dedicated deb822 source. This archive publishes amd64 packages for Debian 13 and Ubuntu 24.04 or later.

APT verifies the signed `InRelease` metadata and package digests. The registration script checks the primary key fingerprint `0E1714B3B0791A309BEA082CC94A701225D7FADD` and scopes it to this archive with `Signed-By`.

| Task | Command |
| --- | --- |
| Install | `sudo apt install noteshare-plus` |
| Create the first owner | `noteshare-plus setup` |
| Start the local server | `noteshare-plus` |
| Start on a different port | `noteshare-plus --port 8080` |
| Upgrade the package | `sudo apt update && sudo apt install noteshare-plus` |

The server listens on localhost by default. It runs under your user account, and the OS package installation leaves the site data in your home directory. Remove the source and key files `/etc/apt/sources.list.d/noteshare-plus.sources` and `/etc/apt/keyrings/noteshare-plus.asc` if you no longer want the archive configured.

## Publish a release to APT

Run `bash packaging/debian/publish.sh v1.2.0` from the project checkout with the desired published tag. The script checks the Linux executable archive against that release's SHA-256 manifest, builds the Debian package, generates and signs the APT indexes, and pushes the separate `apt` branch over SSH. Existing package versions and old by-hash indexes are preserved.

The repository maintainer's signing key is stored locally under `${XDG_DATA_HOME:-$HOME/.local/share}/noteshare-plus/apt-signing` with private permissions. Set `NOTESHARE_APT_SIGNING_HOME` to select another private GnuPG home containing the same key. Keep a private backup of the signing key and revocation material. The GitHub branch contains only the public key and signed archive content.
