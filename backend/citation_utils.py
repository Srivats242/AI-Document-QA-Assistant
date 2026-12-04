import re


def normalize_citations(answer: str) -> str:
    """Convert alternative numbered citations to standard brackets."""
    return re.sub(
        r"\u3010([0-9]+)\u3011",
        r"[\1]",
        answer,
    )
