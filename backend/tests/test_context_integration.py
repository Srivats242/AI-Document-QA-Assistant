import unittest
from unittest.mock import Mock, patch

from evaluation.retrieval import create_retriever
from evaluation.run_answer_benchmark import parse_args


class TestContextIntegration(unittest.TestCase):

    def setUp(self):
        self.collection = Mock()
        self.model = Mock()

        self.matches = [
            {
                "document_id": "DOC001",
                "filename": "example.pdf",
                "page_number": 2,
                "text": "Original passage.",
                "distance": 0.2
            }
        ]

        self.collection.get.return_value = {
            "ids": [
                "DOC001_chunk_1",
                "DOC001_chunk_2"
            ],
            "documents": [
                "Original passage.",
                "Additional answer evidence."
            ]
        }

    @patch("evaluation.retrieval.run_search_pipeline")
    def test_expansion_disabled_by_default(self, pipeline):
        pipeline.return_value = self.matches

        retrieve = create_retriever(
            self.collection,
            self.model,
            strategy="vector"
        )

        self.assertEqual(
            retrieve("Question?", 5),
            self.matches
        )

        self.collection.get.assert_not_called()

    @patch("evaluation.retrieval.run_search_pipeline")
    def test_expansion_enabled(self, pipeline):
        pipeline.return_value = self.matches

        retrieve = create_retriever(
            self.collection,
            self.model,
            strategy="vector",
            expand_context=True
        )

        result = retrieve("Question?", 5)

        self.assertIn(
            "Additional answer evidence.",
            result[0]["text"]
        )

        self.assertEqual(
            result[0]["page_number"], 2
        )

        self.collection.get.assert_called_once()

    @patch("evaluation.retrieval.run_search_pipeline")
    def test_context_limit(self, pipeline):
        pipeline.return_value = self.matches

        retrieve = create_retriever(
            self.collection,
            self.model,
            strategy="vector",
            expand_context=True,
            max_chars_per_page=20
        )

        result = retrieve("Question?", 5)

        self.assertLessEqual(
            len(result[0]["text"]), 20
        )

    @patch("evaluation.retrieval.run_search_pipeline")
    def test_empty_retrieval(self, pipeline):
        pipeline.return_value = []

        retrieve = create_retriever(
            self.collection,
            self.model,
            strategy="vector",
            expand_context=True
        )

        self.assertEqual(
            retrieve("Question?", 5), []
        )

        self.collection.get.assert_not_called()

    def test_cli_default(self):
        args = parse_args([])

        self.assertFalse(args.expand_context)

    def test_cli_expansion_flag(self):
        args = parse_args(["--expand-context"])

        self.assertTrue(args.expand_context)

    def test_invalid_context_limit(self):
        with self.assertRaises(ValueError):
            create_retriever(
                self.collection,
                self.model,
                strategy="vector",
                max_chars_per_page=0
            )


if __name__ == "__main__":
    unittest.main()
