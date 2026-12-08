# HTTPS with Let’s Encrypt or a local certificate

The [installation assistant](../../README.md#install-and-run) can configure HTTPS on Linux, macOS and Windows. It uses Nginx and Certbot containers for every installation method, including when Python or a standalone executable runs the application on the host.

## Self-signed certificate for local networks

Choose **S** and enter the name or IP you will use in the browser. Press **Enter** for `localhost`. This mode works with private IPv4/IPv6 addresses, an internal DNS name or a local hosts entry. The proxy uses ports 80 and 443 on the host. A public DNS record or router port forwarding is unnecessary.

The installer creates a self-signed local CA, signs the server certificate and verifies the HTTPS listener against the exported CA. It then asks whether to add the CA to this machine’s trust store.

| System | Import destination |
| --- | --- |
| Windows | **Trusted Root Certification Authorities** for the current Windows user. Windows may show its own confirmation |
| macOS | **System** keychain, trusted for TLS. Administrator approval may be requested |
| Linux | System trust store on distributions using the Debian/Ubuntu, Fedora/RHEL, openSUSE or Arch trust tools. Administrator approval may be requested |

Set `NOTESHARE_PLUS_TRUST_CA=yes` to opt in without the installer's prompt, or set it to `no` to skip import. With no terminal and no opt-in, the installer skips the import. The exported `noteshare-local-ca.crt` is available for manual import, other devices, and browsers with a separate trust store. Open the site using the address you entered during setup. You can also use `curl --cacert noteshare-local-ca.crt https://localhost/accueil` to trust the CA for one request.

To remove the trust entry later, identify it by the SHA-256 fingerprint shown during import. On Windows use `certmgr.msc`, and on macOS use Keychain Access. On Linux, remove the matching `noteshare-plus-<fingerprint>.crt` from your distribution's local CA directory and refresh the system trust store.

The CA's signing key stays in the dedicated `local-ca` Docker volume. Preserve that volume and its backup, so clients can keep trusting the same authority. The server certificate is valid for one year and is replaced automatically within 30 days of expiry. The authority is valid for ten years. Replacing it requires importing its successor on the client devices.

## Docker requirements for both modes

- On macOS and Windows, start Docker Desktop 4.34 or later and enable **Settings → Resources → Network → Enable host networking**. Use Linux containers on Windows. The installer can install Docker Desktop through Homebrew or winget when available. Docker Desktop may require first-launch approval or a restart. [Docker host networking](https://docs.docker.com/engine/network/drivers/host/)
- On Linux, run as a user who can access Docker. Engine installation on Debian or Ubuntu requires `sudo`. Depending on how Docker is installed, an administrator may need to grant your account access and you may need to sign in again.

## Let’s Encrypt for public deployments

- Use a public DNS name pointing to the server or a routable public IPv4/IPv6 literal. For a DNS name, any published A or AAAA records must lead to the server. An IP certificate uses Let's Encrypt's short-lived profile and is valid for about six days. [Let's Encrypt IP certificates](https://letsencrypt.org/2026/03/11/shorter-certs-certbot)
- Allow inbound TCP ports 80 and 443 on the server and forward both ports if the server is behind a router. Port 80 stays available for HTTP-01 renewal. Both ports must be free on the machine.

## Issuance and renewals

1. The installer validates the selected address and starts Nginx with only the HTTP-01 challenge path enabled.
2. Certbot requests a production certificate in public mode. OpenSSL creates a locally signed certificate in self-signed mode. Certificate state persists in Docker volumes.
3. The application initializes the owner and enables secure cookies. The installer activates HTTPS, checks the TLS listener with the selected address, and prints the login URL. Nginx redirects ordinary HTTP requests to that HTTPS address.
4. A cron task checks renewal every six hours. Nginx detects replacement certificates for either mode and reloads without restarting the application.

Run these commands from the NotesShare+ checkout.

| Task | Command |
| --- | --- |
| Check services | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https ps` |
| Read proxy and renewal logs | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https logs proxy renew` |
| Check the local certificate now | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https exec renew python /opt/https/certificates.py renew` |
| Simulate renewal against Let's Encrypt staging | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https exec renew certbot renew --cert-name noteshare-public --dry-run` |
| Stop the proxy and renewal service | `docker compose --project-directory . -f deploy/https/compose.yaml --profile https stop proxy renew` |

If issuance fails, check the DNS records, port forwarding and firewall, then rerun the same installation command. Rerunning with the same address reuses the certificate and the existing owner. Keep the certificate volumes when updating the checkout. The installer keeps the configured address and certificate mode for an existing installation. Changing either requires a separate certificate setup.

To switch an installation back to local HTTP, stop both HTTPS services, set `JWT_COOKIE_SECURE=0` in the checkout's `.env`, and rerun the original installer with HTTPS declined. To run the application continuously, use the Docker installation or supervise the Python or standalone process with your operating system.
