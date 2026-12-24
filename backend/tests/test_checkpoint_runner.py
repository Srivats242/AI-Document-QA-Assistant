import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
from groq import APIStatusError, RateLimitError
from answer_generator import EmptyAnswerError

from evaluation.checkpoint_runner import (
    BenchmarkRateLimited,
    dataset_fingerprint,
    run_checkpointed_evaluation,
)
from evaluation.run_answer_benchmark import parse_args


class TestCheckpointRunner(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.path = (
            Path(self.directory.name) / "checkpoint.json"
        )

        self.questions = [
            {
                "question_id": f"Q{i:03d}",
                "question": f"Question number {i}?",
                "category": "academic",
                "question_type": "factual",
                "difficulty": "easy",
                "split": "development",
                "expected_answer": f"Answer {i}",
                "relevant_sources": [
                    {
                        "document_id": "DOC001",
                        "page_number": 1,
                    }
                ],
            }
            for i in range(1, 4)
        ]

        self.configuration = {"k": 10}

        self.retrieve = MagicMock(return_value=[])
        self.generate = MagicMock()

    def run_evaluation(self, delay=0, retry_failed=False):
        return run_checkpointed_evaluation(
            self.questions,
            self.retrieve,
            self.generate,
            {"DOC001": "DOC001"},
            self.configuration,
            self.path,
            delay_seconds=delay,
            retry_failed=retry_failed,
        )

    def test_checkpoint_created(self):
        report = self.run_evaluation()

        self.assertTrue(self.path.exists())
        self.assertEqual(len(report["results"]), 3)

    def test_all_results_saved(self):
        self.run_evaluation()

        checkpoint = json.loads(
            self.path.read_text(encoding="utf-8")
        )

        self.assertEqual(len(checkpoint["results"]), 3)

    def test_completed_questions_not_repeated(self):
        self.run_evaluation()

        self.retrieve.reset_mock()

        report = self.run_evaluation()

        self.retrieve.assert_not_called()
        self.assertEqual(len(report["results"]), 3)

    def test_interrupted_experiment_resumes(self):
        self.retrieve.side_effect = [
            [],
            KeyboardInterrupt(),
        ]

        with self.assertRaises(KeyboardInterrupt):
            self.run_evaluation()

        checkpoint = json.loads(
            self.path.read_text(encoding="utf-8")
        )

        self.assertEqual(len(checkpoint["results"]), 1)

        self.retrieve.reset_mock()
        self.retrieve.side_effect = None
        self.retrieve.return_value = []

        report = self.run_evaluation()

        self.assertEqual(self.retrieve.call_count, 2)
        self.assertEqual(len(report["results"]), 3)

    def test_configuration_mismatch(self):
        self.run_evaluation()

        self.configuration = {"k": 5}

        with self.assertRaises(ValueError):
            self.run_evaluation()

    def test_dataset_mismatch(self):
        self.run_evaluation()

        self.questions[0]["expected_answer"] = (
            "Different answer"
        )

        with self.assertRaises(ValueError):
            self.run_evaluation()

    def test_fingerprint_is_deterministic(self):
        self.assertEqual(
            dataset_fingerprint(self.questions),
            dataset_fingerprint(self.questions),
        )

    @patch("evaluation.checkpoint_runner.time.sleep")
    def test_request_delay(self, sleep):
        self.run_evaluation(delay=60)

        self.assertEqual(sleep.call_count, 2)
        sleep.assert_called_with(60)

    def test_negative_delay(self):
        with self.assertRaises(ValueError):
            self.run_evaluation(delay=-1)

    def read_checkpoint(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def seed_partial_failure(self):
        self.retrieve.return_value = [
            {"document_id": "DOC001", "page_number": 1}
        ]
        self.generate.side_effect = [
            "Original [1]",
            EmptyAnswerError("failed"),
            KeyboardInterrupt(),
        ]
        with self.assertRaises(KeyboardInterrupt):
            self.run_evaluation()
        self.generate.side_effect = None
        self.generate.reset_mock()
        self.generate.return_value = "Recovered [1]"
        self.retrieve.reset_mock()
        return self.read_checkpoint()

    def test_retry_failed_and_unprocessed_preserves_success(self):
        original = self.seed_partial_failure()
        report = self.run_evaluation(retry_failed=True)
        self.assertEqual(self.generate.call_count, 2)
        self.assertEqual(
            [call.args[0] for call in self.generate.call_args_list],
            ["Question number 2?", "Question number 3?"],
        )
        self.assertEqual(report["results"][0], original["results"][0])
        self.assertEqual(
            [row["question_id"] for row in report["results"]],
            ["Q001", "Q002", "Q003"],
        )
        self.assertEqual(report["summary"]["failed_answers"], 0)
        self.assertEqual(report["summary"]["generated_answers"], 3)
        backup = self.path.with_name("checkpoint_original.json")
        self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), original)
        self.generate.reset_mock()
        self.run_evaluation(retry_failed=True)
        self.generate.assert_not_called()
        self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), original)

    def test_normal_resume_does_not_retry_failures(self):
        original = self.seed_partial_failure()
        report = self.run_evaluation()
        self.generate.assert_called_once()
        self.assertEqual(report["results"][1], original["results"][1])
        self.assertEqual(report["summary"]["failed_answers"], 1)

    def test_retry_on_fully_processed_checkpoint(self):
        self.seed_partial_failure()
        self.run_evaluation()
        self.generate.reset_mock()
        report = self.run_evaluation(retry_failed=True)
        self.generate.assert_called_once()
        self.assertEqual(report["summary"]["generated_answers"], 3)

    def test_retry_requires_existing_checkpoint(self):
        with self.assertRaises(ValueError):
            self.run_evaluation(retry_failed=True)
        self.assertFalse(self.path.exists())

    @patch("evaluation.checkpoint_runner.time.sleep")
    def test_rate_limit_stops_recovery_after_checkpoint(self, sleep):
        original = self.seed_partial_failure()
        response = httpx.Response(429, request=httpx.Request("POST", "https://example.com"))
        self.generate.side_effect = RateLimitError(
            "rate limit", response=response, body=None
        )
        with self.assertRaises(BenchmarkRateLimited):
            self.run_evaluation(delay=60, retry_failed=True)
        self.generate.assert_called_once()
        sleep.assert_called_once_with(60)
        saved = self.read_checkpoint()["results"]
        self.assertEqual(len(saved), 2)
        self.assertEqual(saved[0], original["results"][0])
        self.assertEqual(saved[1]["generation_error"], "RateLimitError")
        self.assertEqual(saved[1]["generation_status_code"], 429)
        self.generate.reset_mock()
        self.generate.side_effect = None
        report = self.run_evaluation(retry_failed=True)
        self.assertEqual(report["summary"]["generated_answers"], 3)
        self.assertEqual(self.generate.call_count, 2)

    def test_http_429_stops_new_benchmark(self):
        self.retrieve.return_value = [
            {"document_id": "DOC001", "page_number": 1}
        ]
        response = httpx.Response(429, request=httpx.Request("POST", "https://example.com"))
        self.generate.side_effect = APIStatusError(
            "rate limit", response=response, body=None
        )
        with self.assertRaises(BenchmarkRateLimited):
            self.run_evaluation()
        self.generate.assert_called_once()
        self.assertEqual(len(self.read_checkpoint()["results"]), 1)

    def test_retry_does_not_repeat_skipped_results(self):
        self.run_evaluation()
        self.retrieve.reset_mock()
        report = self.run_evaluation(retry_failed=True)
        self.retrieve.assert_not_called()
        self.assertEqual(report["summary"]["skipped_answers"], 3)

    def test_retry_cli_requires_resume(self):
        with self.assertRaises(SystemExit):
            parse_args(["--retry-failed"])

    def test_retry_cli_accepts_resume(self):
        args = parse_args(["--resume", "example", "--retry-failed"])
        self.assertTrue(args.retry_failed)
        self.assertFalse(parse_args([]).retry_failed)

    def test_cli_delay(self):
        args = parse_args(["--delay-seconds", "60"])

        self.assertEqual(args.delay_seconds, 60)

    def test_cli_resume(self):
        args = parse_args([
            "--resume",
            "evaluation/reports/example",
        ])

        self.assertEqual(
            args.resume,
            Path("evaluation/reports/example"),
        )


if __name__ == "__main__":
    unittest.main()
