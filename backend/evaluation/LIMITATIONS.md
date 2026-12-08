# Known Limitations and Future Improvements

## Retrieval

- Semantic retrieval may miss relevant passages containing
  exact numerical values or specialized terminology.
- Cross-encoder reranking improves retrieval quality but
  introduces additional processing latency.
- Page-level context expansion may introduce information
  that is unrelated to the question.

## Answer Generation

- Generated answers may misinterpret financial tables,
  numerical values, and technical definitions.
- Valid citations do not necessarily guarantee factual accuracy.
- External LLM inference introduces network dependencies
  and variable response times.

## Reliability

- Character-based context limits do not guarantee compliance
  with token-based API limits.
- Request pacing reduces but does not eliminate rate-limit errors.
- Checkpointing preserves completed benchmark results but
  does not automatically retry previously recorded failures.

## Evaluation

- Annotated relevant pages may not include every valid source.
- Manual correctness and grounding assessments involve
  subjective judgment.
- Synthetic scanned documents do not represent the full
  complexity of real-world scanned PDFs.

## Future Improvements

- Hybrid retrieval combining keyword and semantic search.
- Token-aware context budgeting.
- Improved financial table extraction and interpretation.
- Claim-level citation verification.
- Evaluation on a larger and more diverse document collection.
- Retrieval and inference latency optimization.

