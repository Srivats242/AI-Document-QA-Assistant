import unittest

from evaluation.answer_metrics import evaluate_citation_relevance


class TestCitationRelevance(unittest.TestCase):

    def setUp(self):
        self.sources = ["DOC001:page:1", "DOC001:page:2"]
        self.relevant = {"DOC001:page:1"}

    def test_relevant_citation(self):
        result = evaluate_citation_relevance(
            "Answer [1].", self.sources, self.relevant
        )
        self.assertEqual(result["citation_precision"], 1.0)
        self.assertEqual(result["citation_recall"], 1.0)

    def test_irrelevant_citation(self):
        result = evaluate_citation_relevance(
            "Answer [2].", self.sources, self.relevant
        )
        self.assertEqual(result["citation_precision"], 0.0)
        self.assertEqual(result["citation_recall"], 0.0)

    def test_mixed_citations(self):
        result = evaluate_citation_relevance(
            "Answer [1] [2].", self.sources, self.relevant
        )
        self.assertEqual(result["citation_precision"], 0.5)
        self.assertEqual(result["citation_recall"], 1.0)

    def test_repeated_citations(self):
        result = evaluate_citation_relevance(
            "Answer [1] [1].", self.sources, self.relevant
        )
        self.assertEqual(len(result["cited_sources"]), 1)

    def test_invalid_citation(self):
        result = evaluate_citation_relevance(
            "Answer [9].", self.sources, self.relevant
        )
        self.assertEqual(result["cited_sources"], [])
        self.assertEqual(result["citation_precision"], 0.0)

    def test_missing_citations(self):
        result = evaluate_citation_relevance(
            "No evidence.", self.sources, self.relevant
        )
        self.assertEqual(result["citation_recall"], 0.0)


if __name__ == "__main__":
    unittest.main()
