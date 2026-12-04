import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from answer_generator import (
    generate_answer,
    EmptyAnswerError,
)
from evaluation.answer_runner import (
    evaluate_answer,
    summarize_answer_results,
    run_answer_evaluation,
)


def make_response(content):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=20,
        ),
    )


class TestGenerationReliability(unittest.TestCase):

    def setUp(self):
        self.matches = [
            {
                "document_id": "DOC001",
                "filename": "report.pdf",
                "page_number": 1,
                "text": "The annual revenue was $25 million.",
            }
        ]

        self.question = {
            "question_id": "Q001",
            "question": "What was the annual revenue?",
            "category": "financial",
            "question_type": "numerical",
            "difficulty": "easy",
            "split": "development",
            "expected_answer": "$25 million",
            "relevant_sources": [
                {
                    "document_id": "DOC001",
                    "page_number": 1,
                }
            ],
        }

        self.client = MagicMock()
        self.create = self.client.chat.completions.create

    def test_success_without_retry(self):
        self.create.return_value = make_response(
            "$25 million [1]"
        )

        answer = generate_answer(
            self.question["question"],
            self.matches,
            client=self.client,
        )

        self.assertEqual(answer, "$25 million [1]")
        self.assertEqual(self.create.call_count, 1)

    def test_retry_empty_response(self):
        self.create.side_effect = [
            make_response(""),
            make_response("$25 million [1]"),
        ]

        answer = generate_answer(
            self.question["question"],
            self.matches,
            client=self.client,
        )

        self.assertEqual(answer, "$25 million [1]")
        self.assertEqual(self.create.call_count, 2)

    def test_retry_none_response(self):
        self.create.side_effect = [
            make_response(None),
            make_response("$25 million [1]"),
        ]

        answer = generate_answer(
            self.question["question"],
            self.matches,
            client=self.client,
        )

        self.assertEqual(answer, "$25 million [1]")
        self.assertEqual(self.create.call_count, 2)

    def test_repeated_empty_response(self):
        self.create.return_value = make_response("")

        with self.assertRaises(EmptyAnswerError):
            generate_answer(
                self.question["question"],
                self.matches,
                client=self.client,
            )

        self.assertEqual(self.create.call_count, 2)

    def test_failure_recorded(self):
        generate = MagicMock(
            side_effect=EmptyAnswerError("Empty answer")
        )

        result = evaluate_answer(
            self.question,
            lambda question, k: self.matches,
            generate,
            {"DOC001": "DOC001"},
        )

        self.assertTrue(result["generation_failed"])
        self.assertFalse(result["generation_skipped"])
        self.assertEqual(
            result["generation_error"],
            "EmptyAnswerError",
        )

    def test_failed_answer_summary(self):
        generate = MagicMock(
            side_effect=EmptyAnswerError("Empty answer")
        )

        result = evaluate_answer(
            self.question,
            lambda question, k: self.matches,
            generate,
            {"DOC001": "DOC001"},
        )

        summary = summarize_answer_results([result])

        self.assertEqual(summary["failed_answers"], 1)
        self.assertEqual(summary["generated_answers"], 0)
        self.assertEqual(summary["skipped_answers"], 0)
        self.assertEqual(
            summary["generation_failure_rate"], 1.0
        )

    def test_successful_answer_not_failed(self):
        result = evaluate_answer(
            self.question,
            lambda question, k: self.matches,
            lambda question, matches: "$25 million [1]",
            {"DOC001": "DOC001"},
        )

        self.assertFalse(result["generation_failed"])
        self.assertIsNone(result["generation_error"])

    def test_unexpected_errors_not_hidden(self):
        generate = MagicMock(
            side_effect=RuntimeError("Programming error")
        )

        with self.assertRaises(RuntimeError):
            evaluate_answer(
                self.question,
                lambda question, k: self.matches,
                generate,
                {"DOC001": "DOC001"},
            )

    def test_batch_continues_after_failure(self):
        second_question = {
            **self.question,
            "question_id": "Q002",
            "question": "How much revenue was reported?",
        }

        generate = MagicMock(
            side_effect=[
                EmptyAnswerError("Empty answer"),
                "$25 million [1]",
            ]
        )

        report = run_answer_evaluation(
            [self.question, second_question],
            lambda question, k: self.matches,
            generate,
            {"DOC001": "DOC001"},
        )

        self.assertEqual(len(report["results"]), 2)
        self.assertEqual(
            report["summary"]["failed_answers"], 1
        )
        self.assertEqual(
            report["summary"]["generated_answers"], 1
        )


if __name__ == "__main__":
    unittest.main()
