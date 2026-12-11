# Shell scripts, deployment and CI

Run deployment commands from a supervised checkout on the server. Familiarize yourself with the [installation and migration guide](../../README.md#install-and-run) before changing an existing service.

| Entry point | Inputs and side effects |
| --- | --- |
| [init-server.sh](../../init-server.sh) | Checks Docker, Compose and flock, fetches the remote main branch and deploys its revision. Writes and enables a systemd service and timer. The service uses the account that ran installation |
| [mettre-a-jour.sh](../../deploy/check-updates.sh) | Invoked by systemd on the host. Reads the active revision, runs the storage check, fetches main and deploys changes. A queued owner request forces a rebuild and is cleared after successful deployment |
| [deployer-revision.sh](../../deploy/deploy-revision.sh) | Takes a repository path, full commit SHA and optional `--forcer`. Validates the revision against fetched `origin/main`, locks the repository, archives the source, builds the image and runs flow tests. It starts the new image with a health check and attempts to restore the previous image if startup fails |
| [ssh-deploiement.sh](../../deploy/ssh-deploy.sh) | Intended as an SSH forced command. Accepts the configured checkout as its own argument and forwards the SSH-supplied revision to the same deployment script |
| [Unix bootstrap](../../scripts/install.sh) and [PowerShell bootstrap](../../scripts/install.ps1) | Read prompts from the terminal, clone or fast-forward the checkout, persist settings, configure HTTPS, and verify standalone archives. Both bootstraps prompt for the installation method and accept `NOTESHARE_PLUS_MODE` or an explicit method argument. Start them with `curl … | bash` or `irm … | iex` |
| [install-python.py](../../scripts/install-python.py) | Creates .venv and installs the runtime dependencies. Optional flags initialize a site owner or start Waitress. The `--start-only` flag uses the existing virtual environment |
| [install-docker-engine.sh](../../deploy/install-docker-engine.sh) | Adds the official APT source on Debian or Ubuntu and installs and starts Docker Engine with Compose |
| [HTTPS Compose stack](../../deploy/https/compose.yaml) | Runs Nginx on host ports 80 and 443, with isolated volumes for ACME challenges and certificate state |
| [certificates.py](../../deploy/https/certificates.py) | Validates and stores the public address, requests or renews public certificates through Certbot, manages a local certificate authority and leaf certificates with OpenSSL, and enables HTTPS after application setup |
| [proxy.sh](../../deploy/https/proxy.sh) and [renew.sh](../../deploy/https/renew.sh) | Serve HTTP-01 challenges, generate and reload the TLS configuration, and schedule renewal checks every six hours |
| [trust-ca.sh](../../deploy/https/trust-ca.sh) | Imports the exported local CA into the Linux certificate store or macOS System keychain after consent. The Windows bootstrap uses the current user's Root store |
| [installer.py](../../packaging/installer.py) | Shows settings, help and progress for the desktop installer, invokes the native bootstrap, and opens the site after the local backend responds |
| [build-installer.py](../../packaging/build-installer.py) | Builds the platform GUI package with PyInstaller, smoke-tests its Tk window, and creates the release archive |
| [Debian tools](../../packaging/debian/README.md) | Build and publish signed APT packages from verified GitHub release assets, then register the archive on Debian or Ubuntu |
| [build.py](../../packaging/build.py) | Builds a native Linux, Windows, or macOS executable with PyInstaller or Nuitka |
| [smoke.py](../../packaging/smoke.py) | Starts a built executable against a temporary instance, initializes a test owner, reads pages and assets, renders a PDF page and a Rust code block, and ends the process |
| [launcher.py](../../packaging/launcher.py) | Chooses an instance directory, bind address and port, then runs the server or delegates trailing CLI arguments to Flask |
| [Unix executable installer](../../packaging/install-executable.sh) and [Windows installer](../../packaging/install-executable.ps1) | Copy the extracted executable to a user-owned location |

## Flask commands

- `creer-proprietaire` initializes the first owner with a temporary password. The deployment path prompts for the password without echoing it.
- `importer-ancien-site` imports legacy sheet data into a restored database using an explicit source path.
- `verifier-stockage` measures physical space and sends notifications when the warning threshold is crossed.
- `demande-mise-a-jour` reads a queued owner request. `terminer-mise-a-jour` clears the completed request using its identifier.

## Continuous integration

- [Docker tests](../../.github/workflows/test-docker.yml) run the flow suite inside the image. They also launch Compose, check the database, and verify ACME routing, TLS proxying and the renewal schedule using a local certificate fixture.
- [Docker deployment](../../.github/workflows/docker.yml) is manually dispatched on main. It validates the supplied SHA and uses an SSH key with trusted known hosts.
- [Native builds and releases](../../.github/workflows/release.yml) run the flow and startup tests for both builders on Linux x86-64, Windows x86-64, and both macOS architectures. Manually dispatched builds upload artifacts. Version tags publish archives and the SHA-256 manifest.

The Compose file binds the website to localhost on the host side and mounts one instance volume. The [optional HTTPS stack](../../deploy/https/README.md) runs its reverse proxy and renewal process separately from the application. The scripts update the container independently of the files installed under systemd on the host.
