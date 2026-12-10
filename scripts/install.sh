#!/usr/bin/env bash
# Download NotesShare+ and install the selected method on Linux or macOS.
set -eu

fail() { printf '%s\n' "$*" >&2; exit 1; }

banner() {
    if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
        printf '\033[1;36m'
    fi
    printf '\n  ╔════════════════════════╗\n  ║      NotesShare+       ║\n  ╚════════════════════════╝\n'
    if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
        printf '\033[0m'
    fi
    printf '\n'
}

step() {
    if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
        printf '\033[1;32m› %s\033[0m\n' "$*"
    else
        printf '> %s\n' "$*"
    fi
}

ask() {
    printf '%s' "$1" >&3
    IFS= read -r answer <&3
}

select_option() {
    local prompt=$1 heading=$2 selected=$3
    shift 3
    local count=$(($# / 3)) index key suffix marker color reset width
    local -a entries=("$@")
    width=$(tput cols <&3 2>/dev/null) || width=0
    local arrows=no
    if [ -t 1 ] && [ "$width" -ge 73 ] && [ "${TERM:-dumb}" != dumb ]; then
        arrows=yes
    fi
    printf '  %-4s %-18s %s\n' 'Key' "$heading" 'Description' >&3
    while true; do
        for ((index=0; index<count; index++)); do
            marker=' '
            color='' reset=''
            if [ "$index" -eq "$selected" ]; then
                marker='>'
                if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
                    color=$'\033[1;32m' reset=$'\033[0m'
                fi
            fi
            printf '%s%s [%-1s] %-18s %s%s\n' "$color" "$marker" "${entries[index*3]}"                 "${entries[index*3+1]}" "${entries[index*3+2]}" "$reset" >&3
        done
        if [ "$arrows" = yes ]; then
            printf '  %s · Up/Down or shortcut, then Enter: ' "$prompt" >&3
            if ! IFS= read -rsn1 key <&3; then key=; fi
            if [ "$key" = $'\033' ]; then
                suffix=''
                IFS= read -rsn2 -t 0.3 suffix <&3 || true
                case "$suffix" in
                    '[A'|'OA') selected=$(((selected + count - 1) % count)) ;;
                    '[B'|'OB') selected=$(((selected + 1) % count)) ;;
                esac
                printf '\r\033[%dA\033[J' "$count" >&3
                continue
            fi
        else
            ask "  $prompt: " || answer=
            key=$answer
        fi
        if [ -z "$key" ]; then
            if [ "$arrows" = yes ]; then printf '\n' >&3; fi
            answer=${entries[selected*3]}
            return
        fi
        key=$(printf '%s' "$key" | tr '[:lower:]' '[:upper:]')
        for ((index=0; index<count; index++)); do
            if [ "$key" = "${entries[index*3]}" ]; then
                if [ "$arrows" = no ]; then
                    answer=$key
                    return
                fi
                selected=$index
                break
            fi
        done
        if [ "$arrows" = yes ]; then
            printf '\r\033[%dA\033[J' "$count" >&3
        else
            printf '%s\n' '  Choose one of the shortcuts shown above.' >&3
        fi
    done
}

cancel_installation() {
    printf '%s\n' 'Installation cancelled.'
    exit 0
}

choose_mode() {
    mode=${1:-${NOTESHARE_PLUS_MODE:-}}
    if [ -z "$mode" ] && [ "$interactive" = yes ]; then
        select_option 'Choose an installation method' 'Installation' 0 \
            1 Python 'Source and virtual environment · default' \
            2 Docker 'Server in the background' \
            3 PyInstaller 'Standalone executable' \
            4 Nuitka 'Compiled standalone executable' \
            Q Exit 'Quit the installer'
        case "$answer" in
            1) mode=python ;;
            2) mode=docker ;;
            3) mode=pyinstaller ;;
            4) mode=nuitka ;;
            Q) cancel_installation ;;
        esac
    fi
    mode=$(printf '%s' "${mode:-python}" | tr '[:upper:]' '[:lower:]')
    case "$mode" in
        python|docker|pyinstaller|nuitka) ;;
        *) fail "Use python, docker, pyinstaller or nuitka as an argument or in NOTESHARE_PLUS_MODE." ;;
    esac
    printf '  Installation · %s\n\n' "$mode"
}

terminal() {
    if [ "$interactive" = yes ]; then
        "$@" <&3
    else
        "$@"
    fi
}

