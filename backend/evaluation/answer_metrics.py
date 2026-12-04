import re
from citation_utils import normalize_citations


def extract_citations(answer: str) -> list[int]:
    """Extract numbered citations in their original order."""
    return [
        int(value)
        for value in re.findall(r"\[([0-9]+)\]", normalize_citations(answer))
    ]


def evaluate_citations(
    answer: str,
    total_sources: int,
) -> dict:
    """Evaluate whether citations reference available sources."""

    if total_sources < 0:
        raise ValueError("Total sources cannot be negative.")

    citations = extract_citations(answer)

    valid = [
        citation for citation in citations
        if 1 <= citation <= total_sources
    ]

    invalid = [
        citation for citation in citations
        if not 1 <= citation <= total_sources
    ]

    return {
        "total_citations": len(citations),
        "unique_citations": len(set(citations)),
        "valid_citations": len(valid),
        "invalid_citations": len(invalid),
        "invalid_references": sorted(set(invalid)),
        "has_citations": bool(citations),
        "citation_validity_rate": (
            len(valid) / len(citations)
            if citations else 0.0
        ),
    }


def evaluate_citation_relevance(
    answer: str,
    source_keys: list[str],
    relevant_sources: set[str],
) -> dict:
    """Compare cited pages against annotated relevant pages."""

    citations = set(extract_citations(answer))

    cited_sources = {
        source_keys[citation - 1]
        for citation in citations
        if 1 <= citation <= len(source_keys)
    }

    relevant_cited = cited_sources & relevant_sources

    return {
        "cited_sources": sorted(cited_sources),
        "relevant_cited_sources": sorted(relevant_cited),
        "citation_precision": (
            len(relevant_cited) / len(cited_sources)
            if cited_sources else 0.0
        ),
        "citation_recall": (
            len(relevant_cited) / len(relevant_sources)
            if relevant_sources else 0.0
        ),
    }
