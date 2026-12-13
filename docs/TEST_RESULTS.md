# Backend test execution and coverage

## Observed execution

- Source commit: `1a98a04431a3a92ad49fb0b6da5b0978dabfc137`
- Date: December 12, 2026
- Environment: isolated Linux copy, Python 3.12.16, coverage.py 7.18.0
- Selected test modules: 33 (see reproduction command)
- Result: 309 tests, all passed, 0.344 seconds of unittest execution time
- Statement coverage: 982 of 1,291 (76%)

```text
Ran 309 tests in 0.344s

OK
```

| Module | Statement coverage |
| --- | ---: |
| main.py | 94% |
| document_processor.py | 96% |
| pdf_extractor.py | 91% |
| search_pipeline.py | 100% |
| rag_prompt.py | 100% |
| answer_generator.py | 96% |
| citation_utils.py | 100% |
| context_expander.py | 98% |
| evaluation/answer_metrics.py | 100% |
| evaluation/answer_runner.py | 100% |
| evaluation/checkpoint_runner.py | 96% |
| vector_store.py | 0% |
| relevance_evaluator.py | 0% |

Actual external LLM requests and model downloads were not executed; API tests mock the vector store, and evaluation tests use synthetic or stubbed dependencies. The separate reranker test module was excluded because the heavyweight Sentence Transformers/PyTorch dependencies were not installed in the isolated environment. This is selected-suite statement coverage, not branch coverage, frontend coverage, or a full CI rerun.

## Reproduce the selected run

From the backend directory, with project dependencies and coverage.py installed:

```powershell
python -m pip install coverage
$env:PYTHONPATH = ".;tests"
python -m coverage run --source=. --omit="*/test_*.py,tests/*" -m unittest -v test_document_processor test_chunking test_search_pipeline test_pdf_extractor test_text_cleaner test_rag_prompt test_citation_normalization test_numerical_grounding test_source_quality test_answer_metrics test_citation_relevance test_context_expander test_query_aware_context test_context_budget test_evaluation test_dataset test_evaluation_runner test_answer_generator test_generation_reliability test_answer_runner test_answer_batch test_checkpoint_runner test_run_answer_benchmark test_answer_csv_export test_balanced_sampling test_benchmark_indexing test_benchmark_retrieval test_collect_documents test_extract_benchmark_text test_run_benchmark test_context_integration test_api test_ask_api
python -m coverage report
```

## Full suite and frontend checks

Use the installed project environment:

```powershell
python -m coverage run --source=. --omit="*/test_*.py,tests/*" -m unittest discover -p "test_*.py" -v
python -m coverage report
```

From the frontend directory:

```powershell
npm ci
npm run lint
npm run build
```

The full suite and live demo should be rerun when changing the implementation. The [backend CI workflow](../.github/workflows/backend-tests.yml) runs unittest on pushes and pull requests to main.
