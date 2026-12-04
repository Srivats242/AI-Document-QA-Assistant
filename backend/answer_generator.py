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
) -> str:
    prompt = build_rag_prompt(question, matches)

    if client is None:
        client = Groq()

    selected_model = model or os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-20b",
    )

    max_attempts = 2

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
        )

        choice = response.choices[0] if response.choices else None

        answer = (
            (choice.message.content or "").strip()
            if choice else ""
        )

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
