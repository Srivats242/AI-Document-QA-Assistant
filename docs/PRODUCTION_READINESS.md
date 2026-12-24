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

These per-request safeguards do not enforce shared organization-wide
per-minute or daily limits across concurrent users. Public request admission
controls and quotas are still needed before deployment.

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

## Before publishing a public demo

- Keep API credentials server-side; never bundle them into the frontend.
- Use a separate index containing only public or authorized demo documents.
- Restrict document uploads/deletion and limit public question requests.
- Package the backend with its PDF/OCR runtime dependencies and model cache.
- Run backend/frontend tests, deploy, and verify the public demo against sample
  questions, citations, unsupported requests, and failure cases.

The current integration does not itself deploy the application or establish
production security or availability.
