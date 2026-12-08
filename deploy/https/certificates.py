"""Validate the public address and manage the NotesShare+ Certbot certificate."""

import argparse
import ipaddress
import re
import subprocess
from pathlib import Path


STATE = Path("/etc/letsencrypt")
LINEAGE = "noteshare-public"
IDENTITY = STATE / "noteshare-host"
ENABLED = STATE / "noteshare-enabled"
CHALLENGES = Path("/var/www/acme/.well-known/acme-challenge")
DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def public_host(value):
    """Normalize a DNS name or literal public IPv4/IPv6 address."""
    if "%" in value:
        raise ValueError("Enter a public IP address without a zone identifier.")
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        host = value.rstrip(".").encode("idna").decode("ascii").lower()
        labels = host.split(".")
        if (
            len(host) > 253
            or len(labels) < 2
            or labels[-1].isdigit()
            or labels[-1] in {"localhost", "local", "internal", "test", "example", "invalid"}
            or any(not DNS_LABEL.fullmatch(label) for label in labels)
        ):
            raise ValueError("Enter a public DNS name or IP address without a scheme, port or path.") from None
        return host, False
    if not address.is_global or address.is_multicast or getattr(address, "ipv4_mapped", None):
        raise ValueError("Let’s Encrypt requires a public routable IP address.")
    return str(address), True


def display_address(host):
    """Place brackets around IPv6 literals for use in URLs."""
    return f"[{host}]" if ":" in host else host


def prepare(value):
    """Reserve the certificate identity and publish a local readiness probe."""
    host, _ = public_host(value)
    saved = IDENTITY.read_text().strip() if IDENTITY.exists() else ""
    if saved and saved != host and (STATE / "live" / LINEAGE).exists():
        raise ValueError(f"This installation already has a certificate for {saved}. Reuse that address.")
    STATE.mkdir(parents=True, exist_ok=True)
    IDENTITY.write_text(host + "\n")
    CHALLENGES.mkdir(parents=True, exist_ok=True)
    (CHALLENGES / "noteshare-ready").write_text("NotesShare+ ACME\n")


def issue(email):
    """Request a production certificate and retain Certbot's renewal configuration."""
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or email.startswith("-"):
        raise ValueError("Enter a valid contact email address.")
    host, is_ip = public_host(IDENTITY.read_text().strip())
    identifier = ["--ip-address", host, "--required-profile", "shortlived"] if is_ip else ["-d", host]
    subprocess.run(
        [
            "certbot", "certonly", "--non-interactive", "--agree-tos", "--email", email,
            "--server", "https://acme-v02.api.letsencrypt.org/directory",
            "--keep-until-expiring", "--cert-name", LINEAGE, "--webroot", "-w", "/var/www/acme",
            *identifier,
        ],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "issue", "enable", "address"))
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(args.value or "")
        elif args.action == "issue":
            issue(args.value or "")
        elif args.action == "enable":
            if not (STATE / "live" / LINEAGE / "fullchain.pem").is_file():
                raise ValueError("Issue the certificate before enabling HTTPS.")
            ENABLED.touch()
        else:
            print(display_address(IDENTITY.read_text().strip()))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"NotesShare+ HTTPS: {error}\n")


if __name__ == "__main__":
    main()
