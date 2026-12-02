import unittest
from unittest.mock import Mock

from evaluation.answer_runner import (
    run_answer_evaluation,
    summarize_answer_results,
)


class TestAnswerBatch(unittest.TestCase):

    def setUp(self):
        self.questions = [
            {
                "question_id": f"Q{i:03d}",
                "question": f"Sample question {i}?",
                "expected_answer": "Sample answer.",
                "category": "technical",
                "question_type": "factual",
                "difficulty": "easy",
                "split": "development",
                "relevant_sources": [
                    {
                        "document_id": "DOC001",
                        "page_number": 1,
                    }
                ],
            }
            for i in range(1, 4)
        ]

        self.matches = [
            {
                "document_id": "runtime001",
                "filename": "sample.pdf",
                "page_number": 1,
                "text": "Sample answer.",
            }
        ]

        self.retrieve = Mock(return_value=self.matches)
        self.generate = Mock(return_value="Sample answer [1].")
        self.document_map = {"runtime001": "DOC001"}

    def run_batch(self, k=5):
        return run_answer_evaluation(
            self.questions,
            self.retrieve,
            self.generate,
            self.document_map,
            k,
        )

    def test_batch_question_count(self):
        report = self.run_batch()

        self.assertEqual(len(report["results"]), 3)
        self.assertEqual(
            report["summary"]["total_questions"], 3
        )

    def test_generation_call_count(self):
        self.run_batch()

        self.assertEqual(self.retrieve.call_count, 3)
        self.assertEqual(self.generate.call_count, 3)

    def test_perfect_citations(self):
        summary = self.run_batch()["summary"]

        self.assertEqual(summary["citation_coverage"], 1.0)
        self.assertEqual(summary["citation_validity_rate"], 1.0)
        self.assertEqual(
            summary["average_citation_precision"], 1.0
        )
        self.assertEqual(
            summary["average_citation_recall"], 1.0
        )

    def test_mixed_citations(self):
        self.generate.side_effect = [
            "Answer [1].",
            "Answer [1] [9].",
            "Answer without citations.",
        ]

        summary = self.run_batch()["summary"]

        self.assertAlmostEqual(
            summary["citation_validity_rate"], 2 / 3
        )
        self.assertAlmostEqual(
            summary["citation_coverage"], 2 / 3
        )

    def test_empty_results(self):
        summary = summarize_answer_results([])

        self.assertEqual(summary["total_questions"], 0)
        self.assertEqual(summary["citation_validity_rate"], 0.0)
        self.assertEqual(summary["average_total_latency_ms"], 0.0)

    def test_skipped_generation(self):
        self.retrieve.return_value = []

        summary = self.run_batch()["summary"]

        self.assertEqual(summary["generated_answers"], 0)
        self.assertEqual(summary["skipped_answers"], 3)
        self.assertEqual(
            summary["average_generation_latency_ms"], 0.0
        )
        self.generate.assert_not_called()

    def test_invalid_k(self):
        with self.assertRaises(ValueError):
            self.run_batch(k=0)

    def test_invalid_dataset(self):
        self.questions[0]["question"] = ""

        with self.assertRaises(ValueError):
            self.run_batch()

        self.retrieve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
