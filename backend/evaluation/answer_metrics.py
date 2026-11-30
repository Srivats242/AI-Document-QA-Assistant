import re


def extract_citations(answer: str) -> list[int]:
    """Extract numbered citations in their original order."""
    return [
        int(value)
        for value in re.findall(r"\[([0-9]+)\]", answer)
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
