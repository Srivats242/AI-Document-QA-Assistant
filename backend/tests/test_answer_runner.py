import unittest
from unittest.mock import Mock

from evaluation.answer_runner import evaluate_answer

class TestAnswerRunner(unittest.TestCase):

    def setUp(self):
        self.question = {
            "question_id": "Q001",
            "question": "What is TCP?",
            "expected_answer": "Transmission Control Protocol.",
            "category": "technical",
            "question_type": "factual",
            "difficulty": "easy",
            "split": "development",
            "relevant_sources": [
                {
                    "document_id": "DOC001",
                    "page_number": 2,
                }
            ],
        }

        self.matches = [
            {
                "document_id": "runtime001",
                "filename": "sample.pdf",
                "page_number": 2,
                "text": "TCP stands for Transmission Control Protocol.",
            }
        ]

        self.document_map = {"runtime001": "DOC001"}
        self.retrieve = Mock(return_value=self.matches)
        self.generate = Mock(
            return_value="Transmission Control Protocol [1]."
        )

    def evaluate(self, k=5):
        return evaluate_answer(
            self.question,
            self.retrieve,
            self.generate,
            self.document_map,
            k,
        )

    def test_generated_answer(self):
        result = self.evaluate()
        self.assertEqual(
            result["generated_answer"],
            "Transmission Control Protocol [1].",
        )

    def test_expected_answer(self):
        result = self.evaluate()
        self.assertEqual(
            result["expected_answer"],
            self.question["expected_answer"],
        )

    def test_retrieval_arguments(self):
        self.evaluate(k=10)
        self.retrieve.assert_called_once_with(
            self.question["question"], 10
        )

    def test_generation_arguments(self):
        self.evaluate()
        self.generate.assert_called_once_with(
            self.question["question"], self.matches
        )

    def test_source_mapping(self):
        result = self.evaluate()
        self.assertEqual(
            result["retrieved_sources"],
            ["DOC001:page:2"],
        )

    def test_citation_validity(self):
        result = self.evaluate()
        self.assertEqual(
            result["citation_metrics"]["citation_validity_rate"],
            1.0,
        )

    def test_citation_relevance(self):
        result = self.evaluate()
        self.assertEqual(
            result["citation_relevance"]["citation_precision"],
            1.0,
        )
        self.assertEqual(
            result["citation_relevance"]["citation_recall"],
            1.0,
        )

    def test_latency(self):
        result = self.evaluate()
        self.assertGreaterEqual(result["retrieval_latency_ms"], 0)
        self.assertGreaterEqual(result["generation_latency_ms"], 0)
        self.assertAlmostEqual(
            result["total_latency_ms"],
            result["retrieval_latency_ms"]
            + result["generation_latency_ms"],
        )

    def test_empty_retrieval(self):
        self.retrieve.return_value = []
        result = self.evaluate()

        self.generate.assert_not_called()
        self.assertTrue(result["generation_skipped"])
        self.assertEqual(result["total_sources"], 0)
        self.assertEqual(result["generation_latency_ms"], 0.0)

    def test_invalid_citation(self):
        self.generate.return_value = "Answer [9]."
        result = self.evaluate()

        self.assertEqual(
            result["citation_metrics"]["invalid_citations"],
            1,
        )

    def test_invalid_k(self):
        with self.assertRaises(ValueError):
            self.evaluate(k=0)

    def test_unmapped_document(self):
        self.document_map = {}

        with self.assertRaises(KeyError):
            self.evaluate()

        self.generate.assert_not_called()

if __name__ == "__main__":
    unittest.main()