initialize_owner() {
    if [ "$gui" = yes ]; then
        printf '%s\n' "$owner_credentials" | "$@"
        unset owner_credentials
    else
        terminal "$@"
    fi
}

require_docker() {
    if ! docker compose version >/dev/null 2>&1; then
        if [ "$platform" = linux ] && command -v apt-get >/dev/null; then
            step "Installing Docker Engine and Compose"
            terminal sh deploy/install-docker-engine.sh
        elif [ "$platform" = macos ] && command -v brew >/dev/null; then
            step "Installing Docker Desktop"
            terminal brew install --cask docker-desktop
            open -a Docker
        else
            fail "Install Docker with Compose from https://docs.docker.com/get-started/get-docker/ and rerun this command."
        fi
    fi
    docker info >/dev/null 2>&1 ||
        fail "Start Docker and enable access for this account, then rerun the installer. On Docker Desktop, finish the first-run setup."
}

env_value() {
    if [ -f .env ]; then
        sed -nE "s/^[[:space:]]*(export[[:space:]]+)?$1[[:space:]]*=[[:space:]]*['\"]?([0-9]+)['\"]?[[:space:]]*(#.*)?$/\2/p" .env | tail -n 1
    fi
}

initialize_session_key() {
    set +x
    local existing project volumes data_dir
    session_key_to_save=
    if [ -n "${JWT_SECRET_KEY:-}" ]; then return; fi
    if [ -f .env ]; then
        existing=$(sed -nE 's/^[[:space:]]*JWT_SECRET_KEY=([0-9a-f]{128})[[:space:]]*$/\1/p' .env | tail -n 1)
        if [ -n "$existing" ]; then
            export JWT_SECRET_KEY="$existing"
            return
        fi
        if grep -Eq '^[[:space:]]*(export[[:space:]]+)?JWT_SECRET_KEY[[:space:]]*=' .env; then
            if [ "$mode" != docker ]; then
                fail "Export JWT_SECRET_KEY explicitly to use your custom .env signing key."
            fi
            return
        fi
    fi

    if [ "$mode" = docker ]; then
        project=$(docker compose config --format json |
            sed -nE 's/^  "name": "([a-z0-9_-]+)",?$/\1/p' | head -n 1)
        [ -n "$project" ] || return 0
        volumes=$(docker volume ls -q --filter "label=com.docker.compose.project=$project"             --filter label=com.docker.compose.volume=instance)
        [ -z "$volumes" ] || return 0
    else
        data_dir=${SITE_DATA_DIR:-"$PWD/instance"}
        if [ -n "${DATABASE_URI:-}" ] || [ -e "$data_dir/jwt_secret" ] || [ -e "$data_dir/users.db" ]; then
            return
        fi
    fi

    session_key_to_save=$(od -An -v -tx1 -N64 /dev/urandom | tr -d '[:space:]')
    [ "${#session_key_to_save}" -eq 128 ] || fail "Could not generate the session signing key."
    export JWT_SECRET_KEY="$session_key_to_save"
}

save_environment() {
    local pending
    pending=$(mktemp .env.notes.XXXXXX)
    if [ -f .env ]; then
        sed -E '/^[[:space:]]*(export[[:space:]]+)?(SITE_PORT|JWT_COOKIE_SECURE)[[:space:]]*=/d' .env > "$pending"
    fi
    if [ -s "$pending" ] && [ "$(tail -c 1 "$pending" | wc -l)" -eq 0 ]; then
        printf '\n' >> "$pending"
    fi
    printf 'SITE_PORT=%s\nJWT_COOKIE_SECURE=%s\n' "$SITE_PORT" "$JWT_COOKIE_SECURE" >> "$pending"
    if [ -n "${session_key_to_save:-}" ] && ! grep -q '^JWT_SECRET_KEY=' "$pending"; then
        printf 'JWT_SECRET_KEY=%s\n' "$session_key_to_save" >> "$pending"
    fi
    mv -f "$pending" .env
}

tls() {
    docker compose --project-directory "$PWD" -f deploy/https/compose.yaml "$@"
}

port_is_free() {
    local status=0
    curl -s --noproxy '*' --connect-timeout 0.3 --max-time 0.5         "http://127.0.0.1:$1/" -o /dev/null || status=$?
    [ "$status" -eq 7 ]
}

