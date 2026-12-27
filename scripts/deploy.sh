#!/usr/bin/env bash
set -euo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/release_common.sh"

usage() {
    printf 'Usage: bash scripts/deploy.sh [--seed-sample | --status | --help]\n'
}
seed=false
case "${1:-}" in
    "") ;;
    --seed-sample) seed=true ;;
    --status) [[ $# == 1 ]] || die "Unexpected argument."; init_state; show_state; exit 0 ;;
    --help|-h) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
esac
[[ $# -le 1 ]] || die "Unexpected argument."
init_state
require_runtime
[[ "$pending" == "-" ]] || die "An activation is pending. Resolve it with rollback.sh first."
status="$(git -C "$ROOT" status --porcelain --untracked-files=normal)"
[[ -z "$status" ]] ||
    die "Commit or remove working-tree changes before deploying."
sha="$(git -C "$ROOT" rev-parse --verify HEAD)"
release="r-${sha:0:12}-$(date -u +%Y%m%dT%H%M%SZ)"
valid_release "$release" || die "Invalid release ID."
file="$ROOT/compose.production.yaml"
compose "$release" "$file" config --quiet
urls="$(public_endpoints "$release" "$file")"

if [[ "$current" == "-" ]]; then
    existing="$(compose "$release" "$file" ps -aq)"
    [[ -z "$existing" ]] || die "Unmanaged production containers exist. Stop/remove them without deleting volumes before first managed deployment."
else
    verify_release "$current" || die "Current release metadata/images/configuration are not recoverable."
    [[ "$seed" == false ]] || die "Seeding is only supported on the first managed deployment."
fi

dir="$STATE_DIR/releases/$release"
mkdir -- "$dir" || die "Release already exists. Retry in a moment."
cp -- "$file" "$dir/compose.production.yaml"
printf '%s\n' "$sha" > "$dir/commit"
printf '%s\n' "$urls" > "$dir/endpoints"

# Unique tags are never reused or overwritten by this script.
if docker image inspect "document-qa-backend:$release" >/dev/null 2>&1 ||
   docker image inspect "document-qa-frontend:$release" >/dev/null 2>&1; then
    die "Release image tags already exist."
fi
printf 'Building release %s (current containers remain running).\n' "$release"
compose "$release" "$dir/compose.production.yaml" build
backend="$(image_id "document-qa-backend:$release")"
frontend="$(image_id "document-qa-frontend:$release")"
printf '%s\n%s\n' "$backend" "$frontend" > "$dir/images"
verify_release "$release" || die "New release failed validation."

# Record pending before touching service containers. Interruptions leave a
# recoverable state rather than claiming an unverified release succeeded.
write_state "$current" "$previous" "$release"
if [[ "$seed" == true ]]; then
    compose "$release" "$dir/compose.production.yaml" run --rm --no-deps --pull never \
        backend python -m seed_demo --sample ||
        die "Seed failed. Run rollback.sh to clear the pending activation."
fi

if ! start_release "$release"; then
    die "Activation failed; last verified release is unchanged. Keep public traffic disabled and run rollback.sh."
fi
write_state "$release" "$current" -
printf 'Verified release %s is active. Previous: %s\n' "$release" "$current"
