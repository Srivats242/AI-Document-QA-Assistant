#!/usr/bin/env bash
# Shared functions for the single-host production release scripts.
set -euo pipefail
umask 077

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
STATE_DIR="${DOCUMENT_QA_RELEASE_STATE_DIR:-$HOME/.local/state/document-qa-production}"
ENV_FILE="$ROOT/.env.production"
PROJECT=document-qa-production

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

valid_release() {
    [[ "$1" == "-" || "$1" =~ ^r-[0-9a-f]{12}-[0-9]{8}T[0-9]{6}Z$ ]]
}

init_state() {
    [[ "$STATE_DIR" == /* ]] || die "Release state directory must be absolute."
    command -v flock >/dev/null || die "flock is required."
    mkdir -p -- "$STATE_DIR/releases"
    chmod 700 -- "$STATE_DIR" "$STATE_DIR/releases"
    exec 9>"$STATE_DIR/lock"
    flock -n 9 || die "Another release operation is in progress."
    current=- previous=- pending=-
    if [[ -f "$STATE_DIR/state" ]]; then
        local -a saved
        mapfile -t saved < "$STATE_DIR/state"
        [[ ${#saved[@]} == 3 ]] || die "Invalid release state."
        current="${saved[0]}" previous="${saved[1]}" pending="${saved[2]}"
        valid_release "$current" && valid_release "$previous" && valid_release "$pending" ||
            die "Invalid stored release identifier."
        [[ "$current" != "-" || "$previous" == "-" ]] || die "Invalid release history."
        [[ "$previous" == "-" || "$current" != "$previous" ]] || die "Duplicate release history."
    fi
}

write_state() {
    local temp
    temp="$(mktemp "$STATE_DIR/.state.XXXXXX")"
    printf '%s\n' "$1" "$2" "$3" > "$temp"
    mv -f -- "$temp" "$STATE_DIR/state"
}

require_runtime() {
    [[ -f "$ENV_FILE" ]] || die "Missing .env.production; configure it from production.env.example."
    command -v docker >/dev/null || die "Docker is required."
    command -v curl >/dev/null || die "curl is required."
    command -v python3 >/dev/null || die "python3 is required."
    docker compose version >/dev/null || die "Docker Compose v2 is required."
    docker info >/dev/null || die "Docker daemon is not accessible."
}

compose() {
    local release="$1" file="$2"
    shift 2
    RELEASE_TAG="$release" docker compose --project-name "$PROJECT" \
        --project-directory "$ROOT" --env-file "$ENV_FILE" -f "$file" "$@"
}

release_file() { printf '%s/releases/%s/compose.production.yaml\n' "$STATE_DIR" "$1"; }
image_id() { docker image inspect --format '{{.Id}}' "$1"; }

# Only non-secret public URL settings are written to state. Never log
# the resolved Compose configuration, which includes the Groq key.
public_endpoints() {
    compose "$1" "$2" config --format json | python3 -c '
import json, sys
from urllib.parse import urlsplit
cfg = json.load(sys.stdin)
services = cfg["services"]
urls = [
    services["backend"]["environment"]["CORS_ALLOWED_ORIGINS"],
    services["frontend"]["build"]["args"]["NEXT_PUBLIC_API_URL"],
]
for url in urls:
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.netloc != p.hostname or p.path or p.query or p.fragment:
        raise SystemExit("Configure valid lowercase HTTPS hostnames without port or path.")
print(json.dumps(urls))
'
}

verify_release() {
    local release="$1" dir="$STATE_DIR/releases/$1" file urls backend frontend
    valid_release "$release" && [[ "$release" != "-" ]] || return 1
    file="$(release_file "$release")"
    [[ -f "$file" && -f "$dir/images" && -f "$dir/endpoints" ]] || {
        printf 'Missing release metadata for %s\n' "$release" >&2; return 1;
    }
    local -a ids
    mapfile -t ids < "$dir/images"
    [[ ${#ids[@]} == 2 ]] || return 1
    backend="$(image_id "document-qa-backend:$release")" || return 1
    frontend="$(image_id "document-qa-frontend:$release")" || return 1
    if [[ "$backend" != "${ids[0]}" || "$frontend" != "${ids[1]}" ]]; then
        printf 'Saved images do not match recorded IDs for %s\n' "$release" >&2
        return 1
    fi
    compose "$release" "$file" config --quiet || return 1
    urls="$(public_endpoints "$release" "$file")" || return 1
    if [[ "$urls" != "$(cat "$dir/endpoints")" ]]; then
        printf 'Public hostnames changed; restore compatible configuration before rollback.\n' >&2
        return 1
    fi
}

# --no-build and --pull never ensure a recovery never silently builds or
# downloads a different image. Compose reuses the same named volume.
start_release() {
    local release="$1" file
    file="$(release_file "$release")"
    verify_release "$release" || return 1
    compose "$release" "$file" up -d --no-build --pull never --wait --wait-timeout 600 || return 1
    curl -fsS --max-time 15 http://127.0.0.1:18000/health |
        python3 -c 'import json,sys; sys.exit(json.load(sys.stdin).get("status") != "healthy")' || return 1
    curl -fsS --max-time 15 http://127.0.0.1:18000/capabilities |
        python3 -c 'import json,sys; sys.exit(json.load(sys.stdin).get("read_only_demo") is not True)' || return 1
    curl -fsS --max-time 15 http://127.0.0.1:13000/ -o /dev/null || return 1
}

show_state() {
    printf 'Current:  %s\nPrevious: %s\nPending:  %s\n' "$current" "$previous" "$pending"
}
