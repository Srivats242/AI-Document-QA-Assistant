from search_pipeline import run_search_pipeline
from context_expander import expand_page_context


VALID_STRATEGIES = {
    "vector",
    "reranked",
    "full"
}


def preserve_vector_order(question, matches):
    return matches


def create_retriever(
    collection,
    model,
    strategy="full",
    rerank_fn=None,
    *,
    expand_context=False,
    max_chars_per_page=6000
):
    if strategy not in VALID_STRATEGIES:
        raise ValueError(
            f"Unknown retrieval strategy: {strategy}"
        )

    if max_chars_per_page < 1:
        raise ValueError("Context limit must be positive")

    if strategy == "vector":
        ranking_function = preserve_vector_order
    else:
        if rerank_fn is None:
            from relevance_evaluator import rerank_matches
            rerank_fn = rerank_matches

        ranking_function = rerank_fn

    def retrieve(question, k=5):
        matches = run_search_pipeline(
            question=question,
            limit=k,
            collection=collection,
            model=model,
            rerank_fn=ranking_function,
            apply_source_quality=(strategy == "full"),
            unique_pages=True
        )

        if expand_context:
            matches = expand_page_context(
                matches,
                collection,
                max_chars_per_page=max_chars_per_page,
                question=question
            )

        return matches

    return retrieve
