# Initial End-to-End RAG Answer Evaluation

## Configuration

- Dataset split: Development
- Sampling: Balanced across six document categories
- Questions: 6
- Question difficulty: Easy
- Retrieval strategy: Full
- Retrieval limit: 10 unique pages
- Indexed documents: 25
- Indexed chunks: 19,570
- Embedding model: all-MiniLM-L6-v2
- Generation model: openai/gpt-oss-20b

## Baseline Results

| Metric | Result |
|---|---:|
| Questions processed | 6/6 |
| Generated answers | 6 |
| Skipped generations | 0 |
| Retrieval hit rate | 83.33% |
| Citation coverage | 33.33% |
| Citation validity rate | 100.00% |
| Average citation precision | 0.00% |
| Average citation recall | 0.00% |
| Preliminary answer correctness | 66.67% |
| Average retrieval latency | 5042.35 ms |
| Average generation latency | 4667.86 ms |
| Average total latency | 9710.21 ms |

## Preliminary Correctness Assessment

| Question | Category | Assessment |
|---|---|---|
| Q001 | Government | Correct |
| Q006 | Academic | Correct |
| Q011 | Technical | Abstained |
| Q016 | Financial | Correct (rounded) |
| Q021 | Educational | Incorrect |
| Q026 | Scanned | Correct |

## Findings

- All six questions were successfully processed.
- Both JSON and CSV reports were generated.
- Four answers matched the expected information, accepting
  reasonable rounding for the financial question.
- One answer abstained and one failed to provide the requested
  definition.
- Only two answers contained recognized numbered citations.
- Both recognized citations were within the available source range.
- Neither recognized citation matched an annotated relevant page.
- Some generated answers displayed unusual characters that require
  investigation for encoding or citation formatting issues.

## Next Steps

1. Investigate citation formatting and character encoding.
2. Inspect retrieved evidence for unsuccessful answers.
3. Improve answer generation and citation reliability.
4. Repeat the same development experiment for comparison.
5. Complete development and held-out answer evaluations.

## Limitations

This is a preliminary development experiment with six easy
questions, not a comprehensive assessment of answer quality.

Correctness was assessed against expected answers. Claim-level
grounding has not yet been verified against original passages.

Relevant page annotations may not include all valid evidence.
Citation validity measures reference numbering, not factual accuracy.
