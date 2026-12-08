# Docker deployment and maintenance

| Task | Script or command |
| --- | --- |
| Install Docker Engine on Debian or Ubuntu | [install-docker-engine.sh](install-docker-engine.sh) · `sh deploy/install-docker-engine.sh` |
| Build, test and install the app with its systemd update timer | [init-server.sh](../init-server.sh) · `sh init-server.sh` |
| Install a fresh site and create the owner | `sh init-server.sh --init-owner` |

Run these commands from the repository root as the operator who has Docker access and non-interactive Git access. Make sure that existing Docker packages are compatible before running the engine installer. [Debian guide](https://docs.docker.com/engine/install/debian/) · [Ubuntu guide](https://docs.docker.com/engine/install/ubuntu/)

## Updates

The timer builds and tests new commits on `main` before replacing the container. If startup fails, it attempts to restore the previous image. The owner can request a rebuild without the build cache from **Site audit → Controls → Force update**, even when the revision is unchanged. The request remains pending if deployment fails.

```sh
systemctl status fiches-revisions-update.timer
journalctl -u fiches-revisions-update.service -n 50
```

The timer updates the image. Host scripts and configuration remain in the operator’s checkout. To update those files, obtain the trusted revision and run `sh init-server.sh` again.

## Optional deployment from GitHub Actions

The [Docker deployment workflow](../.github/workflows/docker.yml) takes a full commit SHA. It connects over SSH, and the server verifies that the commit belongs to its fetched `origin/main` before it builds and tests an image. Install a dedicated deploy key with an SSH forced command such as the following. Substitute the host checkout paths and public key.

```text
restrict,command="sh /trusted/path/deploy/ssh-deploy.sh /path/to/server-checkout" ssh-ed25519 PUBLIC_KEY
```

Set `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` and `DEPLOY_KNOWN_HOSTS` in the GitHub Actions `production` environment. Obtain the host fingerprint from a trusted source. Fetch main in the server checkout, then dispatch the workflow on `main`. On the server, the same deployment can be invoked with `sh deploy/deploy-revision.sh /path/to/checkout FULL_SHA`.

Compose mounts `instance` at `/app/instance` and exposes the website at `127.0.0.1:8000`. The installer can configure [HTTPS, Certbot and automatic renewal](https/README.md). Set `JWT_COOKIE_SECURE=1` when configuring another reverse proxy. If port 8000 is occupied, set another `SITE_PORT` while preparing the cutover. Use [deploy/nginx.conf](nginx.conf) as a local proxy example. Successfully validated images carry the full SHA, and the default image tag points to the latest successful deployment.

## Migrating an older site

1. Stop writes on the old site. Prepare a consistent backup containing `instance/users.db`, `matiere/`, `uploads/`, and, if present, `instance/site_status.json` and `contact_message/`. If you use a custom database name, save its copy as `instance/users.db`. The container user, UID 10001, needs read access to the backup.
2. Clone the repository into a new directory. Run the commands below with a fresh Docker volume and the service stopped. Set `legacy_backup` to the absolute path of the backup.

```sh
legacy_backup=/absolute/path/to/backup
docker build --tag noteshare-plus-local:initial .
docker compose run --rm --no-deps -v "$legacy_backup:/legacy:ro" site \
  python -m internal.database.restore_legacy /legacy/instance/users.db /app/instance/users.db
docker compose run --rm --no-deps -v "$legacy_backup:/legacy:ro" site \
  flask --app app importer-ancien-site /legacy
docker compose up -d --wait --pull never
docker compose ps
```

3. Sign in with an existing user and test an older note, its attachment, comments and audit. A new JWT key can require users to sign in again. If both services need to run during the switch, set `SITE_PORT=8001` in the new service’s `.env` and update the proxy after verifying the migration. Enable updates with `sh init-server.sh`.

Database restoration refuses to overwrite an existing database. If the import reports an invalid document or metadata, fix a copy of the backup and rerun the import. The importer leaves the source files untouched and skips sheets it has already imported.

## Backup and rollback

Back up the instance data while the service is stopped, or use the SQLite backup API. Keep the deployed image and proxy configuration. To roll back a migration, restore the proxy target and restart the earlier service with its saved data. Preserve any writes that happened after the cutover separately.
