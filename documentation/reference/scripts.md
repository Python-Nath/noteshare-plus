# Shell scripts, deployment and CI

Run deployment commands from a supervised checkout on the server. Familiarize yourself with the [installation and migration guide](../../README.md#install-and-run) before changing an existing service.

| Entry point | Inputs and side effects |
| --- | --- |
| [init-server.sh](../../init-server.sh) | Checks Docker, Compose and flock, fetches the remote main branch and deploys its revision. Writes and enables a systemd service and timer. The service uses the account that ran installation |
| [mettre-a-jour.sh](../../deploy/check-updates.sh) | Invoked by systemd on the host. Reads the active revision, runs the storage check, fetches main and deploys changes. A queued owner request forces a rebuild and is cleared after successful deployment |
| [deployer-revision.sh](../../deploy/deploy-revision.sh) | Takes a repository path, full commit SHA and optional `--forcer`. Validates the revision against fetched `origin/main`, locks the repository, archives the source, builds the image and runs flow tests. It starts the new image with a health check and attempts to restore the previous image if startup fails |
| [ssh-deploiement.sh](../../deploy/ssh-deploy.sh) | Intended as an SSH forced command. Accepts the configured checkout as its own argument and forwards the SSH-supplied revision to the same deployment script |
| [Unix bootstrap](../../scripts/install.sh) and [PowerShell bootstrap](../../scripts/install.ps1) | Download the public repository, run the chosen installation, and verify official executable archives before unpacking |
| [install-python.py](../../scripts/install-python.py) | Creates .venv and installs the runtime dependencies. Optional flags initialize a site owner or start Waitress |
| [install-docker-engine.sh](../../deploy/install-docker-engine.sh) | Adds the official APT source on Debian or Ubuntu and installs and starts Docker Engine with Compose |
| [build.py](../../packaging/build.py) | Builds a native Linux, Windows, or macOS executable with PyInstaller or Nuitka |
| [smoke.py](../../packaging/smoke.py) | Starts a built executable against a temporary instance, initializes a test owner, reads pages and assets, verifies SQLite, and ends the process |
| [launcher.py](../../packaging/launcher.py) | Chooses an instance directory, bind address and port, then runs the server or delegates trailing CLI arguments to Flask |
| [Unix executable installer](../../packaging/install-executable.sh) and [Windows installer](../../packaging/install-executable.ps1) | Copy the extracted executable to a user-owned location |

## Flask commands

- `creer-proprietaire` initializes the first owner with a temporary password. The deployment path prompts for the password without echoing it.
- `importer-ancien-site` imports legacy sheet data into a restored database using an explicit source path.
- `verifier-stockage` measures physical space and sends notifications when the warning threshold is crossed.
- `demande-mise-a-jour` reads a queued owner request. `terminer-mise-a-jour` clears the completed request using its identifier.

## Continuous integration

- [Docker tests](../../.github/workflows/test-docker.yml) run the flow suite inside the image. They also launch Compose and check that the web service and persistent database start.
- [Docker deployment](../../.github/workflows/docker.yml) is manually dispatched on main. It validates the supplied SHA and uses an SSH key with trusted known hosts.
- [Native builds and releases](../../.github/workflows/release.yml) run the flow and startup tests for both builders on Linux x86-64, Windows x86-64, and both macOS architectures. Manually dispatched builds upload artifacts. Version tags publish archives and the SHA-256 manifest.

The Compose file binds the website to localhost on the host side and mounts one instance volume. Production HTTPS is normally configured at the reverse proxy. The scripts update the container independently of the files installed under systemd on the host.
