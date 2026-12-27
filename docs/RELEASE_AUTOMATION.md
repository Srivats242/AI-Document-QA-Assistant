# Single-host release automation

These Linux Bash scripts use the existing production Docker Compose
stack. They do not provision a server, configure HTTPS, manage backups
or create GitHub deployments. Use a maintenance window: recreating
containers can interrupt service.

## Prerequisites

- Docker Engine and Compose v2 with `up --wait --pull never`, Bash,
  Git, curl, Python 3 and `flock` (util-linux).
- A clean checkout of the tested commit on main, with the ignored
  `.env.production` configured. Use only public approved demo data.
- A verified volume backup and compatibility review before upgrading an
  existing deployment. An image rollback cannot undo data migrations.
- Keep one operator/state directory and one production stack per Docker host.
  Do not mix managed release commands with manual Compose activation.

For an existing manually started stack, take a backup and remove its
containers using the original Compose command with `down` (never
`down -v`). The first managed release refuses to adopt running or stopped
unmanaged containers. The existing default production volume is reused.
An external recovery volume override is not supported by these scripts;
complete a deliberate storage migration before using them.

## Deploy

From the repository root on the Linux host:

```bash
# First release with the fictional sample (only if desired):
bash scripts/deploy.sh --seed-sample

# Subsequent releases, or first release with an already seeded volume:
bash scripts/deploy.sh

# Inspect release metadata:
bash scripts/deploy.sh --status
```

Use one of the first two commands, not both for a first release. Do not
add `--seed-sample` when updating an existing managed release. The
script builds both images using a unique release tag containing the
commit prefix and UTC timestamp. It keeps the previously tagged images,
records their exact image IDs and saves the unresolved Compose template
for each release. It starts the candidate only after its build and
configuration succeed and verifies both local health endpoints and
read-only mode. It does not call Groq or verify public TLS, browser
connectivity or answer correctness; follow [the deployment checklist](DEPLOYMENT_CHECKLIST.md)
before reopening traffic.

The state is stored outside Git in
`$HOME/.local/state/document-qa-production` (override with the absolute
`DOCUMENT_QA_RELEASE_STATE_DIR` path). Reuse the same operator account
and state location for every release. The three lines of `state` are
current verified release, previous verified release and pending
activation; `-` means absent. The script uses an exclusive lock so two
script operations cannot run concurrently. Protect this directory and
back up release metadata and image artifacts separately from the data.
Do not prune images needed for recovery. Never include credentials in
the state directory or commit them to Git.

If the build fails, existing containers are not intentionally changed.
If activation or health checking fails, the last verified release remains
recorded and the candidate is marked pending; it may be partly running.
Keep ingress in maintenance mode and run rollback. Repeated deployments
are blocked until pending state is resolved. If no verified release
exists yet, rollback stops/removes the first failed stack without
removing data, allowing a new deployment attempt.

## Roll back

```bash
bash scripts/rollback.sh
bash scripts/deploy.sh --status
```

If a candidate failed, rollback restores the last verified release.
Otherwise it selects the previous successful release. It validates
recorded image IDs and the saved Compose template, recreates containers
without rebuilding/pulling and reruns local health and read-only checks.
Rollback success swaps the current/previous entries; failure leaves a
pending marker and does not claim recovery. If a rollback itself fails
or is interrupted, running it again attempts the last verified release.
Investigate missing images, incompatible data, or configuration failures
rather than deleting persistent storage.

The scripts intentionally reject an origin/API hostname change while
an existing managed release must remain recoverable: the frontend's
API URL is compiled into its image. Plan hostname changes separately,
with a new baseline, backed-up state and confirmed maintenance access.
Other runtime environment changes (including key rotation) are not
rolled back, so maintain compatible configuration. The saved Compose
template preserves each release's service configuration, not secrets.
A release can only be restored if its images and data remain compatible.

## Inspect/backup a managed release

For a verified release with no pending activation, use the saved template
and tag when invoking operational Compose commands. For example:

```bash
STATE_DIR="${DOCUMENT_QA_RELEASE_STATE_DIR:-$HOME/.local/state/document-qa-production}"
release="$(sed -n '1p' "$STATE_DIR/state")"
pending="$(sed -n '3p' "$STATE_DIR/state")"
# Proceed only if release is a valid non-empty release and pending is "-".
export RELEASE_TAG="$release"
prod() {
  docker compose --project-name document-qa-production --project-directory "$PWD" \
    --env-file .env.production -f "$STATE_DIR/releases/$release/compose.production.yaml" "$@"
}
prod ps
```

For an offline backup, follow [the backup runbook](BACKUP_RECOVERY.md)
but substitute `prod stop` and `prod up -d --no-build --pull never --wait --wait-timeout 600`
for the manual Compose stop/start commands and use
`document-qa-backend:$release` for the backup helper image. Do not run
the base Compose file with the default `production` tag to restart a managed
release. Recovery to a new external volume requires a separate manual
recovery procedure; the current scripts do not automate that migration.

## Validation before public deployment

Run the lightweight offline regression suite:

```bash
python3 -m unittest discover -s tests -p 'test_release_scripts.py' -v
```

The suite substitutes mocked Docker and HTTP commands. GitHub Actions
runs it on release-related changes. It verifies state transitions and
failure handling without running Docker or using provider credentials.
A real two-release/rollback rehearsal on the chosen Linux architecture
with the fictional sample and verified backups is still required.
