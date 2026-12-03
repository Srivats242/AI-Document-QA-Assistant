import json
import tempfile
import unittest

from evaluation.run_answer_benchmark import (
    parse_args,
    select_questions,
    save_answer_report,
)


class TestRunAnswerBenchmark(unittest.TestCase):

    def test_default_arguments(self):
        args = parse_args([])

        self.assertEqual(args.split, "development")
        self.assertEqual(args.k, 10)
        self.assertEqual(args.limit, 5)

    def test_custom_arguments(self):
        args = parse_args([
            "--split", "test",
            "--k", "5",
            "--limit", "10",
        ])

        self.assertEqual(args.split, "test")
        self.assertEqual(args.k, 5)
        self.assertEqual(args.limit, 10)

    def test_invalid_k(self):
        with self.assertRaises(SystemExit):
            parse_args(["--k", "0"])

    def test_invalid_limit(self):
        with self.assertRaises(SystemExit):
            parse_args(["--limit", "0"])

    def test_invalid_split(self):
        with self.assertRaises(SystemExit):
            parse_args(["--split", "invalid"])

    def test_select_questions(self):
        questions = [
            {"question_id": "Q001", "split": "development"},
            {"question_id": "Q002", "split": "test"},
            {"question_id": "Q003", "split": "test"},
        ]

        selected = select_questions(questions, "test", 1)

        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["question_id"], "Q002")

    def test_save_report(self):
        report = {
            "summary": {"total_questions": 1},
            "results": [],
        }

        with tempfile.TemporaryDirectory() as directory:
            path = save_answer_report(report, directory)

            self.assertTrue(path.exists())
            self.assertEqual(path.name, "answer_evaluation.json")

            saved = json.loads(
                path.read_text(encoding="utf-8")
            )

            self.assertEqual(saved, report)


if __name__ == "__main__":
    unittest.main()
