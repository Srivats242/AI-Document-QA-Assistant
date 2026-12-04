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
    BENCHMARK_PATH
)
from evaluation.retrieval import (
    create_retriever,
    VALID_STRATEGIES
)
from evaluation.runner import run_evaluation


REPORT_DIR = Path(__file__).resolve().parent / "reports"


def parse_args(args=None):
    parser = argparse.ArgumentParser(
        description="Evaluate RAG retrieval performance"
    )

    parser.add_argument(
        "--strategy",
        choices=sorted(VALID_STRATEGIES) + ["all"],
        default="all"
    )

    parser.add_argument(
        "--split",
        choices=["development", "test", "all"],
        default="development"
    )

    parser.add_argument(
        "--k",
        type=int,
        default=5
    )

    parsed = parser.parse_args(args)

    if not 1 <= parsed.k <= 20:
        parser.error("k must be between 1 and 20")

    return parsed


def select_questions(questions, split):
    if split == "all":
        return questions

    return filter_by_split(questions, split)


def select_strategies(strategy):
    if strategy == "all":
        return ["vector", "reranked", "full"]

    if strategy not in VALID_STRATEGIES:
        raise ValueError(f"Unknown strategy: {strategy}")

    return [strategy]


def load_index_summary():
    path = DB_PATH / "index_summary.json"

    if not path.is_file():
        raise FileNotFoundError(
            "Benchmark index summary not found. "
            "Complete benchmark indexing first."
        )

    return json.loads(path.read_text(encoding="utf-8"))


def warm_up_retriever(retrieve_fn, k):
    retrieve_fn(
        "General information about the document",
        k
    )


def save_reports(report, output_dir, strategy, split, k):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    prefix = f"{strategy}_{split}_k{k}"

    json_path = output_dir / f"{prefix}.json"
    csv_path = output_dir / f"{prefix}.csv"

    json_path.write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    metric_names = list(
        report["summary"]["metrics"].keys()
    )

    fieldnames = [
        "question_id",
        "question",
        "category",
        "question_type",
        "difficulty",
        "split",
        "latency_ms",
        "retrieved_sources",
        "relevant_sources",
        *metric_names
    ]

    with csv_path.open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        for result in report["results"]:
            row = {
                field: result[field]
                for field in fieldnames
                if field in result
            }

            row["retrieved_sources"] = json.dumps(
                result["retrieved_sources"]
            )

            row["relevant_sources"] = json.dumps(
                result["relevant_sources"]
            )

            row.update(result["metrics"])

            writer.writerow(row)

    return json_path, csv_path


def print_summary(strategy, report):
    summary = report["summary"]

    print(f"\nStrategy: {strategy}")
    print("-" * 45)

    print(
        f"Questions evaluated: "
        f"{summary['total_questions']}"
    )

    for metric, value in summary["metrics"].items():
        print(f"{metric:25} {value:.4f}")

    print(
        f"Average latency: "
        f"{summary['average_latency_ms']:.2f} ms"
    )


def main():
    args = parse_args()

    import chromadb
    from sentence_transformers import SentenceTransformer

    index_summary = load_index_summary()

    questions = load_dataset(BENCHMARK_PATH)

    questions = select_questions(
        questions, args.split
    )

    if not questions:
        raise ValueError("Selected benchmark split is empty")

    strategies = select_strategies(args.strategy)

    client = chromadb.PersistentClient(
        path=str(DB_PATH)
    )

    collection = client.get_collection(
        COLLECTION_NAME
    )

    if collection.count() != index_summary["total_chunks"]:
        raise RuntimeError(
            "Benchmark index is incomplete"
        )

    if index_summary["model"] != MODEL_NAME:
        raise RuntimeError(
            "Benchmark embedding model mismatch"
        )

    document_id_map = index_summary["document_id_map"]

    for question in questions:
        for source in question["relevant_sources"]:
            if source["document_id"] not in document_id_map.values():
                raise ValueError(
                    "Benchmark source is missing from index"
                )

    print("Loading embedding model...")

    model = SentenceTransformer(MODEL_NAME)

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    output_dir = REPORT_DIR / run_id

    comparison = []

    print(f"\nSplit: {args.split}")
    print(f"Questions: {len(questions)}")
    print(f"Top-k: {args.k}")
    print(f"Indexed chunks: {collection.count()}")

    for strategy in strategies:
        print(f"\nPreparing strategy: {strategy}")

        retrieve_fn = create_retriever(
            collection,
            model,
            strategy=strategy
        )

        print("Warming up models...")

        warm_up_retriever(
            retrieve_fn, args.k
        )

        print("Running evaluation...")

        report = run_evaluation(
            questions,
            retrieve_fn,
            document_id_map,
            k=args.k
        )

        report["configuration"] = {
            "strategy": strategy,
            "split": args.split,
            "k": args.k,
            "embedding_model": MODEL_NAME,
            "indexed_documents": index_summary["total_documents"],
            "indexed_chunks": index_summary["total_chunks"],
            "unique_pages": True,
            "run_id": run_id
        }

        json_path, csv_path = save_reports(
            report,
            output_dir,
            strategy,
            args.split,
            args.k
        )

        print_summary(strategy, report)

        print(f"JSON report: {json_path}")
        print(f"CSV report: {csv_path}")

        comparison.append({
            "strategy": strategy,
            **report["summary"]
        })

    comparison_path = output_dir / "comparison.json"

    comparison_path.write_text(
        json.dumps(comparison, indent=4),
        encoding="utf-8"
    )

    print("\nBenchmark evaluation complete")
    print(f"Reports saved to: {output_dir}")


if __name__ == "__main__":
    main()
