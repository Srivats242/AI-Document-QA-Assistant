import re


def chunk_sort_key(chunk_id):
    match = re.search(r"_chunk_(\d+)$", chunk_id)

    if match:
        return (0, int(match.group(1)))

    return (1, chunk_id)


def merge_chunks(chunks):
    """Merge ordered chunks while removing overlapping text."""
    merged = ""

    for chunk in chunks:
        chunk = chunk.strip()

        if not chunk:
            continue

        if not merged:
            merged = chunk
            continue

        if chunk in merged:
            continue

        max_overlap = min(len(merged), len(chunk), 300)
        overlap = 0

        for size in range(max_overlap, 19, -1):
            if merged.endswith(chunk[:size]):
                overlap = size
                break

        if overlap:
            merged += chunk[overlap:]
        else:
            merged += "\n" + chunk

    return merged


def expand_page_context(
    matches,
    collection,
    max_chars_per_page=6000
):
    """Expand retrieved matches using indexed text from their pages."""

    if max_chars_per_page < 1:
        raise ValueError("Context limit must be positive")

    expanded_matches = []
    page_cache = {}

    for match in matches:
        document_id = match["document_id"]
        page_number = match["page_number"]
        page_key = (document_id, page_number)

        if page_key not in page_cache:
            result = collection.get(
                where={
                    "$and": [
                        {"document_id": document_id},
                        {"page_number": page_number}
                    ]
                },
                include=["documents"]
            )

            ids = result["ids"]
            documents = result.get("documents") or []

            if len(ids) != len(documents):
                raise ValueError("Mismatched page chunk fields")

            ordered_chunks = sorted(
                zip(ids, documents),
                key=lambda item: chunk_sort_key(item[0])
            )

            page_cache[page_key] = merge_chunks(
                [text for _, text in ordered_chunks]
            )

        original_text = match["text"]
        expanded_text = page_cache[page_key]

        if original_text not in expanded_text:
            expanded_text = original_text

        if len(expanded_text) > max_chars_per_page:
            position = expanded_text.find(original_text)

            start = max(
                0,
                position - max_chars_per_page // 2
            )

            start = min(
                start,
                len(expanded_text) - max_chars_per_page
            )

            if position + len(original_text) > start + max_chars_per_page:
                start = position

            expanded_text = expanded_text[
                start:start + max_chars_per_page
            ]

        expanded_matches.append({
            **match,
            "text": expanded_text
        })

    return expanded_matches
