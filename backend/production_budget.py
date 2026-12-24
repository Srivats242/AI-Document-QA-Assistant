"""Bound the live Q&A prompt without changing the evaluation pipeline."""

import logging
from functools import lru_cache

import tiktoken

from rag_prompt import build_rag_prompt

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "openai/gpt-oss-20b"
GPT_OSS_MODELS = frozenset({
    DEFAULT_MODEL, "openai/gpt-oss-120b",
})

# The current account allows 8,000 TPM for the default model. Leave
# headroom for provider overhead; concurrent requests still share quota.
PROMPT_TOKEN_LIMIT = 5000
MAX_COMPLETION_TOKENS = 2500
CHAT_OVERHEAD_TOKENS = 256
PROVIDER_TIMEOUT_SECONDS = 30.0


class ContextBudgetError(ValueError):
    """Even a minimal evidence passage cannot fit the prompt budget."""


@lru_cache(maxsize=1)
def get_gpt_oss_encoding():
    try:
        return tiktoken.get_encoding("o200k_harmony")
    except Exception as exc:
        # A cold tokenizer cache may require a download. Degrade safely
        # rather than relying on an optimistic character/token ratio.
        logger.warning("Tokenizer unavailable: %s; using byte estimate",
                       type(exc).__name__)
        return None


def count_prompt_tokens(prompt, model):
    """Estimate provider prompt tokens, including chat framing allowance."""
    encoding = get_gpt_oss_encoding() if model in GPT_OSS_MODELS else None
    if encoding is not None:
        # Treat reserved-token-like strings in documents as ordinary text.
        count = len(encoding.encode_ordinary(prompt))
    else:
        count = len(prompt.encode("utf-8"))
    return count + CHAT_OVERHEAD_TOKENS


def fit_answer_context(question, matches, model, *, budget=PROMPT_TOKEN_LIMIT):
    """Keep an ordered prefix of ranked sources within the prompt budget.

    When the next source does not fit, try a shorter prefix of its text.
    Preserve metadata and do not mutate the original retrieval matches.
    """
    if not matches:
        raise ContextBudgetError("No evidence to fit in the answer prompt")

    def fits(sources):
        return count_prompt_tokens(build_rag_prompt(question, sources), model) <= budget

    selected = []
    for match in matches:
        if fits(selected + [match]):
            selected.append(match)
            continue

        # Retain as much of the next ranked passage as fits, but omit
        # a tiny fragment when we already have other complete passages.
        passage = match["text"]
        low, high = 1, len(passage)
        best = None
        while low <= high:
            middle = (low + high) // 2
            shortened = {**match, "text": passage[:middle].rstrip()}
            if shortened["text"] and fits(selected + [shortened]):
                best = shortened
                low = middle + 1
            else:
                high = middle - 1

        if best is not None and (not selected or len(best["text"]) >= 200):
            selected.append(best)
        break

    if not selected or not fits(selected):
        raise ContextBudgetError("Question and evidence exceed the answer budget")
    return selected