select_site_port() {
    local requested=$SITE_PORT candidate attempts=0
    if port_is_free "$requested"; then return; fi
    if [ "$mode" = docker ] && [ "$(docker compose port site 8000 2>/dev/null || true)" = "127.0.0.1:$requested" ]; then
        return
    fi
    if [ "$port_explicit" = yes ] || [ "$JWT_COOKIE_SECURE" = 1 ]; then
        fail "Port $requested is in use. Stop the service using it or set SITE_PORT to a free port, then rerun."
    fi
    candidate=$requested
    while [ "$attempts" -lt 20 ]; do
        candidate=$((candidate + 1))
        if [ "$candidate" -gt 65535 ]; then candidate=8000; fi
        if port_is_free "$candidate"; then
            SITE_PORT=$candidate
            step "Port $requested is in use. Using port $SITE_PORT."
            return
        fi
        attempts=$((attempts + 1))
    done
    fail "No free port found near $requested. Set SITE_PORT to a free port and rerun."
}

open_when_ready() {
    local server_pid=${1:-} attempt=0 page
    sleep 2
    while [ "$attempt" -lt 50 ]; do
        if [ -n "$server_pid" ] && ! kill -0 "$server_pid" 2>/dev/null; then return 1; fi
        page=$(curl -fsS --noproxy '*' --max-time 1 "http://127.0.0.1:$SITE_PORT/accueil" 2>/dev/null) || page=
        if [[ "$page" == *'NotesShare+'* ]]; then
            show_address
            if [ "$gui" != yes ] && [ -n "${site_url:-}" ] && [ "${NOTESHARE_PLUS_OPEN_BROWSER:-yes}" != no ]; then
                if [ "$platform" = macos ]; then
                    nohup open "$site_url" </dev/null >/dev/null 2>&1 3>&- &
                elif [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null; then
                    nohup xdg-open "$site_url" </dev/null >/dev/null 2>&1 3>&- &
                fi
            fi
            return 0
        fi
        attempt=$((attempt + 1))
        sleep 0.4
    done
    return 1
}

start_local_site() {
    local requested=$SITE_PORT server_pid server_log
    select_site_port
    if [ "$SITE_PORT" != "$requested" ]; then save_environment; fi
    start_https
    mkdir -p instance
    server_log=$(mktemp "$PWD/instance/server.XXXXXX")
    nohup "$@" --port "$SITE_PORT" </dev/null >"$server_log" 2>&1 3>&- &
    server_pid=$!
    if ! open_when_ready "$server_pid"; then
        tail -n 15 "$server_log" >&2
        fail "NotesShare+ did not respond on port $SITE_PORT. Server log: $server_log"
    fi
    step "Server running in the background (PID $server_pid)"
    printf 'Server log: %s\n' "$server_log"
}

setup_https() {
    local choice=${NOTESHARE_PLUS_HTTPS:-}
    local host=${NOTESHARE_PLUS_HOST:-}
    local email=${NOTESHARE_PLUS_EMAIL:-}
    local prepare=prepare
    local pending
    https=no
    ca_certificate=
    if [ -z "$choice" ] && [ "$interactive" = yes ]; then
        printf '\n'
        if [ "$platform" = macos ]; then
            printf '%s\n' 'HTTPS uses Docker Desktop 4.34+ with Enable host networking turned on.'
        fi
        select_option 'Choose HTTPS mode' 'Connection' 2 \
            L "Let's Encrypt" 'Public domain or IP · inbound ports 80 and 443' \
            S 'Self-signed' 'Localhost, internal name or private IP' \
            N 'Local HTTP' 'This computer only · default' \
            Q Exit 'Quit the installer'
        if [ "$answer" = Q ]; then cancel_installation; fi
        choice=$answer
    fi
    case "$choice" in
        ''|n|N|no|NO) return 0 ;;
        l|L|y|Y|yes|YES|letsencrypt) ;;
        s|S|self-signed) prepare=prepare-local ;;
        *) fail "Use letsencrypt, self-signed or no for NOTESHARE_PLUS_HTTPS." ;;
    esac
    if [ "$prepare" = prepare-local ]; then
        if [ -z "$host" ] && [ "$interactive" = yes ]; then
            ask '  Hostname or IP [localhost]: '
            host=$answer
        fi
        host=${host:-localhost}
    else
        if [ -z "$host" ] && [ "$interactive" = yes ]; then
            ask '  Public domain or public IP: '
            host=$answer
        fi
        if [ -z "$email" ] && [ "$interactive" = yes ]; then
            printf '%s\n' "Continuing requests a certificate under the Let's Encrypt subscriber agreement."
            ask '  Contact email: '
            email=$answer
        fi
        [ -n "$host" ] && [ -n "$email" ] ||
            fail "Provide NOTESHARE_PLUS_HOST and NOTESHARE_PLUS_EMAIL for Let's Encrypt."
    fi
    if [ "$SITE_PORT" -eq 80 ] || [ "$SITE_PORT" -eq 443 ]; then
        fail "Choose a backend SITE_PORT other than 80 or 443 for HTTPS."
    fi
    require_docker
    step "Preparing the HTTPS proxy on port 80"
    tls run --rm -T certbot "$prepare" -- "$host"
    tls up --detach --wait proxy
    [ "$(curl -fsS --noproxy '*' --max-time 5 http://127.0.0.1/.well-known/acme-challenge/noteshare-ready)" = 'NotesShare+ ACME' ] ||
        fail "The local proxy is unavailable. Check port 80 and Docker Desktop host networking."
    if [ "$prepare" = prepare-local ]; then
        step "Creating the local HTTPS certificate"
        tls run --rm -T certbot issue-local
        ca_certificate="$PWD/noteshare-local-ca.crt"
        pending=$(mktemp .notes-ca.XXXXXX)
        if ! tls run --rm -T certbot export-ca > "$pending" || ! grep -Fxq -- '-----BEGIN CERTIFICATE-----' "$pending"; then
            rm -f -- "$pending"
            fail "Could not export the local certificate authority."
        fi
        mv -f "$pending" "$ca_certificate"
    else
        step "Requesting the Let's Encrypt certificate"
        tls run --rm -T certbot issue -- "$email" ||
            fail "Certificate issuance failed. Check public DNS, firewall and port forwarding, then rerun."
    fi
    public_address=$(tls run --rm -T certbot address)
    JWT_COOKIE_SECURE=1
    https=yes
}

