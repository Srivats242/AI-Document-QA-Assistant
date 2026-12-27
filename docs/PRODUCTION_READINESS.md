# Production readiness

## Live answer retrieval

The `/ask` endpoint uses the configuration evaluated in the answer benchmark:
semantic retrieval, cross-encoder reranking, source-quality ranking, unique
document/page pairs, and query-aware context expansion. It defaults to 10
sources (up to 10), with at most 2,000 characters of indexed evidence per page.
Questions are limited to 2,000 characters. The sources returned to the client
are the same ordered passages supplied to the answer generator. The ordinary
search endpoints retain their existing behavior.

## Generation budget and provider failures

The live request budgets up to 5,000 estimated prompt tokens (including a
256-token framing allowance), with a 2,500-token completion limit. GPT-OSS
20B/120B use the Harmony tokenizer; unsupported model IDs or an unavailable
tokenizer use a conservative UTF-8 byte estimate. The tokenizer may need to
download its encoding on first use. These estimates are not a provider-side
quota guarantee.

When evidence does not fit, the API removes lower-ranked sources and may
shorten the last retained passage. Returned citations refer to the exact
ordered evidence supplied to the model. Production uses low reasoning effort
for GPT-OSS and a 30-second SDK timeout with automatic retries disabled;
empty or length-truncated responses fail rather than returning partial text.
The benchmark retains its original generation configuration.

Provider rate limits return HTTP 429 and forward a numeric Retry-After when
available. Provider timeouts return 504; connection failures and rejected
oversized provider requests return 503. Other provider errors return 502.
No upstream error body or credentials are returned to the client.

These per-request safeguards are not exact provider token accounting.
The production admission policy below additionally limits shared request
volume, but provider limits may also be consumed by other clients.

## Deployment configuration and persistent storage

For local development, retain the existing backend/.env and the default
`backend/chroma_db` directory. New settings are optional in development.
Relative database paths are resolved against the backend directory, not the
working directory. Restart the API after changing environment variables.

For a deployed API, configure these values in the hosting environment:

| Variable | Example | Purpose |
| --- | --- | --- |
| APP_ENV | production | Validate explicit production settings at startup |
| CORS_ALLOWED_ORIGINS | https://frontend.example.com | Comma-separated browser origins (HTTPS in production) |
| CHROMA_DB_PATH | /data/chroma | Absolute path on a writable persistent volume |
| GROQ_API_KEY | configured as a secret | Server-side provider credential |
| GROQ_MODEL | openai/gpt-oss-20b | Generation model |
| TESSDATA_PREFIX | /usr/share/tesseract-ocr/5/tessdata | Actual OCR language-data location on the host |

The frontend uses `NEXT_PUBLIC_API_URL` (see frontend/.env.example), which
must be set to the deployed backend HTTPS URL before building the frontend.
Only the URL is public; never place the Groq key in a NEXT_PUBLIC variable.

The storage directory is created if missing. Chroma persists extracted
passages, embeddings and page metadata in the `document_chunks` collection.
Changing the path selects a different index; it does not copy or migrate
existing documents or store original PDFs. Mount the host's persistent volume
at the configured path, and use a single backend process with the embedded
database until a multi-process deployment strategy is explicitly tested.
A normal ephemeral container directory is not sufficient to retain data across
redeployments. Production must use a separate approved document index rather
than the local default or benchmark index. Do not copy private documents into
a public demo. Keep storage paths outside Git or explicitly ignored.

The production configuration rejects missing origins, insecure origins,
relative or local-default storage paths, and missing provider credentials.
The exact host volume configuration and public deployment are not yet tested.
CORS is a browser policy, not authentication or access control.

## Public demo safeguards

When `APP_ENV=production`, all document mutation requests are rejected
at the backend before reading uploaded file content. The frontend checks
`GET /capabilities` and hides upload/delete controls unless the backend
explicitly reports that editing is available. Development still supports
the existing document management workflow. Production disables interactive
API documentation; CORS allows the configured frontend to read API errors.

Production POST bodies are capped at 16 KiB, including streamed JSON
requests. Search and AI questions have a 2,000-character limit.

### Shared rolling request quotas

| Operation | Per minute | Per rolling 24 hours |
| --- | ---: | ---: |
| AI answers (`/ask`) | 1 | 20 |
| Semantic search (`/search`, `/search/all`) | 12 | 300 |
| Document metadata and statistics | 60 | 1,000 |

The limiter is global across public visitors, rather than trusting client IP
or forwarded headers. SQLite records reservations atomically in
`CHROMA_DB_PATH/demo_usage.sqlite3`. Reservations survive restarts on the
persistent volume and are charged before expensive processing, including
failed or invalid requests that reach the admission check. Limit responses
return 429 and a Retry-After header. If usage recording fails, the API
returns 503 rather than bypassing the quota.

