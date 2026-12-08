# Public HTTPS

The [installation assistant](../../README.md#install-and-run) can configure HTTPS on Linux, macOS and Windows. It uses Nginx and Certbot containers for every installation method, including when Python or a standalone executable runs the application on the host.

## Before installation

- Use a public DNS name pointing to the server or a routable public IPv4/IPv6 literal. For a DNS name, any published A or AAAA records must lead to the server. An IP certificate uses Let's Encrypt's short-lived profile and is valid for about six days. [Let's Encrypt IP certificates](https://letsencrypt.org/2026/03/11/shorter-certs-certbot)
- Allow inbound TCP ports 80 and 443 on the server and forward both ports if the server is behind a router. Port 80 stays available for HTTP-01 renewal. Both ports must be free on the machine. Private IPs and localhost can use the installer's local HTTP mode.
- On macOS and Windows, start Docker Desktop 4.34 or later and enable **Settings → Resources → Network → Enable host networking**. Use Linux containers on Windows. The installer can install Docker Desktop through Homebrew or winget when available. Docker Desktop may require first-launch approval or a restart. [Docker host networking](https://docs.docker.com/engine/network/drivers/host/)
- On Linux, run as a user who can access Docker. Engine installation on Debian or Ubuntu requires `sudo`. Depending on how Docker is installed, an administrator may need to grant your account access and you may need to sign in again.

## Issuance and renewals

1. The installer validates the public address and starts Nginx with only the HTTP-01 challenge path enabled.
2. Certbot requests a production certificate from Let's Encrypt. Its account, certificate and renewal metadata are saved in the installation's Docker volumes.
3. The application initializes the owner and enables secure cookies. The installer activates HTTPS, checks the local listener with the public address, and prints the login URL. Nginx redirects ordinary HTTP requests to that HTTPS address.
4. A cron task in the renewal container runs Certbot every six hours. Nginx detects the new certificate and reloads without restarting the application.

Run these commands from the NotesShare+ checkout.

| Task | Command |
| --- | --- |
| Check services | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https ps` |
| Read proxy and renewal logs | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https logs proxy renew` |
| Simulate renewal against Let's Encrypt staging | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https exec renew certbot renew --cert-name noteshare-public --dry-run` |
| Stop the proxy and renewal service | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https stop proxy renew` |

If issuance fails, check the DNS records, port forwarding and firewall, then rerun the same installation command. Rerunning with the same address reuses the certificate and the existing owner. Keep the certificate volumes when updating the checkout. The installer keeps the configured address for a certificate lineage. A new public address needs a separate certificate setup.

To switch an installation back to local HTTP, stop both HTTPS services, set `JWT_COOKIE_SECURE=0` in the checkout's `.env`, and rerun the original installer with HTTPS declined. To run the application continuously, use the Docker installation or supervise the Python or standalone process with your operating system.
