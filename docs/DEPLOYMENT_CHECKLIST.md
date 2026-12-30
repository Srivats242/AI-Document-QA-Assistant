# Production deployment checklist

Use this checklist for every public release, regardless of the hosting
provider. Leave items unchecked until verified; container CI does not
constitute a successful public deployment.

## Before deploying

- [ ] Select a host with sufficient CPU, memory and persistent disk for
  the embedding model, reranker, OCR and vector index.
- [ ] Verify both Docker images build natively on the chosen CPU architecture.
- [ ] Confirm the hosting limits, cost controls and provider availability.
- [ ] Select a tested commit on `main`; record its SHA and the image versions.
- [ ] Confirm the backend tests and Container Smoke Test passed for that commit.
- [ ] Keep the previous deployable image versions available for rollback.
- [ ] Verify a recent backup and recovery procedure (see [backup guide](BACKUP_RECOVERY.md)).
- [ ] Configure the ignored `.env.production` from `production.env.example`
  with the real HTTPS hostnames and a server-side Groq key.
- [ ] Confirm the production index contains only approved public documents.
- [ ] Configure HTTPS certificates and DNS for the frontend and API.
- [ ] Restrict administrative access; expose only the required proxy ports
  to the public. Keep application ports 13000/18000 on loopback.
- [ ] Check the host has OS security updates, sufficient free disk and
  restricted access to secrets, logs and backups.

## Deploy and verify

Follow the [production Compose guide](PRODUCTION_COMPOSE.md). Use the
production Compose file, not the development stack.

- [ ] Validate Compose without printing the resolved secret environment.
- [ ] Build the frontend using the actual public HTTPS API hostname.
- [ ] Seed approved demo content only while the API is stopped, if needed.
- [ ] Start the stack and confirm both services are healthy.
- [ ] Check the public frontend loads and the API health endpoint responds.
- [ ] Verify the browser can reach the API over HTTPS without CORS errors.
- [ ] Confirm `GET /capabilities` reports `read_only_demo: true`.
- [ ] Confirm uploads and deletion are unavailable in the public demo.
- [ ] Ask an answerable sample question and verify the answer and page citation
  against the sample document.
- [ ] Ask a question outside the available evidence and check that the assistant
  declines or clearly qualifies unsupported information.
- [ ] Verify error handling and shared request limits without exhausting the
  actual provider quota. Use local/CI tests for controlled failure cases.
- [ ] Confirm a normal restart preserves the indexed sample.
- [ ] Review logs for unexpected failures; redact secrets and sensitive text.

For the built-in sample, [run the verification CLI](VERIFY_DEMO.md) and
keep the receipt with the release record. A basic check uses no generation quota.

## After deployment

- [ ] Record timestamp, commit SHA, public URLs and verification results.
- [ ] Monitor uptime, CPU, memory, disk usage and Groq quota consumption.
- [ ] Confirm backups are retained outside the host and accessible for recovery.
- [ ] Publish the verified live demo link and current screenshots in the README.

## If validation fails

Do not announce a successful release. Keep public access disabled or return
the proxy to a maintenance response. Follow the [troubleshooting guide](PRODUCTION_TROUBLESHOOTING.md).
If a release is responsible, restore the previous known-good application
images and verify compatibility with the current stored data. If data
migration occurred, follow the backup/recovery plan rather than assuming
that an application rollback can undo it. Never use `docker compose down -v`
as a routine deployment or rollback step.

Future automation should perform these checks and record the deployment
result in the GitHub production environment. This checklist does not itself
deploy the application.
