import argparse
import csv
import json

from datetime import datetime, timezone
from pathlib import Path

from evaluation.dataset import load_dataset, filter_by_split
from evaluation.index_benchmark import (
    DB_PATH,
    MODEL_NAME,
    COLLECTION_NAME,
    BENCHMARK_PATH,
)
from evaluation.retrieval import create_retriever
from evaluation.checkpoint_runner import (
    BenchmarkRateLimited,
    run_checkpointed_evaluation,
)


REPORT_DIR = Path(__file__).resolve().parent / "reports"


def parse_args(args=None):
    parser = argparse.ArgumentParser(
        description="Evaluate RAG answer generation"
    )

    parser.add_argument(
        "--split",
        choices=["development", "test"],
        default="development",
    )

    parser.add_argument(
        "--k",
        type=int,
        default=10,
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=5,
    )

    parser.add_argument(
        "--balanced",
        action="store_true",
        help="Sample questions across document categories",
    )

    parser.add_argument(
        "--expand-context",
        action="store_true",
        help="Expand retrieved passages using page-level context",
    )

    parser.add_argument(
        "--max-context-chars",
        type=int,
        default=3000,
        help="Maximum expanded characters per retrieved page",
    )

    parser.add_argument(
        "--delay-seconds",
        type=int,
        default=0,
        help="Wait between benchmark questions",
    )

    parser.add_argument(
        "--resume",
        type=Path,
        default=None,
        help="Resume an existing experiment directory",
    )

    parser.add_argument(
        "--retry-failed",
        action="store_true",
        help="Retry failed generations while preserving other checkpoint results",
    )

    parsed = parser.parse_args(args)

    if parsed.retry_failed and parsed.resume is None:
        parser.error("--retry-failed requires --resume")

    if parsed.delay_seconds < 0:
        parser.error("delay-seconds cannot be negative")

    if parsed.max_context_chars < 1:
        parser.error("max-context-chars must be positive")

    if not 1 <= parsed.k <= 20:
        parser.error("k must be between 1 and 20")

    if parsed.limit < 1:
        parser.error("limit must be greater than zero")

    return parsed


def select_questions(questions, split, limit, balanced=False):
    selected = filter_by_split(questions, split)

    if not balanced:
        return selected[:limit]

    groups = {}

    for question in selected:
        category = question["category"]
        groups.setdefault(category, []).append(question)

    sampled = []

    while len(sampled) < limit and groups:
        for category in list(groups):
            sampled.append(groups[category].pop(0))

            if not groups[category]:
                del groups[category]

            if len(sampled) >= limit:
                break

    return sampled


def save_answer_report(report, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    path = output_dir / "answer_evaluation.json"

    path.write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )

    csv_path = output_dir / "answer_evaluation.csv"

    fieldnames = [
        "question_id",
        "category",
        "question",
        "expected_answer",
        "generated_answer",
        "citation_precision",
        "citation_recall",
        "citation_validity_rate",
        "correctness",
        "grounding",
        "review_notes",
    ]

    with csv_path.open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for result in report["results"]:
            writer.writerow({
                "question_id": result["question_id"],
                "category": result["category"],
                "question": result["question"],
                "expected_answer": result["expected_answer"],
                "generated_answer": result["generated_answer"],
                "citation_precision": result[
                    "citation_relevance"
                ]["citation_precision"],
                "citation_recall": result[
                    "citation_relevance"
                ]["citation_recall"],
                "citation_validity_rate": result[
                    "citation_metrics"
                ]["citation_validity_rate"],
                "correctness": "",
                "grounding": "",
                "review_notes": "",
            })

    return path


def main():
    args = parse_args()

    import os
    import chromadb

    from sentence_transformers import SentenceTransformer
    from answer_generator import generate_answer
    from evaluation.run_benchmark import load_index_summary

    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("GROQ_API_KEY is not configured")

    questions = select_questions(
        load_dataset(BENCHMARK_PATH),
        args.split,
        args.limit,
        balanced=args.balanced,
    )

    if not questions:
        raise ValueError("No benchmark questions selected")

    index_summary = load_index_summary()

    client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = client.get_collection(COLLECTION_NAME)

    if collection.count() != index_summary["total_chunks"]:
        raise RuntimeError("Benchmark index is incomplete")

    if index_summary["model"] != MODEL_NAME:
        raise RuntimeError("Benchmark embedding model mismatch")

    print("Loading embedding model...")
    model = SentenceTransformer(MODEL_NAME)

    retrieve_fn = create_retriever(
        collection,
        model,
        strategy="full",
        expand_context=args.expand_context,
        max_chars_per_page=args.max_context_chars,
    )

    print("Warming up retrieval pipeline...")
    retrieve_fn("General document information", args.k)

    print(f"Evaluating {len(questions)} questions...")

    configuration = {
        "split": args.split,
        "k": args.k,
        "strategy": "full",
        "context_expansion": args.expand_context,
        "max_chars_per_page": args.max_context_chars if args.expand_context else None,
        "sampling": "balanced" if args.balanced else "sequential",
        "embedding_model": MODEL_NAME,
        "generation_model": os.getenv(
            "GROQ_MODEL", "openai/gpt-oss-20b"
        ),
        "indexed_documents": index_summary["total_documents"],
        "indexed_chunks": index_summary["total_chunks"],
    }

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    output_dir = (
        args.resume
        if args.resume is not None
        else REPORT_DIR / f"answers_{run_id}"
    )

    checkpoint_path = output_dir / "checkpoint.json"

    if args.resume is not None and not checkpoint_path.is_file():
        raise FileNotFoundError(
            f"Checkpoint not found: {checkpoint_path}"
        )

    print(f"Experiment directory: {output_dir}", flush=True)

    try:
        report = run_checkpointed_evaluation(
            questions,
            retrieve_fn,
            generate_answer,
            index_summary["document_id_map"],
            configuration,
            checkpoint_path,
            delay_seconds=args.delay_seconds,
            retry_failed=args.retry_failed,
        )
    except BenchmarkRateLimited as exc:
        raise SystemExit(str(exc)) from None

    path = save_answer_report(
        report,
        output_dir,
    )

    print("\nAnswer evaluation summary")
    print("-" * 45)

    for name, value in report["summary"].items():
        if isinstance(value, float):
            print(f"{name}: {value:.4f}")
        else:
            print(f"{name}: {value}")

    print(f"\nReport saved to: {path}")


if __name__ == "__main__":
    main()