The AI limit conservatively reserves up to 20 attempts per day against the
current provider account's token allowance. It is not exact provider token
accounting and does not cover other clients sharing the provider key. It also
does not prevent one anonymous visitor from exhausting the shared allowance.
Use a dedicated demo provider key/account where practical, ingress request
size and connection/time limits, and host-level abuse controls. Keep the
single-backend deployment model; do not scale with independent quota files.

### Populate the demo safely

After the production environment and persistent mount are configured, stop
the API and run the seeding command from the backend directory on the host:

```bash
python -m seed_demo --sample
```

The command generates and indexes a two-page fictional library guide through
the existing PDF extraction, chunking and embedding pipeline. It requires
production configuration, only writes to the configured dedicated index, and
skips already indexed identical PDF content. No private local data or
benchmark database is copied. Example questions:

- How many books may a member borrow? (8 books, page 1)
- How long can a quiet study room be reserved? (2 hours per day, page 2)
- How many attendees can the digital skills workshop accommodate? (20, page 2)

To seed other PDFs, select specific files whose contents **and filenames** are
approved for public display:

```bash
python -m seed_demo --public-pdf /path/to/approved.pdf --confirm-public
```

All indexed text and filenames are available to anonymous visitors through
search and citations. Do not seed sensitive or unauthorized materials.
The tool does not determine whether a PDF is safe for publication; the
operator must review it first. Restart the API once seeding is complete.

## Docker packaging

The backend and frontend have separate Dockerfiles. The backend uses
Python 3.11, the project's pinned CPU-only PyTorch version, Tesseract/English
OCR data, one Uvicorn worker and a non-root runtime user. Its default mode
is production (explicit HTTPS origins and a provider key are required).
Chroma data, usage reservations and model/tokenizer caches are under
`/data`. Mount a writable persistent disk there, owned by UID/GID 10001,
before starting or seeding the deployed index. The frontend uses Node 22,
a multi-stage Next.js standalone build, a non-root runtime user and a
build-time `NEXT_PUBLIC_API_URL`. Both images include health checks.
Neither image copies local environment files, PDFs, database folders or
benchmark reports.

### Local Docker Desktop workflow

Use Docker Desktop with Linux containers. Stop existing local Uvicorn and
Next.js processes on ports 8000 and 3000. Keep the existing backend/.env
with the server-side Groq key; local Compose explicitly overrides the
machine-specific storage and OCR settings. From the repository root:

```powershell
docker compose build
docker compose up -d --wait --wait-timeout 600
docker compose ps
```

Open http://localhost:3000 for the frontend and
http://127.0.0.1:8000/health for the backend. The first build and start
download dependencies and model weights and can take several minutes or
longer. Upload an approved test PDF and confirm search, Q&A and page
citations. To see service logs:

```powershell
docker compose logs -f backend
```

Compose is **local-only**: it explicitly enables development mode for
uploads/deletion and publishes both ports on 127.0.0.1. Its named volume
starts empty, independent of the existing laptop index. Restart or bring
the services down without deleting indexed documents:

```powershell
docker compose down
docker compose up -d --wait --wait-timeout 600
```

Do not use `docker compose down -v` unless you intend to permanently
remove the local Docker index and model cache. Do not expose this local
Compose configuration publicly. Production requires a separate disk
containing only approved demo content.

### Cloud image configuration

For a provider-independent single-host stack, see the
[production Docker Compose guide](PRODUCTION_COMPOSE.md).

For cloud hosting, build the backend image using the backend directory as
build context, configure the environment described above and let the host
set PORT as needed. The backend defaults to production and must receive
the Groq key only at runtime. Mount persistent storage, seed the production
sample offline and start the service with one worker.

Build the frontend with the actual public backend HTTPS origin, for example:

```bash
docker build -t document-qa-frontend \
  --build-arg NEXT_PUBLIC_API_URL=https://api.example.com frontend
```

The browser calls that public URL, not the internal Docker service name.
Changing the public API URL requires rebuilding the frontend. Keep the
backend CORS setting aligned with the real frontend HTTPS origin. The
hosting provider must terminate HTTPS and enforce ingress limits.

The Container Smoke Test GitHub Actions workflow builds both images on
Docker-related changes (and can also be triggered manually), verifies the
local health endpoints and OCR, then seeds a separate production volume
and tests the read-only endpoints and retrieval. It uses a dummy provider
key, so it does not send GroqCloud requests. Run it manually after other
runtime changes if needed.

## Before publishing a public demo

- Keep API credentials server-side; never bundle them into the frontend.
- Use a separate index containing only public or authorized demo documents.
- Configure hosting ingress limits and monitor shared demo usage.
- Run backend/frontend tests, deploy, and verify the public demo against sample
  questions, citations, unsupported requests, and failure cases.

The current integration does not itself deploy the application or establish
production security or availability.
