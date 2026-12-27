# Production Docker Compose

The local `compose.yaml` stays unchanged. The separate production stack
uses read-only demo mode, one API worker, independent persistent storage,
restart policies, and bounded container logs. No cloud provider is required
to rehearse it.

## Configure and rehearse locally

From the repository root, with Docker Desktop running, use PowerShell:

```powershell
Copy-Item production.env.example .env.production
```

Edit the ignored `.env.production` file. For a smoke test only, leave the
example hostnames and set `GROQ_API_KEY=smoke-test-no-provider-calls`.
Do not submit questions to the LLM using this dummy key.

```powershell
docker compose --env-file .env.production -f compose.production.yaml config --quiet
docker compose --env-file .env.production -f compose.production.yaml build
docker compose --env-file .env.production -f compose.production.yaml run --rm --no-deps backend python -m seed_demo --sample
docker compose --env-file .env.production -f compose.production.yaml up -d --wait --wait-timeout 600
docker compose --env-file .env.production -f compose.production.yaml ps
Invoke-RestMethod http://127.0.0.1:18000/health
Invoke-RestMethod http://127.0.0.1:18000/capabilities
Invoke-RestMethod http://127.0.0.1:18000/documents
```

Expect healthy containers, read-only demo capability, and the fictional
library sample. The frontend responds on http://127.0.0.1:13000, but
its browser API calls will not work with the example HTTPS hostnames.
This rehearsal verifies the containers, not public browser-to-API connectivity.

Seed only while the API is stopped. Re-running the sample seed is
idempotent. The production volume is separate from the local development
volume; it holds the vector index, model caches and persistent demo state.

To stop the production stack while preserving its data:

```powershell
docker compose --env-file .env.production -f compose.production.yaml down
```

Do not use `down -v` on a real deployment: it deletes the named volume.

## Deploy after choosing infrastructure

For repeatable Linux releases, use the [release automation guide](RELEASE_AUTOMATION.md).
Once a stack is managed by those scripts, use its recorded image tags and
Compose template instead of the default-tag manual commands on this page.

- Set real frontend and API hostnames (without scheme, port, or path)
  in `.env.production` and set a real Groq API key on the host only.
  Keep the file out of Git; restrict its permissions on the server.
- The backend allows the exact configured frontend HTTPS origin.
  The frontend API URL is embedded at build time; rebuild its image
  when the API hostname changes.
- Configure a host reverse proxy or equivalent hosting layer with valid
  HTTPS certificates. Route the frontend hostname to 127.0.0.1:13000
  and the API hostname to 127.0.0.1:18000. The Compose ports are deliberately
  loopback-only; do not expose them directly to the public internet.
- Build and verify the images for the selected CPU architecture. The
  current CI runner is not proof of ARM64 compatibility or RAM capacity.
- Use the commands above to seed and start the stack, then test actual
  HTTPS connectivity, browser CORS, citations, and unsupported questions.
- Configure backups and deployment automation before treating this as a
  production service. A named Docker volume is not an off-host backup.

The container smoke workflow exercises both local and production Compose
stacks with a fictional sample and dummy key. It verifies read-only
safeguards and retrieval without calling Groq. It does not deploy publicly.
