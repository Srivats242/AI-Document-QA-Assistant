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

## Before publishing a public demo

- Configure CORS and persistent index storage through environment variables.
- Keep API credentials server-side; never bundle them into the frontend.
- Use a separate index containing only public or authorized demo documents.
- Restrict document uploads/deletion and limit public question requests.
- Package the backend with its PDF/OCR runtime dependencies and model cache.
- Run backend/frontend tests, deploy, and verify the public demo against sample
  questions, citations, unsupported requests, and failure cases.

The current integration does not itself deploy the application or establish
production security or availability.
