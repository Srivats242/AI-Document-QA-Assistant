# Production backup and recovery

The production Compose project `document-qa-production` uses the named
volume `document-qa-production_production_qa_data` at `/data` inside the
backend. It contains the Chroma database, demo quota SQLite database and
model/tokenizer caches. A volume survives normal container replacement,
but it is not a backup against host failure or accidental deletion.

The following manual runbook is for a Linux Docker host using Bash. It
requires a maintenance window. Rehearse it with fictional sample data
before relying on it in production. These commands are not an automated
backup service.

**Managed releases:** the examples below assume the original manual Compose
stack and default image tags. If you use the deployment scripts, adapt the
stop/start commands and image reference as described in
[RELEASE_AUTOMATION.md](RELEASE_AUTOMATION.md#inspectbackup-a-managed-release).
Do not restart a managed deployment using the default image tag.

## Create an offline backup

From the repository root on the host, identify and inspect the actual
volume. Confirm it belongs to the production Compose project.

```bash
VOLUME=document-qa-production_production_qa_data
docker volume inspect "$VOLUME"
umask 077
BACKUP_DIR="$HOME/document-qa-backups"
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
ARCHIVE="$BACKUP_DIR/qa-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
```

The directory is outside the Git repository. Record the running release SHA
and backend image ID before stopping the application
(`git rev-parse HEAD` and `docker image inspect document-qa-backend:production`).
Keep the corresponding image version available for recovery.
Disable public traffic or enable a maintenance response at the proxy.

```bash
docker compose --env-file .env.production -f compose.production.yaml stop
docker ps --filter "volume=$VOLUME"
```

Proceed only when no running containers use the volume. Stopping the
backend avoids copying a changing SQLite or Chroma database.

```bash
docker run --rm --user 0:0 \
  --mount "type=volume,source=$VOLUME,target=/data,readonly" \
  document-qa-backend:production \
  tar --numeric-owner -czf - -C /data . > "$ARCHIVE"
```

Only if the archive command succeeds, verify readability and record a checksum:

```bash
tar -tzf "$ARCHIVE" > /dev/null
(cd "$BACKUP_DIR" && sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256")
docker compose --env-file .env.production -f compose.production.yaml up -d --wait --wait-timeout 600
```

If archiving fails, discard the partial archive and safely restart the
existing services after diagnosing the failure. Verify health before
reopening public traffic.

Store an encrypted copy of the archive and checksum off-host with
restricted access. Include the release identifier, image version and
backup date in separate recovery records. Store production configuration
and recoverable secrets separately in a secure location, not in Git.
Choose a retention schedule appropriate to available storage and test
recovery periodically. Never upload these archives as public GitHub
artifacts. The archive can contain indexed document text.

## Restore into a separate volume

Do not overwrite the current volume. Select the relevant archive and
verify its matching checksum first. Use only a trusted backup created by
the operator; do not extract untrusted archives.

```bash
(cd "$BACKUP_DIR" && sha256sum -c "$(basename "$ARCHIVE").sha256")
RECOVERY_VOLUME="document-qa-recovery-$(date -u +%Y%m%dT%H%M%SZ)"
export RECOVERY_VOLUME
```

Confirm the generated recovery volume name does not already exist, then
run the following only if checksum verification passed:

```bash
docker volume create "$RECOVERY_VOLUME"
docker run --rm -i --user 0:0 \
  --mount "type=volume,source=$RECOVERY_VOLUME,target=/data" \
  document-qa-backend:production \
  tar --numeric-owner -xzpf - -C /data < "$ARCHIVE"
```

Use the backend image compatible with the backup's Chroma format. The
restore preserves the numeric file owners needed by the non-root backend.
Keep the original volume untouched even if extraction fails.

For a recovery rehearsal, stop the live stack if running and keep public
traffic disabled. Use a separate Compose override, saved outside Git,
to select the restored volume:

```bash
cat > "$BACKUP_DIR/recovery.compose.yaml" <<'YAML'
volumes:
  production_qa_data:
    external: true
    name: ${RECOVERY_VOLUME:?Set RECOVERY_VOLUME}
YAML
docker compose --env-file .env.production -f compose.production.yaml \
  -f "$BACKUP_DIR/recovery.compose.yaml" config --quiet
docker compose --env-file .env.production -f compose.production.yaml \
  -f "$BACKUP_DIR/recovery.compose.yaml" up -d --wait --wait-timeout 600
```

Verify that both services are healthy, the read-only capability is still
enabled, the expected documents exist and sample retrieval returns
appropriate citations/source pages. Verify the quota state was restored;
an old snapshot may not contain admissions made after its creation, so
review provider usage before reopening traffic. For a full disaster
recovery, also confirm real HTTPS connectivity and one controlled answer
generation request. Document the observed downtime and recovery result.

For a rehearsal only, stop and remove the recovered containers without
removing volumes, then bring up the original stack:

```bash
docker compose --env-file .env.production -f compose.production.yaml \
  -f "$BACKUP_DIR/recovery.compose.yaml" down
docker compose --env-file .env.production -f compose.production.yaml up -d --wait --wait-timeout 600
```

For an actual recovery, retain the verified override and recovery volume
as the new deployment storage configuration; all future deploy commands
must use it until a deliberate migration is completed. Do not run the
base production file alone or delete the original volume inadvertently.
For application-only rollback, keep data intact and confirm compatibility
with the previous image. No backup is considered reliable until a restore
has been rehearsed successfully.
