# Production troubleshooting

These commands assume the repository root, Docker Compose v2, and the
separate production configuration described in [PRODUCTION_COMPOSE.md](PRODUCTION_COMPOSE.md).
They do not require resetting the persistent volume.

## Initial diagnostics

Run on the Docker host (PowerShell or Bash):

```sh
docker compose --env-file .env.production -f compose.production.yaml config --quiet
docker compose --env-file .env.production -f compose.production.yaml ps -a
docker compose --env-file .env.production -f compose.production.yaml logs --tail=100 backend
docker compose --env-file .env.production -f compose.production.yaml logs --tail=100 frontend
docker stats --no-stream
docker system df
```

Check `http://127.0.0.1:18000/health` and
`http://127.0.0.1:13000/` from the host, then check the real public HTTPS
URLs separately. In Windows PowerShell use `Invoke-RestMethod` for API
JSON or `Invoke-WebRequest` for the frontend. A local healthy response does
not prove public DNS, TLS, proxy routing or browser access is working.

Do not share unredacted logs, resolved configuration, environment files,
authorization headers or document passages.

## Common problems

| Symptom | What to check |
| --- | --- |
| Configuration fails before starting | Check required variables in `.env.production`, HTTPS origin format and the backend's startup log. Never print the secret key. |
| Backend remains unhealthy | First startup can download model/tokenizer files. Check network access, free disk, RAM and logs; verify the host architecture supports the built image. |
| Host port already in use | Check whether another process is using 18000 or 13000; retain loopback-only bindings and align proxy routes if ports must change. |
| Public site fails but local health works | Check DNS, certificate validity, host firewall and proxy routes to the loopback ports. |
| Browser CORS or mixed-content error | Confirm `PRODUCTION_FRONTEND_HOST` exactly matches the HTTPS frontend origin; confirm `PRODUCTION_API_HOST` points to the HTTPS API. Restart the backend after config changes and rebuild the frontend after API URL changes. |
| No documents or search results | Check `/documents` and the production volume mount. Confirm sample seeding completed. Do not substitute a private development or benchmark database. |
| HTTP 403 on upload/delete | Expected for public read-only mode; check `/capabilities`. Do not enable editing to fix this. |
| HTTP 413 or 422 | Check request size and question/limit validation. Use smaller input; do not bypass production bounds. |
| HTTP 429 on question answering | Either the shared demo quota or provider quota may be exhausted. Respect Retry-After if present, and check Groq usage privately. Do not reset the usage database or retry repeatedly. |
| HTTP 502, 503 or 504 | Inspect backend logs for provider errors, rejected requests, connectivity issues or timeouts. Check provider status and credentials privately, then retry only when appropriate. |
| Storage permission errors | Confirm the intended volume is mounted at `/data` and the backend user (UID/GID 10001) has access. Do not use world-writable permissions. |

## Safe restart

```sh
docker compose --env-file .env.production -f compose.production.yaml restart
docker compose --env-file .env.production -f compose.production.yaml ps
```

A restart is suitable for transient process issues. For changed environment
variables, recreate containers with `up -d --wait --wait-timeout 600`.
For changed frontend API hostname, build the frontend first. Recheck health,
read-only mode and sample retrieval after the change.

If the issue persists, preserve the data and diagnostic evidence. Consult
[BACKUP_RECOVERY.md](BACKUP_RECOVERY.md) before destructive operations or
state recovery. Never delete the production volume to clear an error.