offer_ca_import() {
    [ -n "$ca_certificate" ] || return 0
    local choice=${NOTESHARE_PLUS_TRUST_CA:-}
    if [ -z "$choice" ] && [ "$interactive" = yes ]; then
        printf '%s\n' 'The local CA can be added to this machine’s system trust store. Administrator approval may be requested.'
        if ask '  Trust the NotesShare+ local CA on this machine? [y/N] '; then
            choice=$answer
        fi
    fi
    case "$choice" in
        ''|n|N|no|NO) return 0 ;;
        y|Y|yes|YES) ;;
        *) printf '%s\n' 'Use yes or no for NOTESHARE_PLUS_TRUST_CA. Keeping the exported certificate for manual import.' >&2; return 0 ;;
    esac
    if terminal sh deploy/https/trust-ca.sh "$ca_certificate"; then
        step 'NotesShare+ local CA is trusted on this machine'
    else
        printf '%s\n' 'Could not import the local CA. HTTPS is active and the certificate is available for manual import.' >&2
    fi
}

start_https() {
    [ "$https" = yes ] || return 0
    tls up --detach --wait renew
    tls run --rm -T certbot enable
    step "Waiting for the HTTPS listener on port 443"
    set --
    if [ -n "$ca_certificate" ]; then
        set -- --cacert "$ca_certificate"
    fi
    attempt=0
    while [ "$attempt" -lt 15 ]; do
        if [ "$(curl -fsS --noproxy '*' --max-time 3 "$@" --connect-to "$public_address:443:127.0.0.1:443" "https://$public_address/.well-known/noteshare-tls" 2>/dev/null)" = 'NotesShare+ TLS' ]; then
            offer_ca_import
            return
        fi
        attempt=$((attempt + 1))
        sleep 1
    done
    fail "The HTTPS listener could not be reached. Check port 443 and the proxy logs."
}

download_release_file() {
    local url=$1 output=$2 attempt
    for attempt in 1 2 3; do
        if curl -fsSL --connect-timeout 10 --max-time 180 "$url?download=$(date +%s)" -o "$output"; then
            return
        fi
        if [ "$attempt" -lt 3 ]; then sleep 2; fi
    done
    return 1
}

main() {
    [ "$#" -le 1 ] || fail "Pass only one installation method."
    gui=${NOTESHARE_PLUS_GUI:-no}
    if [ "$gui" = yes ]; then
        set +x
        IFS= read -r owner_credentials || fail "Missing first-owner input."
    fi
    interactive=no
    if [ -t 0 ] || { [ -t 1 ] && ( : </dev/tty ) 2>/dev/null; }; then
        exec 3<>/dev/tty
        interactive=yes
    fi
    banner
    choose_mode "${1:-}"
    command -v curl >/dev/null || fail "Install curl, then run this installer again."
    case $(uname -s) in
        Linux) platform=linux ;;
        Darwin) platform=macos ;;
        *) fail "Use the PowerShell installer on Windows." ;;
    esac
    if ! command -v git >/dev/null; then
        if [ "$platform" = linux ] && command -v apt-get >/dev/null; then
            terminal sudo apt-get update
            terminal sudo apt-get install -y git
        elif [ "$platform" = macos ] && command -v brew >/dev/null; then
            terminal brew install git
        else
            fail "Install Git, then run this installer again."
        fi
    fi
    if [ "$mode" = python ]; then
        python_bin=${PYTHON_BIN:-python3}
        if ! "$python_bin" -c 'import ensurepip, sys; sys.exit(sys.version_info < (3, 13))' 2>/dev/null; then
            if [ -z "${PYTHON_BIN:-}" ] && [ "$platform" = linux ] && command -v apt-cache >/dev/null &&
                apt-cache show python3.13-venv 2>/dev/null | grep -q '^Package: '; then
                terminal sudo apt-get update
                terminal sudo apt-get install -y python3.13 python3.13-venv
                python_bin=python3.13
            elif [ -z "${PYTHON_BIN:-}" ] && [ "$platform" = macos ] && command -v brew >/dev/null; then
                terminal brew install python@3.13
                python_bin="$(brew --prefix python@3.13)/bin/python3.13"
            else
                fail "Install Python 3.13 or later or choose a standalone method. Set PYTHON_BIN if needed."
            fi
        fi
        "$python_bin" -c 'import ensurepip, sys; sys.exit(sys.version_info < (3, 13))' ||
            fail "Python 3.13 or later with venv and ensurepip is required."
    fi

    step "Downloading the project from GitHub"
    repository_api=https://api.github.com/repositories/1364426687
    metadata=$(curl -fsSL "$repository_api")
    project_url=$(printf '%s\n' "$metadata" | sed -n 's/^[[:space:]]*"html_url": "\(https:\/\/github\.com\/Python-Nath\/[A-Za-z0-9._-]*\)",$/\1/p')
    [ -n "$project_url" ] || fail "Unable to resolve the GitHub project."
    root=${NOTESHARE_PLUS_HOME:-"$HOME/noteshare-plus"}
    if [ -e "$root" ]; then
        [ -d "$root/.git" ] || fail "The installation directory is already in use: $root"
        origin=$(git -C "$root" remote get-url origin)
        case "$origin" in
            "$project_url"|"$project_url.git"|https://github.com/Python-Nath/sharing-revisions-notes-site.git|git@github.com:Python-Nath/sharing-revisions-notes-site.git|git@github.com:Python-Nath/noteshare-plus.git) ;;
            *) fail "The installation directory belongs to another repository: $root" ;;
        esac
        [ "$(git -C "$root" branch --show-current)" = main ] || fail "Switch the existing NotesShare+ checkout to main first."
        [ -z "$(git -C "$root" status --porcelain --untracked-files=no)" ] || fail "The existing checkout has local changes."
        git -C "$root" pull --ff-only origin main
    else
        git clone --single-branch --branch main "$project_url.git" "$root"
    fi
    cd "$root"

    port_explicit=no
    if [ -n "${SITE_PORT:-}" ]; then port_explicit=yes; fi
    SITE_PORT=${SITE_PORT:-$(env_value SITE_PORT)}
    SITE_PORT=${SITE_PORT:-8000}
    JWT_COOKIE_SECURE=${JWT_COOKIE_SECURE:-$(env_value JWT_COOKIE_SECURE)}
    JWT_COOKIE_SECURE=${JWT_COOKIE_SECURE:-0}
    case "$SITE_PORT" in ''|*[!0-9]*) fail "SITE_PORT must be a TCP port." ;; esac
    [ "$SITE_PORT" -gt 0 ] && [ "$SITE_PORT" -le 65535 ] || fail "SITE_PORT must be between 1 and 65535."
    SITE_PORT=$((10#$SITE_PORT))
    case "$JWT_COOKIE_SECURE" in 0|1) ;; *) fail "JWT_COOKIE_SECURE must be 0 or 1." ;; esac
    export SITE_PORT JWT_COOKIE_SECURE
    if [ "$mode" = docker ]; then require_docker; fi
    select_site_port
    setup_https
    initialize_session_key
    save_environment
    if [ "$JWT_COOKIE_SECURE" = 1 ] && [ "$https" = no ]; then
        step "Keeping secure cookies enabled for the existing HTTPS setup."
    fi

    case "$mode" in
        python)
            step "Installing Python dependencies and initializing the owner"
            if [ "$gui" = yes ]; then
                initialize_owner "$python_bin" scripts/install-python.py --owner-stdin
            else
                initialize_owner "$python_bin" scripts/install-python.py --init-owner
            fi
            start_local_site env PYTHONPATH="$PWD" ./.venv/bin/python -u packaging/launcher.py
            return
            ;;
        docker)
            step "Building and starting the Docker deployment"
            if [ "$gui" != yes ] && [ "$platform" = linux ] && [ -d /run/systemd/system ] && command -v flock >/dev/null; then
                terminal sh init-server.sh --init-owner
            else
                docker build --tag noteshare-plus-local:initial .
                docker compose up --detach --wait --pull never site
                if [ "$gui" = yes ]; then
                    initialize_owner docker compose exec -T site flask --app app ensure-owner --credentials-stdin
                else
                    initialize_owner docker compose exec site flask --app app ensure-owner
                fi
            fi
            start_https
            open_when_ready || fail "No response from the Docker server on port $SITE_PORT yet. Run docker compose logs site."
            return
            ;;
    esac

    step "Downloading and verifying the standalone release"
    case $(uname -m) in
        x86_64|amd64) arch=x86_64 ;;
        arm64|aarch64) arch=arm64 ;;
        *) fail "No standalone archive for this architecture. Choose python." ;;
    esac
    [ "$platform" != linux ] || [ "$arch" = x86_64 ] || fail "Linux standalone archives target x86-64. Choose python for ARM."
    binary="noteshare-plus-$mode-$platform-$arch"
    archive="$binary.tar.gz"
    release=$(curl -fsSL --retry 3 "$repository_api/releases/latest")
    tag=$(printf '%s\n' "$release" | sed -n 's/^[[:space:]]*"tag_name": "\(v[0-9][0-9.]*\)",$/\1/p')
    [ -n "$tag" ] || fail "No versioned standalone release is available."
    base="$project_url/releases/download/$tag"
    scratch=$(mktemp -d)
    trap 'rm -rf -- "$scratch"' EXIT
    download_release_file "$base/$archive" "$scratch/$archive" ||
        fail "The $tag archive for $platform/$arch is temporarily unavailable: $archive. Try again or choose Python."
    download_release_file "$base/SHA256SUMS" "$scratch/SHA256SUMS" ||
        fail "The $tag SHA-256 manifest is temporarily unavailable. Try again later."
    expected=$(awk -v name="$archive" '$2 == name || $2 == "./" name { print $1 }' "$scratch/SHA256SUMS")
    if command -v sha256sum >/dev/null; then
        actual=$(sha256sum "$scratch/$archive" | awk '{ print $1 }')
    else
        actual=$(shasum -a 256 "$scratch/$archive" | awk '{ print $1 }')
    fi
    [ "$actual" = "$expected" ] || fail "SHA-256 verification failed for $archive."
    tar -xzf "$scratch/$archive" -C "$scratch" "$binary"
    NOTESHARE_PLUS_BIN_DIR="$PWD/bin" sh packaging/install-executable.sh "$scratch/$binary"
    rm -rf -- "$scratch"
    trap - EXIT
    if [ "$gui" = yes ]; then
        initialize_owner "./bin/$binary" --data-dir ./instance ensure-owner --credentials-stdin
    else
        initialize_owner "./bin/$binary" --data-dir ./instance ensure-owner
    fi
    start_local_site "./bin/$binary" --data-dir ./instance
}

show_address() {
    site_url=
    if [ "$https" = yes ]; then
        site_url="https://$public_address/accueil"
        step "Open $site_url"
        if [ -n "$ca_certificate" ]; then
            printf '  Local CA certificate for manual import or other devices:\n  %s\n' "$ca_certificate"
        fi
    elif [ "$JWT_COOKIE_SECURE" = 1 ]; then
        step "Open your existing HTTPS address. The backend is listening on port $SITE_PORT."
    else
        site_url="http://127.0.0.1:$SITE_PORT/accueil"
        step "Open $site_url"
    fi
    if [ "$gui" = yes ]; then
        printf 'NOTESHARE_PLUS_READY %s %s\n' "$SITE_PORT" "${site_url:-}"
    fi
    printf '%s\n' 'Sign in with the owner account to finish setup.'
}

main "$@"
