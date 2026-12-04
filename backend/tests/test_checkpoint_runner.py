import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import MagicMock, patch

from evaluation.checkpoint_runner import (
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

    def run_evaluation(self, delay=0):
        return run_checkpointed_evaluation(
            self.questions,
            self.retrieve,
            self.generate,
            {"DOC001": "DOC001"},
            self.configuration,
            self.path,
            delay_seconds=delay,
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
