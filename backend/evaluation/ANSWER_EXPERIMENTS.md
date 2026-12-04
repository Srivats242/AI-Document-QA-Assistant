# RAG Answer Generation Development Experiments

## Objective

Evaluate whether page-level context expansion, query-aware
context selection, and stronger grounding instructions improve
document-based question answering.

## Experimental Configuration

- Indexed documents: 25
- Indexed chunks: 19,570
- Development sample: 6 questions across 6 document categories
- Retrieval depth: 10 unique pages
- Embedding model: all-MiniLM-L6-v2
- Reranker: ms-marco-MiniLM-L6-v2
- Generation model: openai/gpt-oss-20b
- Temperature: 0
- Expanded context budget: 2,000 characters per page

## Results

| Metric | Baseline | Context Expansion | Latest Pipeline |
|---|---:|---:|---:|
| Citation coverage | 83.33% | 100% | 100% |
| Citation validity | 100% | 100% | 100% |
| Citation precision | 41.67% | 58.33% | 66.67% |
| Citation recall | 50% | 66.67% | 75% |
| Strict answer correctness | 66.67% | 66.67% | 66.67% |
| Correct or partially correct | 66.67% | 83.33% | 83.33% |
| Average retrieval latency | 5.04s | 5.21s | 5.49s |
| Average generation latency | 4.67s | 21.34s | 22.81s |
| Average total latency | 9.71s | 26.55s | 28.30s |

Baseline citation metrics were recalculated after normalizing
alternative citation formats.

## Individual Answer Results

| Question | Baseline | Context Expansion | Latest Pipeline |
|---|---|---|---|
| Q001 | Correct | Correct | Correct |
| Q006 | Correct | Correct | Correct |
| Q011 | Abstained | Correct | Partial |
| Q016 | Correct | Incorrect | Incorrect |
| Q021 | Incorrect | Partial | Correct |
| Q026 | Correct | Correct | Correct |

## Findings

- Page-level expansion recovered evidence that was missing
  from individual retrieved chunks.
- Query-aware expansion helped recover relevant definitions
  from distant chunks on the same page.
- Citation precision improved by 60% relative to the baseline.
- Citation recall improved by 50% relative to the baseline.
- Strict factual correctness remained unchanged.
- Numerical interpretation and HTTP protocol abstraction
  remained challenging for the generation model.
- A bounded retry recovered an empty generation response
  during the latest experiment.
- All six questions completed without final generation failures.

## Limitations

- The development sample contains only six easy questions.
- Results are descriptive and not statistically conclusive.
- Multiple pipeline changes prevent attribution of improvements
  to a single component.
- Citation relevance is measured against annotated pages,
  not exhaustive claim-level evidence.
- Correctness grades are preliminary manual assessments.
- Generation latency is affected by model processing,
  retries, API conditions, and context length.
- Character-based context budgeting does not guarantee
  compliance with token-based API limits.

## Next Steps

Freeze the retrieval and prompt configuration, improve
benchmark execution reliability, and evaluate the complete
development and held-out question sets.
