from time import perf_counter
import logging

from groq import APIError
from answer_generator import EmptyAnswerError

logger = logging.getLogger(__name__)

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
    generation_failed = False
    generation_error = None
    generation_status_code = None

    if matches:
        start = perf_counter()

        try:
            answer = generate_fn(question["question"], matches)

        except (APIError, EmptyAnswerError) as exc:
            generation_failed = True
            generation_error = type(exc).__name__
            generation_status_code = getattr(exc, "status_code", None)
            answer = ""

            logger.warning(
                "Generation failed for %s: %s",
                question["question_id"],
                generation_error,
            )

        finally:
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
        "generation_failed": generation_failed,
        "generation_error": generation_error,
        "generation_status_code": generation_status_code,
        "retrieval_latency_ms": retrieval_latency,
        "generation_latency_ms": generation_latency,
        "total_latency_ms": (
            retrieval_latency + generation_latency
        ),
        "citation_metrics": citation_metrics,
        "citation_relevance": relevance_metrics,
    }


def summarize_answer_results(results):
    """Summarize answer evaluation metrics across questions."""

    total = len(results)

    if total == 0:
        return {
            "total_questions": 0,
            "generated_answers": 0,
            "skipped_answers": 0,
            "failed_answers": 0,
            "generation_failure_rate": 0.0,
            "citation_coverage": 0.0,
            "citation_validity_rate": 0.0,
            "average_citation_precision": 0.0,
            "average_citation_recall": 0.0,
            "average_retrieval_latency_ms": 0.0,
            "average_generation_latency_ms": 0.0,
            "average_total_latency_ms": 0.0,
        }

    generated = [
        result for result in results
        if not result["generation_skipped"]
        and not result.get("generation_failed", False)
    ]

    total_citations = sum(
        result["citation_metrics"]["total_citations"]
        for result in results
    )

    valid_citations = sum(
        result["citation_metrics"]["valid_citations"]
        for result in results
    )

    return {
        "total_questions": total,
        "generated_answers": len(generated),
        "skipped_answers": sum(
            result["generation_skipped"]
            for result in results
        ),
        "failed_answers": sum(
            result.get("generation_failed", False)
            for result in results
        ),
        "generation_failure_rate": sum(
            result.get("generation_failed", False)
            for result in results
        ) / total,
        "citation_coverage": sum(
            result["citation_metrics"]["has_citations"]
            for result in results
        ) / total,
        "citation_validity_rate": (
            valid_citations / total_citations
            if total_citations else 0.0
        ),
        "average_citation_precision": sum(
            result["citation_relevance"]["citation_precision"]
            for result in results
        ) / total,
        "average_citation_recall": sum(
            result["citation_relevance"]["citation_recall"]
            for result in results
        ) / total,
        "average_retrieval_latency_ms": sum(
            result["retrieval_latency_ms"]
            for result in results
        ) / total,
        "average_generation_latency_ms": (
            sum(
                result["generation_latency_ms"]
                for result in generated
            ) / len(generated)
            if generated else 0.0
        ),
        "average_total_latency_ms": sum(
            result["total_latency_ms"]
            for result in results
        ) / total,
    }


def run_answer_evaluation(
    questions,
    retrieve_fn,
    generate_fn,
    document_id_map,
    k=5,
):
    """Run answer evaluation across benchmark questions."""

    from evaluation.dataset import validate_dataset

    if k <= 0:
        raise ValueError("k must be greater than zero")

    validate_dataset(questions)

    results = [
        evaluate_answer(
            question,
            retrieve_fn,
            generate_fn,
            document_id_map,
            k,
        )
        for question in questions
    ]

    return {
        "k": k,
        "summary": summarize_answer_results(results),
        "results": results,
    }
