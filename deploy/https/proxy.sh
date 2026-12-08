#!/bin/sh
# Serve HTTP-01 challenges first. Enable TLS only once the installer has configured the app.
set -eu
state=/etc/letsencrypt
config=/etc/nginx/conf.d/default.conf

certificate_directory() {
    if [ "$(cat "$state/noteshare-mode" 2>/dev/null || true)" = self-signed ]; then
        printf '%s\n' "$state/noteshare-local/current"
    else
        printf '%s\n' "$state/live/noteshare-public"
    fi
}

render() {
    local address=
    CERT_DIR=$(certificate_directory)
    export CERT_DIR
    if [ -f "$state/noteshare-enabled" ] && [ -s "$CERT_DIR/fullchain.pem" ]; then
        address=$(cat "$state/noteshare-host")
        case "$address" in *:*) address="[$address]" ;; esac
    fi
    {
        cat <<'NGINX'
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    location ^~ /.well-known/acme-challenge/ {
        root /var/www/acme;
        default_type text/plain;
        try_files $uri =404;
    }
NGINX
        if [ -n "$address" ]; then
            printf '    location / { return 308 https://%s$request_uri; }\n' "$address"
        else
            printf '    location / { return 404; }\n'
        fi
        printf '}\n'
        if [ -n "$address" ]; then
            envsubst '${UPSTREAM_PORT} ${CERT_DIR}' < /opt/https/tls.conf
        fi
    } > "$config.new"
    mv -f "$config.new" "$config"
}

certificate_hash() {
    local certificate
    certificate="$(certificate_directory)/fullchain.pem"
    if [ -f "$state/noteshare-enabled" ] && [ -s "$certificate" ]; then
        sha256sum "$certificate"
    fi
}

case "$UPSTREAM_PORT" in ''|*[!0-9]*) exit 2 ;; esac
[ "$UPSTREAM_PORT" -gt 0 ] && [ "$UPSTREAM_PORT" -le 65535 ]
active=$(certificate_hash)
render
(
    while sleep 5; do
        updated=$(certificate_hash) || continue
        if [ "$updated" != "$active" ]; then
            render
            if nginx -t && nginx -s reload; then
                active=$updated
            fi
        fi
    done
) &
exec nginx -g 'daemon off;'
