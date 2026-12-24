# Production readiness

## Live answer retrieval

The `/ask` endpoint uses the configuration evaluated in the answer benchmark:
semantic retrieval, cross-encoder reranking, source-quality ranking, unique
document/page pairs, and query-aware context expansion. It defaults to 10
sources (up to 10), with at most 2,000 characters of indexed evidence per page.
Questions are limited to 2,000 characters. The sources returned to the client
are the same ordered passages supplied to the answer generator. The ordinary
search endpoints retain their existing behavior.

The character caps bound the amount of evidence but are not a model-token
budget. Provider quota failures and unsupported answers are still possible.

## Before publishing a public demo

- Add a model-aware request budget, explicit provider timeout and rate-limit handling.
- Configure CORS and persistent index storage through environment variables.
- Keep API credentials server-side; never bundle them into the frontend.
- Use a separate index containing only public or authorized demo documents.
- Restrict document uploads/deletion and limit public question requests.
- Package the backend with its PDF/OCR runtime dependencies and model cache.
- Run backend/frontend tests, deploy, and verify the public demo against sample
  questions, citations, unsupported requests, and failure cases.

The current integration does not itself deploy the application or establish
production security or availability.
