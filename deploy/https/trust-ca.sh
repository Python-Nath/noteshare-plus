#!/bin/sh
# Import the NotesShare+ root certificate after the installer has obtained consent.
set -eu

fail() { printf '%s\n' "$*" >&2; exit 1; }

as_admin() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    elif [ -t 0 ]; then
        sudo "$@"
    else
        sudo -n "$@"
    fi
}

[ "$#" -eq 1 ] || fail "Usage: sh trust-ca.sh CA_CERTIFICATE"
certificate=$1
case "$certificate" in
    /*) ;;
    *) certificate="$PWD/$certificate" ;;
esac
[ -f "$certificate" ] || fail "Certificate file not found."

# Only install a single public CA certificate, never a PEM bundle or private key.
awk '
    NR == 1 { if ($0 != "-----BEGIN CERTIFICATE-----") invalid = 1; next }
    $0 == "-----END CERTIFICATE-----" { if (footer) invalid = 1; footer = NR; next }
    footer || $0 !~ /^[A-Za-z0-9+\/=]+$/ { invalid = 1 }
    END { exit !(NR > 2 && footer == NR && !invalid) }
' "$certificate" || fail "Expected one PEM-encoded CA certificate."
details=$(openssl x509 -in "$certificate" -noout -text) ||
    fail "OpenSSL could not read the exported certificate."
printf '%s\n' "$details" | grep -Eq '^[[:space:]]*CA:TRUE(,|$)' ||
    fail "The exported certificate is not a CA."
fingerprint=$(openssl x509 -in "$certificate" -noout -sha256 -fingerprint)
fingerprint=${fingerprint#*=}
printf '  Root certificate SHA-256: %s\n' "$fingerprint"

case $(uname -s) in
    Darwin)
        as_admin /usr/bin/security add-trusted-cert -d -r trustRoot -p ssl \
            -k /Library/Keychains/System.keychain "$certificate"
        ;;
    Linux)
        PATH="$PATH:/usr/sbin:/sbin"
        update_trust=$(command -v update-ca-trust || true)
        update_certificates=$(command -v update-ca-certificates || true)
        if [ -n "$update_trust" ] && [ -d /etc/pki/ca-trust/source/anchors ]; then
            directory=/etc/pki/ca-trust/source/anchors
            set -- "$update_trust" extract
        elif [ -n "$update_trust" ] && [ -d /etc/ca-certificates/trust-source/anchors ]; then
            directory=/etc/ca-certificates/trust-source/anchors
            set -- "$update_trust" extract
        elif [ -n "$update_certificates" ] && [ -d /etc/pki/trust/anchors ]; then
            directory=/etc/pki/trust/anchors
            set -- "$update_certificates"
        elif [ -n "$update_certificates" ] &&
            { [ -d /usr/local/share/ca-certificates ] || [ -f /etc/ca-certificates.conf ]; }; then
            directory=/usr/local/share/ca-certificates
            set -- "$update_certificates"
        else
            fail "This Linux trust store needs manual import."
        fi

        identifier=$(printf '%s' "$fingerprint" | tr -d ':' | tr '[:upper:]' '[:lower:]')
        case "$identifier" in ''|*[!0-9a-f]*) fail "Invalid certificate fingerprint." ;; esac
        [ "${#identifier}" -eq 64 ] || fail "Invalid certificate fingerprint."
        target="$directory/noteshare-plus-$identifier.crt"
        added=no
        if [ -e "$target" ]; then
            cmp -s "$certificate" "$target" || fail "A different certificate already exists at $target."
        else
            if [ ! -d "$directory" ]; then
                as_admin install -d -m 0755 "$directory"
            fi
            as_admin install -m 0644 "$certificate" "$target"
            added=yes
        fi
        if ! as_admin "$@"; then
            if [ "$added" = yes ]; then
                as_admin rm -f -- "$target" && as_admin "$@" || true
            fi
            fail "The Linux trust store could not be refreshed."
        fi
        ;;
    *) fail "This platform needs manual import." ;;
esac
