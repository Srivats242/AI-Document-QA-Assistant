import os
import logging
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq
from rag_prompt import build_rag_prompt
from citation_utils import normalize_citations

load_dotenv(Path(__file__).resolve().parent / ".env")

logger = logging.getLogger(__name__)


class EmptyAnswerError(ValueError):
    """Raised when the model repeatedly returns an empty answer."""


def generate_answer(
    question: str,
    matches: list[dict],
    client=None,
    model: str | None = None,
    *,
    production: bool = False,
) -> str:
    prompt = build_rag_prompt(question, matches)

    selected_model = model or os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-20b",
    )

    request_options = {}
    max_attempts = 2
    if production:
        from production_budget import (
            GPT_OSS_MODELS, MAX_COMPLETION_TOKENS, PROVIDER_TIMEOUT_SECONDS,
        )

        if client is None:
            client = Groq(timeout=PROVIDER_TIMEOUT_SECONDS, max_retries=0)
        request_options["max_completion_tokens"] = MAX_COMPLETION_TOKENS
        if selected_model in GPT_OSS_MODELS:
            request_options["reasoning_effort"] = "low"
        # Avoid immediately retrying a response that has already spent quota.
        max_attempts = 1
    elif client is None:
        client = Groq()

    for attempt in range(1, max_attempts + 1):
        response = client.chat.completions.create(
            model=selected_model,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            temperature=0,
            **request_options,
        )

        choice = response.choices[0] if response.choices else None

        answer = (
            (choice.message.content or "").strip()
            if choice else ""
        )

        if production and getattr(choice, "finish_reason", None) == "length":
            raise EmptyAnswerError("The AI model exceeded its completion budget.")

        if answer:
            return normalize_citations(answer)

        finish_reason = getattr(choice, "finish_reason", None)
        usage = getattr(response, "usage", None)

        logger.warning(
            "Empty AI response: attempt=%s/%s, model=%s, "
            "finish_reason=%s, prompt_tokens=%s, "
            "completion_tokens=%s",
            attempt,
            max_attempts,
            selected_model,
            finish_reason,
            getattr(usage, "prompt_tokens", None),
            getattr(usage, "completion_tokens", None),
        )

    raise EmptyAnswerError(
        "The AI model returned an empty answer."
    )
