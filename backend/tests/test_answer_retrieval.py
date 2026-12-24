import unittest
from unittest.mock import Mock

from answer_retrieval import retrieve_answer_context
from evaluation.retrieval import create_retriever


class TestAnswerRetrieval(unittest.TestCase):
    def setUp(self):
        self.collection = Mock()
        self.model = Mock()
        self.model.encode.return_value.tolist.return_value = [[0.1, 0.2]]
        self.collection.count.return_value = 3
        metadata = {"document_id": "doc", "filename": "sample.pdf"}
        self.collection.query.return_value = {
            "documents": [["Water treatment.", "More water evidence.", "Other page."]],
            "metadatas": [[
                {**metadata, "page_number": 1},
                {**metadata, "page_number": 1},
                {**metadata, "page_number": 2},
            ]],
            "distances": [[0.1, 0.2, 0.3]],
        }
        self.collection.get.side_effect = lambda **kwargs: (
            {
                "ids": ["doc_chunk_0", "doc_chunk_1", "doc_chunk_2"],
                "documents": [
                    "Water treatment.", "More water evidence.", "x" * 2500
                ],
            }
            if kwargs["where"]["$and"][1]["page_number"] == 1
            else {"ids": ["doc_chunk_3"], "documents": ["Other page."]}
        )

    @staticmethod
    def rerank(question, matches):
        return [
            {**match, "relevance_score": float(3 - index)}
            for index, match in enumerate(matches)
        ]

    def test_matches_evaluated_retrieval_configuration(self):
        question = "What is water treatment?"
        production = retrieve_answer_context(
            question, 10, self.collection, self.model, self.rerank
        )
        benchmark = create_retriever(
            self.collection, self.model, strategy="full",
            rerank_fn=self.rerank, expand_context=True,
            max_chars_per_page=2000,
        )(question, 10)

        self.assertEqual(production, benchmark)
        self.assertEqual([match["page_number"] for match in production], [1, 2])
        self.assertIn("More water evidence.", production[0]["text"])
        self.assertTrue(all(len(match["text"]) <= 2000 for match in production))
        self.assertEqual(production[0]["document_id"], "doc")

    def test_empty_collection(self):
        self.collection.count.return_value = 0
        self.assertEqual(retrieve_answer_context(
            "Question?", 10, self.collection, self.model, self.rerank
        ), [])
        self.collection.get.assert_not_called()

    def test_limit(self):
        for limit in (0, 11):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                retrieve_answer_context(
                    "Question?", limit, self.collection, self.model, self.rerank
                )
        self.collection.query.assert_not_called()
