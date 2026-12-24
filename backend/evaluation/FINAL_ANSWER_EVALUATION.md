# Full RAG answer benchmark results

## Experiment configuration and scope

The final evaluation covers all 80 annotated questions (30 development,
50 held-out) against the shared index of 25 PDFs and 19,570 chunks.
Both reports use sequential sampling, full ranked retrieval, k=10 unique
pages, query-aware context expansion capped at 2,000 characters per page,
all-MiniLM-L6-v2 embeddings, and GroqCloud openai/gpt-oss-20b generation.
The generator uses temperature 0. This evaluates the benchmark configuration,
not the production API's current default chunk-level retrieval.

The development run used 60-second request pacing. The held-out run began
with 30-second pacing and was subsequently recovered at 60 seconds.
The source reports are the final JSON reports from experiment directories
`answers_20261216_003832_970731` and `answers_20261216_011355_969306`.
Question IDs, split, category, difficulty, expected answers, and citation
calculations were checked against the benchmark dataset and metric code.
The original and final checkpoint rows were compared to verify recovery.

## Automated results

| Metric | Development (30) | Held-out (50) | Combined (80) |
| --- | ---: | ---: | ---: |
| Final generated answers | 30/30 | 50/50 | 80/80 |
| Final generation failures | 0 | 0 | 0 |
| Annotated-page retrieval hit rate | 96.67% | 92.00% | 93.75% |
| Citation coverage | 100% | 100% | 100% |
| Citation validity | 100% | 100% | 100% |
| Mean citation precision | 78.89% | 70.13% | 73.42% |
| Mean citation recall | 88.33% | 83.00% | 85.00% |
| Mean retrieval latency | 3.79 s | 7.94 s | 6.39 s |
| Mean generation latency | 2.53 s | 3.82 s | 3.34 s |
| Mean total latency | 6.32 s | 11.76 s | 9.72 s |
| Median total latency | 6.27 s | 6.32 s | 6.27 s |
| P95 total latency (nearest rank) | 7.79 s | 41.51 s | 31.36 s |

![Citation metrics by split](results/answer_evaluation/citation_metrics.png)

Citation coverage is the share of questions with numbered citations.
Validity is the share of citation occurrences within the returned source
range. Precision and recall are question-level macro averages comparing
unique cited pages against annotated relevant pages; the combined metrics
weight each question equally. Retrieval hit rate requires at least one
annotated page in the retrieved set. These metrics measure different
properties and do not establish claim-level support.

Latency excludes warm-up and inter-question pacing, but includes the
processing and any SDK retries in the retained result. It does not include
earlier failed attempts that were replaced during recovery. The held-out
mean is influenced by a long tail: its median is close to development,
but its p95 is substantially higher. The runs occurred at different times
and API conditions and are not a controlled latency comparison.

## Recovery and reliability

The original held-out checkpoint contained 34 processed questions:
13 nonfailed, 20 RateLimitError failures, and one APIStatusError failure.
The final report preserves the 13 nonfailed rows exactly, replaces the
21 failed rows, and includes the 16 newly evaluated questions. All 50
final rows contain generated answers. This is **100% final completion,
not 100% first-attempt success**. Total provider attempts are unknown
because the reports do not count internal SDK retries. The original
checkpoint should be retained locally for auditing.

## Reference-answer review (provisional)

An AI-assisted reviewer compared each generated response with the
annotated reference answer. A correct rating means the essential facts
agree with the reference; partial means a material omission, incorrect
detail, or misleading technical elaboration. Ordinary numerical
rounding that preserves the requested magnitude was accepted and noted
(for example Q016, Q020, Q061). Incorrect would mean the central answer
does not match; abstained would mean no substantive answer. The reviewer
did not verify additional claims against cited page text and is not
an independent human evaluator. Results are provisional, and not a
verified hallucination or factual accuracy rate.

| Reference agreement | Development | Held-out | Combined |
| --- | ---: | ---: | ---: |
| Correct | 26/30 (86.67%) | 40/50 (80.00%) | 66/80 (82.50%) |
| Partial | 4 | 10 | 14 |
| Incorrect | 0 | 0 | 0 |
| Abstained | 0 | 0 | 0 |

Examples of partial responses:
- Q011: misses the HTTP control-data abstraction.
- Q042: conflates BERT's 15% token selection with masking every selected token.
- Q050: describes the residual-learning mechanism, but gives the incorrect
  network-depth comparison (34 vs 18 rather than 56 vs 20).
- Q060: misses time-sortable identifier/index locality as the central motivation.
- Q070: gives a broad mobility strategy explanation without the required
  long-term electricity/hydrogen versus near-term hybrid distinction.

Held-out hard questions had 3/9 correct ratings compared with 17/19
easy and 20/22 medium questions. These are descriptive counts on a small
dataset rather than statistically representative estimates.

## Category-level findings

![Held-out citation recall by category](results/answer_evaluation/category_recall.png)

| Held-out category | Questions | Citation precision | Citation recall | Reference-correct |
| --- | ---: | ---: | ---: | ---: |
| Academic | 10 | 66.67% | 95% | 7/10 |
| Educational | 5 | 100% | 100% | 5/5 |
| Financial | 10 | 50% | 55% | 6/10 |
| Government | 10 | 69% | 90% | 10/10 |
| Scanned | 5 | 100% | 100% | 5/5 |
| Technical | 10 | 65% | 75% | 7/10 |

Financial and technical questions are the clearest improvement areas.
The financial examples include adjacent-page evidence, rounding and
multi-part strategy questions; technical examples show definition and
specific-experiment errors. Scanned category results cover only one
synthetic held-out document and should not be generalized.

Nine questions (two development, seven held-out) cite no annotated
relevant page despite valid citation numbers. Six of these agree with
the reference answer (Q016, Q018, Q036, Q056, Q061, Q066), demonstrating
that answer agreement and citation relevance are different. Other pages
could contain the same facts; a zero recall value is not proof of
unsupported generation.

## Grounding audit and limitations

The exported reports contain retrieved/cited page identifiers, reference
answers and generated answers, but not the exact passage text sent to the
model. Claim-level grounding is therefore **not reviewed**. A proper
audit must compare material claims to supporting cited text, including
numbers, qualifiers, and additional claims. Page-level review of original
PDFs can evaluate whether cited pages support claims, but cannot recreate
the exact generation prompt. Do not claim a hallucination rate or
independent factual accuracy from the current results.

The dataset is small and manually annotated, the held-out questions share
an index with development questions, and the annotated pages may omit
other valid supporting pages. The reference-answer review is subjective
and not blinded. Any subsequent tuning informed by held-out examples
would require a new separate evaluation split for independent testing.

## Published artifacts

- [Aggregate metrics and configuration](results/answer_evaluation/summary.json)
- [Per-question metrics and provisional review notes](results/answer_evaluation/per_question.csv)
- [Citation metrics chart](results/answer_evaluation/citation_metrics.png)
- [Held-out category recall chart](results/answer_evaluation/category_recall.png)

The CSV includes all 80 question IDs, citation counts, cited and annotated
page IDs, latencies, reference ratings and recovery provenance. The
grounding review column is explicitly marked not reviewed. Raw generated
answers, source texts, original PDFs and local checkpoints are not
published in this results directory.
