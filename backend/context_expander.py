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
    max_chars_per_page=6000,
    question=None
):
    """Expand retrieved matches using indexed text from their pages."""

    if max_chars_per_page < 1:
        raise ValueError("Context limit must be positive")

    expanded_matches = []
    page_cache = {}
    chunk_cache = {}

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

            chunk_cache[page_key] = [
                text for _, text in ordered_chunks
            ]

            page_cache[page_key] = merge_chunks(
                chunk_cache[page_key]
            )

        original_text = match["text"]
        expanded_text = page_cache[page_key]

        if original_text not in expanded_text:
            expanded_text = original_text

        if (
            question
            and len(expanded_text) > max_chars_per_page
        ):
            expanded_text = select_relevant_context(
                question,
                chunk_cache[page_key],
                original_text,
                max_chars_per_page
            )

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


def select_relevant_context(
    question,
    chunks,
    original_text,
    max_chars
):
    """Select relevant page chunks within a character budget."""

    if max_chars < 1:
        raise ValueError("Context limit must be positive")

    stop_words = {
        "a", "an", "the", "is", "are", "was", "were",
        "what", "which", "who", "how", "does", "did",
        "do", "of", "in", "to", "for", "and", "or",
        "by", "with", "its", "it", "on", "from"
    }

    question_terms = set(
        re.findall(r"\b\w+\b", question.lower())
    ) - stop_words

    if len(original_text) >= max_chars:
        return original_text[:max_chars]

    try:
        original_index = chunks.index(original_text)
    except ValueError:
        return original_text

    def relevance_score(index):
        chunk_terms = set(
            re.findall(r"\b\w+\b", chunks[index].lower())
        )

        return len(question_terms & chunk_terms)

    candidates = sorted(
        (
            index for index in range(len(chunks))
            if index != original_index
        ),
        key=lambda index: (
            -relevance_score(index),
            abs(index - original_index),
            index
        )
    )

    selected = {original_index}

    def build_context(indices):
        groups = []
        previous_index = None

        for index in sorted(indices):
            if (
                previous_index is None
                or index != previous_index + 1
            ):
                groups.append([])

            groups[-1].append(chunks[index])
            previous_index = index

        return "\n...\n".join(
            merge_chunks(group) for group in groups
        )

    for index in candidates:
        proposed = selected | {index}
        context = build_context(proposed)

        if len(context) <= max_chars:
            selected = proposed

    return build_context(selected)
