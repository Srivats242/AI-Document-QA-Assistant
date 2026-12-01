from time import perf_counter

from evaluation.dataset import (
    get_relevant_source_keys,
    source_key,
)
from evaluation.answer_metrics import (
    evaluate_citations,
    evaluate_citation_relevance,
)

def evaluate_answer(
    question,
    retrieve_fn,
    generate_fn,
    document_id_map,
    k=5,
):
    """Evaluate retrieval and answer generation for one question."""

    if k <= 0:
        raise ValueError("k must be greater than zero")

    relevant_sources = get_relevant_source_keys(question)

    start = perf_counter()
    matches = retrieve_fn(question["question"], k)
    retrieval_latency = (perf_counter() - start) * 1000

    source_keys = [
        source_key(
            document_id_map[match["document_id"]],
            match["page_number"],
        )
        for match in matches
    ]

    generation_latency = 0.0

    if matches:
        start = perf_counter()
        answer = generate_fn(question["question"], matches)
        generation_latency = (perf_counter() - start) * 1000
    else:
        answer = "Insufficient document evidence."

    citation_metrics = evaluate_citations(answer, len(matches))

    relevance_metrics = evaluate_citation_relevance(
        answer,
        source_keys,
        relevant_sources,
    )

    return {
        "question_id": question["question_id"],
        "question": question["question"],
        "category": question["category"],
        "difficulty": question["difficulty"],
        "split": question["split"],
        "expected_answer": question["expected_answer"],
        "generated_answer": answer,
        "retrieved_sources": source_keys,
        "relevant_sources": sorted(relevant_sources),
        "total_sources": len(matches),
        "generation_skipped": not bool(matches),
        "retrieval_latency_ms": retrieval_latency,
        "generation_latency_ms": generation_latency,
        "total_latency_ms": (
            retrieval_latency + generation_latency
        ),
        "citation_metrics": citation_metrics,
        "citation_relevance": relevance_metrics,
    }
