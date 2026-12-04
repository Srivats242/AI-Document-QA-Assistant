import unittest

from citation_utils import normalize_citations
from evaluation.answer_metrics import (
    extract_citations,
    evaluate_citations,
)


class TestCitationNormalization(unittest.TestCase):

    def test_unicode_citation(self):
        self.assertEqual(
            normalize_citations("Answer\u30101\u3011"),
            "Answer[1]",
        )

    def test_multiple_citations(self):
        self.assertEqual(
            normalize_citations("\u30101\u3011\u30102\u3011"),
            "[1][2]",
        )

    def test_standard_citations_unchanged(self):
        self.assertEqual(
            normalize_citations("Answer [1][2]"),
            "Answer [1][2]",
        )

    def test_mixed_formats(self):
        self.assertEqual(
            normalize_citations("Answer [1]\u30102\u3011"),
            "Answer [1][2]",
        )

    def test_no_citations(self):
        self.assertEqual(
            normalize_citations("Insufficient evidence."),
            "Insufficient evidence.",
        )

    def test_non_numeric_brackets_preserved(self):
        self.assertEqual(
            normalize_citations("\u3010Note\u3011"),
            "\u3010Note\u3011",
        )

    def test_extract_alternative_citations(self):
        self.assertEqual(
            extract_citations("\u30101\u3011 [2]"),
            [1, 2],
        )

    def test_invalid_citation_still_detected(self):
        result = evaluate_citations(
            "\u301099\u3011",
            total_sources=10,
        )

        self.assertEqual(result["invalid_citations"], 1)
        self.assertEqual(result["valid_citations"], 0)


if __name__ == "__main__":
    unittest.main()
