import hashlib
import json
import time
from pathlib import Path

from evaluation.dataset import validate_dataset
from evaluation.answer_runner import (
    evaluate_answer,
    summarize_answer_results,
)


def dataset_fingerprint(questions):
    """Identify the exact selected benchmark questions."""

    payload = json.dumps(
        questions,
        sort_keys=True,
        ensure_ascii=False,
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def save_checkpoint(checkpoint, path):
    """Save checkpoint data using an atomic file replacement."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            checkpoint,
            indent=4,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(path)


def run_checkpointed_evaluation(
    questions,
    retrieve_fn,
    generate_fn,
    document_id_map,
    configuration,
    checkpoint_path,
    delay_seconds=0,
):
    """Evaluate questions with persistent progress tracking."""

    validate_dataset(questions)

    if delay_seconds < 0:
        raise ValueError("Request delay cannot be negative")

    k = configuration["k"]

    if k <= 0:
        raise ValueError("k must be greater than zero")

    checkpoint_path = Path(checkpoint_path)

    question_ids = [
        question["question_id"]
        for question in questions
    ]

    fingerprint = dataset_fingerprint(questions)

    if checkpoint_path.exists():
        checkpoint = json.loads(
            checkpoint_path.read_text(encoding="utf-8")
        )

        if checkpoint["configuration"] != configuration:
            raise ValueError(
                "Checkpoint configuration does not match"
            )

        if checkpoint["dataset_fingerprint"] != fingerprint:
            raise ValueError(
                "Checkpoint dataset does not match"
            )

        results = checkpoint["results"]

        completed_ids = [
            result["question_id"]
            for result in results
        ]

        if completed_ids != question_ids[:len(results)]:
            raise ValueError(
                "Checkpoint question order does not match"
            )

        print(
            f"Resuming from {len(results)}/"
            f"{len(questions)} completed questions."
        )

    else:
        results = []

        checkpoint = {
            "configuration": configuration,
            "dataset_fingerprint": fingerprint,
            "results": results,
        }

        save_checkpoint(checkpoint, checkpoint_path)

    for index in range(len(results), len(questions)):
        question = questions[index]

        if index > 0 and delay_seconds > 0:
            print(
                f"Waiting {delay_seconds} seconds "
                "before the next question...",
                flush=True,
            )

            time.sleep(delay_seconds)

        print(
            f"[{index + 1}/{len(questions)}] "
            f"Evaluating {question['question_id']}...",
            flush=True,
        )

        result = evaluate_answer(
            question,
            retrieve_fn,
            generate_fn,
            document_id_map,
            k,
        )

        results.append(result)

        save_checkpoint(
            checkpoint,
            checkpoint_path,
        )

        print(
            f"Checkpoint saved: "
            f"{len(results)}/{len(questions)}",
            flush=True,
        )

    return {
        "k": k,
        "configuration": configuration,
        "summary": summarize_answer_results(results),
        "results": results,
    }
