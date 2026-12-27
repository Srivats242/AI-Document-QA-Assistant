#!/usr/bin/env bash
set -euo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/release_common.sh"

case "${1:-}" in
    "") ;;
    --help|-h) printf 'Usage: bash scripts/rollback.sh\n'; exit 0 ;;
    *) die "Unexpected argument." ;;
esac
[[ $# == 0 ]] || die "Unexpected argument."
init_state
require_runtime

if [[ "$pending" != "-" ]]; then
    if [[ "$current" == "-" ]]; then
        # No successful first release exists. Remove only containers/network,
        # never volumes, so a later retry can reuse existing demo data.
        file="$(release_file "$pending")"
        [[ -f "$file" ]] || die "Pending release configuration missing."
        compose "$pending" "$file" down ||
            die "Could not stop first failed release; pending entry retained."
        write_state - - -
        printf 'Stopped first failed activation; no previous release existed. Data volume retained.\n'
        exit 0
    fi
    target="$current"
    next_previous="$previous"
else
    [[ "$previous" != "-" ]] || die "No previous verified release available."
    target="$previous"
    next_previous="$current"
fi

verify_release "$target" || die "Target release is not available. No containers changed."
# Mark the attempted rollback before activation so an interrupted rollback
# can be recovered by running this script again (toward last verified state).
write_state "$current" "$previous" "$target"
if ! start_release "$target"; then
    die "Recovery failed. Pending state retained; inspect host, images and data compatibility."
fi
write_state "$target" "$next_previous" -
printf 'Verified release %s is active. Previous: %s\n' "$target" "$next_previous"
