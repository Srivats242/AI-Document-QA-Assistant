"""Production answer retrieval using the evaluated page-context settings."""

from context_expander import expand_page_context
from search_pipeline import run_search_pipeline

ANSWER_SOURCE_LIMIT = 10
ANSWER_PAGE_CONTEXT_CHARS = 2000


def retrieve_answer_context(question, limit, collection, model, rerank_fn):
    """Retrieve ranked unique pages and expand their indexed evidence."""
    if not 1 <= limit <= ANSWER_SOURCE_LIMIT:
        raise ValueError("Answer source limit must be between 1 and 10")

    matches = run_search_pipeline(
        question=question,
        limit=limit,
        collection=collection,
        model=model,
        rerank_fn=rerank_fn,
        apply_source_quality=True,
        unique_pages=True,
    )

    return expand_page_context(
        matches,
        collection,
        max_chars_per_page=ANSWER_PAGE_CONTEXT_CHARS,
        question=question,
    )
