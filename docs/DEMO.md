# Demo walkthrough

Use the real local application and a public, non-sensitive PDF so screenshots can be published without exposing personal files or API credentials.

## Capture actual screenshots

1. Start the backend and frontend using the root README.
2. Download [NIST AI RMF 1.0](https://nvlpubs.nist.gov/nistpubs/AI/NIST.AI.100-1.pdf).
3. Upload the PDF and wait for the success message. Capture the upload dashboard and indexed document library as `docs/screenshots/document-upload.png`.
4. Ask: **What are the four core functions of the NIST AI Risk Management Framework?**
5. Check the returned answer against the PDF. Capture the question, actual answer and source list as `docs/screenshots/question-answering.png`.
6. Click the citation supporting the four functions. Capture the highlighted source card as `docs/screenshots/source-citation.png`.

Expected answer: GOVERN, MAP, MEASURE and MANAGE. Citation labels can vary by search result order. If the actual response differs, retain the actual output and investigate rather than editing the screenshot.

Once the files exist, embed them in the root README with relative Markdown image paths. Do not publish fabricated or mock screenshots as live results.

## Unsupported-question demonstration

With only the NIST PDF indexed, ask an unrelated question, e.g. "What is the capital of Mars?" Expected behavior: an insufficient-evidence response, without an invented source. If retrieval returns no passages at all, the API returns 404. The prompt encourages abstention but it is not guaranteed.

## Public hosting checklist

A public demo is feasible in principle, but requires a hosting account and deployment configuration. The repository currently defaults to local development.

- Deploy the Next.js frontend with `NEXT_PUBLIC_API_URL` pointed at the HTTPS backend.
- Deploy FastAPI on a Python host with enough RAM for embedding and reranking models, persistent disk for ChromaDB, and Tesseract if OCR is offered.
- Configure the backend CORS allowlist to the exact HTTPS frontend origin.
- Set Groq credentials privately on the backend host, never in frontend environment variables or source control.
- Before granting public access, implement authentication or a read-only demo, isolated document storage, upload/rate limits, resource quotas and abuse controls. The current shared upload/delete library is not suitable for anonymous multi-user use.
- Seed a public sample PDF, verify upload (if enabled), answer generation, citation navigation and unsupported-question behavior, then add verified live URLs to the README.
- A recorded local walkthrough is an honest alternative until hosted access is ready.
