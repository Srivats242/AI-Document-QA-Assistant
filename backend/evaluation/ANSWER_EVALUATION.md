# RAG Answer Evaluation

## Objective

Evaluate generated answers, citation relevance, citation validity,
factual correctness, and source grounding using the existing
RAG benchmark dataset.

## Experiment Configuration

- Retrieval strategy: Full retrieval pipeline
- Retrieval limit: 10 unique pages
- Embedding model: all-MiniLM-L6-v2
- Generation temperature: 0
- Benchmark corpus: 25 documents
- Benchmark questions: 80
- Development questions: 30
- Held-out test questions: 50

## Experiment Commands

Initial balanced development experiment:

    python -m evaluation.run_answer_benchmark --split development --k 10 --limit 6 --balanced

Full development experiment:

    python -m evaluation.run_answer_benchmark --split development --k 10 --limit 30

Held-out test experiment:

    python -m evaluation.run_answer_benchmark --split test --k 10 --limit 50

## Automated Metrics

- Citation coverage
- Citation validity rate
- Citation precision
- Citation recall
- Retrieval latency
- Generation latency
- Total evaluation latency

## Manual Correctness Rubric

| Rating | Description |
|---|---|
| Correct | Accurately answers all essential parts of the question. |
| Partial | Contains correct information but omits or misstates important details. |
| Incorrect | Contains a materially incorrect answer. |
| Abstained | Does not provide a substantive answer. |

## Manual Grounding Rubric

| Rating | Description |
|---|---|
| Fully supported | All material factual claims are supported by the cited passages. |
| Partially supported | Some material claims lack adequate supporting evidence. |
| Unsupported | The main answer is not supported by the cited passages. |
| Not applicable | No substantive factual answer was generated. |

## Review Procedure

1. Compare the generated answer with the expected answer.
2. Inspect the original cited document pages.
3. Assign a correctness rating.
4. Assign a grounding rating.
5. Record missing information or unsupported claims.
6. Summarize results across the evaluated questions.

Report correctness and grounding separately. Valid citation
numbers do not necessarily indicate factual accuracy.

## Evaluation Limitations

- Relevant page annotations may not include every valid source.
- Manual grading involves subjective judgment.
- Balanced sampling improves category coverage but does not
  guarantee statistical representativeness.
- API latency may vary between experiments.
- Development and test questions share an indexed document corpus.
- Benchmark retrieval uses unique pages rather than the
  production pipeline's chunk-level results.

API failures should be recorded separately from incorrect
answers or model abstentions.

## Running Full Answer Evaluations

Run the development evaluation:

```bash
python -m evaluation.run_answer_benchmark --split development --k 10 --limit 30 --expand-context --max-context-chars 2000 --delay-seconds 60
```

Run the held-out evaluation:

```bash
python -m evaluation.run_answer_benchmark --split test --k 10 --limit 50 --expand-context --max-context-chars 2000 --delay-seconds 60
```

### Checkpointing and Recovery

Evaluation progress is saved after each completed question
in a checkpoint.json file.

To resume an interrupted experiment, rerun the original
command with --resume followed by the experiment directory.

Previously completed questions are not repeated.

The checkpoint validates the experiment configuration
and selected dataset before resuming.

### Rate-Limit Management

The --delay-seconds argument controls the waiting period
between benchmark questions.

A 60-second delay is recommended to reduce cumulative
GroqCloud rate-limit errors.

Generation failures are recorded separately from incorrect
answers and intentional abstentions.

Request pacing does not guarantee compliance with API limits.
Previously recorded generation failures are not automatically
retried when resuming an experiment. To retry them explicitly,
use the original configuration and add --retry-failed:

```bash
python -m evaluation.run_answer_benchmark --split test --k 10 --limit 50 --expand-context --max-context-chars 2000 --delay-seconds 60 --resume evaluation/reports/EXPERIMENT_DIRECTORY --retry-failed
```

Recovery preserves nonfailed rows (including skipped generations),
replaces failed rows in question order, and appends pending rows.
The original checkpoint is retained as checkpoint_original.json
and is not overwritten on subsequent recovery runs.

On an HTTP 429 or RateLimitError, the runner saves the failed
row and stops immediately (after any retries performed by the
provider SDK). Confirm remaining provider quota or wait for
the applicable reset before resuming. A 60-second delay does not
resolve an exhausted daily quota. New failures record the HTTP
status code when available; old checkpoints remain compatible.

Final reports reflect the last recorded result for each question,
not all API attempts. Preserve the original checkpoint and disclose
recovery and pacing differences when interpreting benchmark results.

