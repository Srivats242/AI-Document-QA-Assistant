# AI Document Q&A Assistant

**[Open Document Q&A](https://srivats242.github.io/AI-Document-QA-Assistant/)** · No sign-in or API key required

Try **How much does color printing cost?** with the library guide, then follow the page citation. Or choose your own PDF. The first file replaces the sample. English OCR runs automatically on scanned pages, and you can force it on every page for mixed documents.

The live app runs PDF.js, Tesseract, MiniLM search and FLAN-T5 Small generation in your browser. Refreshing clears the library. Use a current desktop browser and allow about 140 MB for the first AI question, plus OCR files for scans. Files can be up to 10 MB and 30 pages each, with a combined 300-passage limit. Check generated answers against the sources.

The separate server edition below uses persistent storage, cross-encoder reranking and GroqCloud.

A full-stack **retrieval-augmented generation (RAG)** application that turns PDF documents into a searchable knowledge base and produces natural-language answers with clickable, page-level citations.

[![Backend Unit Tests](https://github.com/Srivats242/AI-Document-QA-Assistant/actions/workflows/backend-tests.yml/badge.svg)](https://github.com/Srivats242/AI-Document-QA-Assistant/actions/workflows/backend-tests.yml)

**Python · FastAPI · Next.js · TypeScript · ChromaDB · Sentence Transformers · GroqCloud · PyMuPDF · Tesseract**

## Try a scan in under a minute

[Download the one-page sample scan](docs/screenshots/Observatory.pdf). Choose the PDF in the live app. The OCR status should report one processed page. Ask **Where is the observatory located?** The browser run below returned **Cedar Park**. Follow citation **[1]** to read the supporting sentence on page 1. Try **When does the night tour start?** in search to locate **7 PM**.

| PDF import and OCR | Generated answer and evidence |
| --- | --- |
| ![OCR processed the image-only Observatory PDF](docs/screenshots/upload.png) | ![Cedar Park answer with its page-one source](docs/screenshots/answer.png) |

These screenshots come from a local production build of the browser edition. The same scan and answer were verified in Chrome Incognito on the public site.

## Highlights

- Upload, index, search and delete PDFs from an interactive dashboard.
- Extract text from PDFs, with OCR fallback for empty or detected corrupted text.
- Use SHA-256 fingerprints to skip duplicate uploads before expensive text extraction.
- Retrieve passages with dense vector similarity, cross-encoder reranking and source-quality adjustment.
- Generate document-grounded answers with GroqCloud and clickable numbered citations.
- Evaluate retrieval and generation separately with reproducible benchmarks and checkpointed answer runs.

## Architecture

### Browser edition

~~~mermaid
flowchart LR
    A[PDF.js] --> B{Enough text?}
    B -->|No or forced OCR| C[Tesseract]
    C --> D[Page passages in memory]
    B -->|Yes| D
    D --> E[MiniLM similarity search]
    Q[Question] --> E
    E --> F{Evidence above threshold?}
    F -->|No| G[Insufficient evidence]
    F -->|Yes| H[FLAN-T5 Small]
    H --> I[Draft with page links]
~~~

The browser keeps up to two passages with cosine similarity of at least 0.28 and within 0.06 of the best match. If none qualify, it skips generation. The source links identify context, so a plausible answer can still be incorrect. OCR mistakes and short questions can also affect retrieval. Verify names and numbers in the original PDF.

### Server edition

```mermaid
flowchart TD
    UI["Next.js dashboard"] -->|"PDF upload"| API["FastAPI"]
    API --> V["Validate PDF and check SHA-256"]
    V --> E["PyMuPDF extraction / OCR fallback"]
    E --> C["Clean and chunk text"]
    C --> M["MiniLM embeddings"]
    M --> DB[("ChromaDB: vectors, text and page metadata")]
    UI -->|"Question"| Q["FastAPI /ask"]
    Q --> QE["Embed question"]
    QE --> S["Semantic retrieval"]
    DB --> S
    S --> R["Cross-encoder reranking and source-quality adjustment"]
    R --> P["Grounded prompt with numbered passages"]
    P --> L["GroqCloud LLM"]
    L --> N["Normalize citations"]
    N --> A["Answer and source passages"]
    R --> A
    A --> UI
```

The production API retrieves ranked chunks. The separate benchmark pipeline additionally supports unique-page ranking and query-aware context expansion; those settings are not automatically enabled in the production API.

## Example questions and source citations

These are expected answers adapted from the annotated development dataset, not newly generated live results. Citation numbers depend on retrieval order.

| Question | Expected response | Annotated source |
| --- | --- | --- |
| What are the four core functions of the NIST AI Risk Management Framework? | GOVERN, MAP, MEASURE and MANAGE. | NIST AI RMF 1.0, PDF page 8 |
| What are the two sub-layers in each encoder layer of the original Transformer? | Multi-head self-attention and a position-wise feed-forward network. | Attention Is All You Need, PDF page 3 |
| Why is scaled dot-product attention divided by the square root of key dimension? | The scaling helps prevent large dot products from pushing softmax into regions with small gradients. | Attention Is All You Need, PDF page 4 |
| What is the capital of Mars? (unrelated to these PDFs) | The uploaded documents do not provide sufficient evidence to answer. | No supporting source expected |

For example, an answer may read: **The four functions are GOVERN, MAP, MEASURE and MANAGE [1].** The source card for `[1]` should identify the NIST PDF, page and supporting passage. Clicking a valid citation scrolls to and highlights its corresponding source card. A citation is a pointer to evidence, not proof that every claim is correct.

See the [annotated dataset](backend/evaluation/datasets/benchmark.json) and [demo walkthrough](docs/DEMO.md).

## Grounding and failure handling

- The prompt restricts answers to retrieved passages and asks the model to abstain when evidence is insufficient.
- Instructions distinguish countries, time periods, actors, numerical units and claims from intentions, and require citations immediately after supported claims.
- Alternative citation formats are normalized; the frontend links only references that match returned source cards.
- Empty model responses receive one bounded retry. API generation failures return HTTP 502; missing retrieved passages return HTTP 404.
- Retrieved document content is treated as evidence rather than instructions.

These measures reduce risk but do not guarantee factual accuracy, citation entailment or prompt-injection resistance. Semantic retrieval can produce irrelevant passages, and there is no independent claim-level verifier or calibrated abstention threshold. See [known limitations](backend/evaluation/LIMITATIONS.md).

## Evaluation results

### Retrieval benchmark

The isolated benchmark contains 25 PDFs, 19,570 indexed chunks and 80 annotated questions across six document categories (30 development and 50 held-out).

Held-out results at k=10 (50 questions):

| Metric | Vector only | Cross-encoder reranking | Full pipeline |
| --- | ---: | ---: | ---: |
| Hit rate | 88% | 92% | 92% |
| Annotated-page recall | 87% | 90% | 90% |
| MRR | 0.5366 | 0.7210 | 0.7210 |
| nDCG | 0.6190 | 0.7641 | 0.7641 |

Reranking achieved a **23.45% relative improvement in nDCG** over vector-only retrieval on this split. Retrieval hit rate is not answer accuracy.

![Held-out retrieval quality comparison](backend/evaluation/results/retrieval_quality.png)

See the [benchmark methodology and complete results](backend/evaluation/README.md) for latency, split design and limitations.

### Full answer-generation benchmark

The final development and held-out answer evaluations processed all 80 questions
with the full benchmark retriever and query-aware context expansion.

| Metric | Development (30) | Held-out (50) |
| --- | ---: | ---: |
| Final generated answers | 30/30 | 50/50 |
| Citation coverage | 100% | 100% |
| Citation validity | 100% | 100% |
| Mean annotated citation precision | 78.89% | 70.13% |
| Mean annotated citation recall | 88.33% | 83.00% |
| Provisional reference-answer agreement (strict) | 26/30 (86.67%) | 40/50 (80%) |
| Average total latency | 6.32 s | 11.76 s |

![Final answer citation metrics](backend/evaluation/results/answer_evaluation/citation_metrics.png)

The held-out evaluation recovered 21 failed generations using checkpointed
retry functionality, preserving 13 nonfailed rows. Final completion is not
first-attempt reliability. The reference-answer review is AI-assisted and
provisional; claim-level grounding has not been verified against cited
passages. Citation validity is not factual accuracy.

See the [final answer evaluation](backend/evaluation/FINAL_ANSWER_EVALUATION.md)
for per-question results, category analysis, limitations and recovery details.
Earlier development experiments are documented in
[answer experiments](backend/evaluation/ANSWER_EXPERIMENTS.md).

## Testing

A selected backend suite executed against commit `1a98a04` produced **309 passing tests** with **76% measured statement coverage** (982/1,291 statements). Vector-store interactions, external LLM requests and similar integration boundaries were mocked where specified by the tests; this is not a live end-to-end coverage claim.

[Execution details and reproducible coverage command](docs/TEST_RESULTS.md) · [GitHub Actions](https://github.com/Srivats242/AI-Document-QA-Assistant/actions)

## Run locally

Prerequisites: Python 3.11, Node.js, npm, a GroqCloud API key and optionally Tesseract with English language data for scanned/corrupted PDFs.

### Backend (Windows PowerShell)

```powershell
git clone https://github.com/Srivats242/AI-Document-QA-Assistant.git
cd AI-Document-QA-Assistant/backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` privately to supply your own `GROQ_API_KEY`. Leave the model at `openai/gpt-oss-20b` or choose a compatible model available to your account. Never commit the real key.

If OCR is installed, set the tessdata directory if needed:

```powershell
$env:TESSDATA_PREFIX = "C:\Program Files\Tesseract-OCR\tessdata"
python -m uvicorn main:app --reload
```

API: http://127.0.0.1:8000 · Swagger: http://127.0.0.1:8000/docs

### Frontend (another terminal, from repository root)

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. The frontend defaults to the local backend at port 8000; override it with `NEXT_PUBLIC_API_URL` if needed.

Upload a PDF (up to 10 MB), ask a question, and select a citation to inspect the supporting passage.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Application health |
| POST | `/upload` | Validate, extract and index a PDF |
| GET | `/documents` | List indexed documents |
| GET | `/documents/{document_id}` | Retrieve document metadata |
| DELETE | `/documents/{document_id}` | Delete indexed document |
| GET | `/stats` | Library statistics |
| POST | `/search` | Search one document |
| POST | `/search/all` | Search across documents |
| POST | `/ask` | Generate a grounded answer and numbered source passages |

## Project structure

```text
backend/
  main.py                 FastAPI endpoints
  pdf_extractor.py        PDF extraction and OCR fallback
  document_processor.py   Text chunking
  vector_store.py         ChromaDB storage and retrieval
  search_pipeline.py      Candidate retrieval and ranking
  relevance_evaluator.py  Cross-encoder reranking
  rag_prompt.py           Grounding instructions
  answer_generator.py     GroqCloud generation and retries
  citation_utils.py       Citation normalization
  evaluation/             Benchmark datasets, runners and results
  tests/                  Automated tests
frontend/
  src/app/                Dashboard
  src/components/         AI answer and citation UI
  src/lib/api.ts          API client
docs/                     Demo and testing documentation
```

## Demo and deployment

GitHub Pages hosts the browser edition. See the [demo walkthrough](docs/DEMO.md) for build instructions and the separate FastAPI deployment checklist.

## Verifying a release

Use the [public verification guide](docs/VERIFY_DEMO.md) to record a deployment
check against the built-in Maple Library sample. Run the offline contracts with
**python -m unittest discover -s tests -p test_verify_demo.py** from the repository root.

With that sample indexed, choose an example search or type your own. In Ask AI,
press Ctrl or Command + Enter to request an answer. Select a citation to inspect
the source. **Save with sources** downloads a local text file with the question,
answer and retrieved passages. Treat the download as sensitive if the indexed
PDFs are private. **Stop waiting** ends the browser request and may still use quota.
