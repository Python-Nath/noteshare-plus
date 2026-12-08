"""Provision and renew public or privately trusted NotesShare+ certificates."""

import argparse
import fcntl
import ipaddress
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


STATE = Path("/etc/letsencrypt")
LINEAGE = "noteshare-public"
IDENTITY = STATE / "noteshare-host"
MODE = STATE / "noteshare-mode"
PUBLIC_CHAIN = STATE / "live" / LINEAGE / "fullchain.pem"
LOCAL = STATE / "noteshare-local"
LOCAL_CHAIN = LOCAL / "current" / "fullchain.pem"
CA = Path("/var/lib/noteshare-ca")
CA_KEY = CA / "root.key"
CA_CERT = CA / "root.crt"
ENABLED = STATE / "noteshare-enabled"
CHALLENGES = Path("/var/www/acme/.well-known/acme-challenge")
DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def certificate_host(value, public=True):
    """Normalize a DNS name or IPv4/IPv6 address for the requested certificate."""
    if "%" in value:
        raise ValueError("Enter an IP address without a zone identifier.")
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        host = value.rstrip(".").encode("idna").decode("ascii").lower()
        labels = host.split(".")
        if (
            len(host) > 253
            or labels[-1].isdigit()
            or (public and (
                len(labels) < 2 or labels[-1] in {"localhost", "local", "internal", "test", "example", "invalid"}
            ))
            or any(not DNS_LABEL.fullmatch(label) for label in labels)
        ):
            raise ValueError("Enter a DNS name or IP address without a scheme, port or path.") from None
        return host, False
    if address.is_unspecified or address.is_multicast or getattr(address, "ipv4_mapped", None):
        raise ValueError("Enter an individual IP address.")
    if public and not address.is_global:
        raise ValueError("Let’s Encrypt requires a public routable IP address.")
    return str(address), True


def display_address(host):
    """Place brackets around IPv6 literals for use in URLs."""
    return f"[{host}]" if ":" in host else host


def current_mode():
    """Recognize certificates provisioned before local TLS was added."""
    return MODE.read_text().strip() if MODE.exists() else "acme"


def prepare(value, mode):
    """Reserve the certificate identity and publish a local readiness probe."""
    host, _ = certificate_host(value, public=(mode == "acme"))
    if PUBLIC_CHAIN.is_file() or LOCAL_CHAIN.is_file():
        saved = IDENTITY.read_text().strip()
        if (saved, current_mode()) != (host, mode):
            raise ValueError(f"This installation already has a {current_mode()} certificate for {saved}. Reuse that setup.")
    STATE.mkdir(parents=True, exist_ok=True)
    IDENTITY.write_text(host + "\n")
    MODE.write_text(mode + "\n")
    CHALLENGES.mkdir(parents=True, exist_ok=True)
    (CHALLENGES / "noteshare-ready").write_text("NotesShare+ ACME\n")


def create_authority():
    """Create the local trust anchor once and keep its signer private."""
    if CA_KEY.is_file() and CA_CERT.is_file():
        return
    if CA_KEY.exists() or CA_CERT.exists():
        raise ValueError("Restore the local certificate authority from its backup before continuing.")
    with tempfile.TemporaryDirectory(dir=CA) as directory:
        staging = Path(directory)
        subprocess.run([
            "openssl", "req", "-x509", "-newkey", "rsa:3072", "-nodes", "-sha256", "-days", "3650",
            "-subj", r"/CN=NotesShare\+ Local Certificate Authority",
            "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign",
            "-keyout", staging / "root.key", "-out", staging / "root.crt",
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        (staging / "root.key").chmod(0o600)
        (staging / "root.key").replace(CA_KEY)
        (staging / "root.crt").replace(CA_CERT)


def issue_local():
    """Sign the local HTTPS certificate and swap its key and certificate together."""
    if current_mode() != "self-signed":
        raise ValueError("Select the self-signed certificate mode first.")
    host, is_ip = certificate_host(IDENTITY.read_text().strip(), public=False)
    CA.mkdir(mode=0o700, parents=True, exist_ok=True)
    LOCAL.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (CA / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        create_authority()
        if LOCAL_CHAIN.is_file() and subprocess.run(
            ["openssl", "x509", "-checkend", str(30 * 86400), "-noout", "-in", LOCAL_CHAIN],
            stdout=subprocess.DEVNULL,
            check=False,
        ).returncode == 0:
            return

        generation = Path(tempfile.mkdtemp(prefix="generation-", dir=LOCAL))
        pending = LOCAL / ".pending"
        try:
            extensions = generation / "extensions.cnf"
            extensions.write_text(
                "basicConstraints=critical,CA:FALSE\n"
                "keyUsage=critical,digitalSignature,keyEncipherment\n"
                "extendedKeyUsage=serverAuth\n"
                f"subjectAltName={'IP' if is_ip else 'DNS'}:{host}\n"
            )
            subprocess.run([
                "openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-sha256",
                "-subj", r"/CN=NotesShare\+",
                "-keyout", generation / "privkey.pem", "-out", generation / "request.csr",
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            subprocess.run([
                "openssl", "x509", "-req", "-sha256", "-days", "365",
                "-in", generation / "request.csr", "-CA", CA_CERT, "-CAkey", CA_KEY,
                "-out", generation / "fullchain.pem", "-extfile", extensions,
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            subprocess.run(
                ["openssl", "verify", "-purpose", "sslserver", "-CAfile", CA_CERT, generation / "fullchain.pem"],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
            (generation / "privkey.pem").chmod(0o600)
            (generation / "request.csr").unlink()
            extensions.unlink()
            pending.unlink(missing_ok=True)
            pending.symlink_to(generation.name)
            os.replace(pending, LOCAL / "current")
        except Exception:
            pending.unlink(missing_ok=True)
            shutil.rmtree(generation)
            raise
        for previous in LOCAL.glob("generation-*"):
            if previous != generation:
                shutil.rmtree(previous)


def renew():
    """Refresh the active certificate without changing its trust anchor."""
    if not ENABLED.is_file():
        return
    if current_mode() == "self-signed":
        issue_local()
    else:
        subprocess.run(["certbot", "renew", "--cert-name", LINEAGE, "--quiet"], check=True)


def issue(email):
    """Request a production certificate and retain Certbot's renewal configuration."""
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or email.startswith("-"):
        raise ValueError("Enter a valid contact email address.")
    host, is_ip = certificate_host(IDENTITY.read_text().strip())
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
    parser.add_argument("action", choices=(
        "prepare", "prepare-local", "issue", "issue-local", "enable", "address", "export-ca", "renew",
    ))
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(args.value or "", "acme")
        elif args.action == "prepare-local":
            prepare(args.value or "", "self-signed")
        elif args.action == "issue":
            issue(args.value or "")
        elif args.action == "issue-local":
            issue_local()
        elif args.action == "enable":
            certificate = LOCAL_CHAIN if current_mode() == "self-signed" else PUBLIC_CHAIN
            if not certificate.is_file():
                raise ValueError("Issue the certificate before enabling HTTPS.")
            ENABLED.touch()
        elif args.action == "export-ca":
            print(CA_CERT.read_text(), end="")
        elif args.action == "renew":
            renew()
        else:
            print(display_address(IDENTITY.read_text().strip()))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.decode(errors="replace").strip(), file=sys.stderr)
        parser.exit(1, f"NotesShare+ HTTPS: {error}\n")


if __name__ == "__main__":
    main()
