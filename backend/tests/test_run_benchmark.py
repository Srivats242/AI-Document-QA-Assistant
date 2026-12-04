import csv
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import MagicMock, patch

from evaluation.run_benchmark import (
    parse_args,
    select_questions,
    select_strategies,
    warm_up_retriever,
    save_reports,
    load_index_summary
)


class TestRunBenchmark(unittest.TestCase):

    def setUp(self):
        self.questions = [
            {
                "question_id": "Q001",
                "split": "development"
            },
            {
                "question_id": "Q002",
                "split": "test"
            }
        ]

        self.result = {
            "question_id": "Q001",
            "question": "What is the main topic?",
            "category": "technical",
            "question_type": "factual",
            "difficulty": "easy",
            "split": "development",
            "latency_ms": 12.5,
            "retrieved_sources": ["DOC001:page:1"],
            "relevant_sources": ["DOC001:page:1"],
            "metrics": {
                "precision@5": 0.2,
                "recall@5": 1.0,
                "hit_rate@5": 1.0,
                "reciprocal_rank@5": 1.0,
                "ndcg@5": 1.0
            }
        }

        self.report = {
            "k": 5,
            "summary": {
                "total_questions": 1,
                "average_latency_ms": 12.5,
                "metrics": self.result["metrics"]
            },
            "results": [self.result]
        }

    def test_default_arguments(self):
        args = parse_args([])

        self.assertEqual(args.strategy, "all")
        self.assertEqual(args.split, "development")
        self.assertEqual(args.k, 5)

    def test_custom_arguments(self):
        args = parse_args([
            "--strategy", "vector",
            "--split", "test",
            "--k", "10"
        ])

        self.assertEqual(args.strategy, "vector")
        self.assertEqual(args.split, "test")
        self.assertEqual(args.k, 10)

    def test_invalid_k(self):
        with self.assertRaises(SystemExit):
            parse_args(["--k", "0"])

        with self.assertRaises(SystemExit):
            parse_args(["--k", "21"])

    def test_select_development_questions(self):
        selected = select_questions(
            self.questions, "development"
        )

        self.assertEqual(len(selected), 1)
        self.assertEqual(
            selected[0]["question_id"], "Q001"
        )

    def test_select_test_questions(self):
        selected = select_questions(
            self.questions, "test"
        )

        self.assertEqual(len(selected), 1)
        self.assertEqual(
            selected[0]["question_id"], "Q002"
        )

    def test_select_all_questions(self):
        selected = select_questions(
            self.questions, "all"
        )

        self.assertEqual(len(selected), 2)

    def test_select_all_strategies(self):
        self.assertEqual(
            select_strategies("all"),
            ["vector", "reranked", "full"]
        )

    def test_select_single_strategy(self):
        self.assertEqual(
            select_strategies("vector"),
            ["vector"]
        )

    def test_invalid_strategy(self):
        with self.assertRaises(ValueError):
            select_strategies("invalid")

    def test_warm_up_retriever(self):
        retrieve_fn = MagicMock()

        warm_up_retriever(retrieve_fn, 5)

        retrieve_fn.assert_called_once_with(
            "General information about the document",
            5
        )

    def test_json_report(self):
        with tempfile.TemporaryDirectory() as directory:
            json_path, csv_path = save_reports(
                self.report,
                directory,
                "vector",
                "development",
                5
            )

            self.assertTrue(json_path.exists())
            self.assertTrue(csv_path.exists())

            saved = json.loads(
                json_path.read_text(encoding="utf-8")
            )

            self.assertEqual(saved, self.report)

    def test_csv_report(self):
        with tempfile.TemporaryDirectory() as directory:
            _, csv_path = save_reports(
                self.report,
                directory,
                "vector",
                "development",
                5
            )

            with csv_path.open(
                encoding="utf-8-sig", newline=""
            ) as file:
                rows = list(csv.DictReader(file))

            self.assertEqual(len(rows), 1)

            self.assertEqual(
                rows[0]["question_id"], "Q001"
            )

            self.assertEqual(
                float(rows[0]["recall@5"]), 1.0
            )

            self.assertEqual(
                json.loads(rows[0]["retrieved_sources"]),
                ["DOC001:page:1"]
            )

    def test_report_filenames(self):
        with tempfile.TemporaryDirectory() as directory:
            json_path, csv_path = save_reports(
                self.report,
                directory,
                "full",
                "development",
                5
            )

            self.assertEqual(
                json_path.name,
                "full_development_k5.json"
            )

            self.assertEqual(
                csv_path.name,
                "full_development_k5.csv"
            )

    def test_missing_index_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch(
                "evaluation.run_benchmark.DB_PATH",
                Path(directory)
            ):
                with self.assertRaises(FileNotFoundError):
                    load_index_summary()

    def test_load_index_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)

            summary = {
                "total_documents": 25,
                "total_chunks": 1000
            }

            (path / "index_summary.json").write_text(
                json.dumps(summary),
                encoding="utf-8"
            )

            with patch(
                "evaluation.run_benchmark.DB_PATH",
                path
            ):
                self.assertEqual(
                    load_index_summary(),
                    summary
                )


if __name__ == "__main__":
    unittest.main()
