import unittest

from evaluation.answer_metrics import (
    extract_citations,
    evaluate_citations,
)


class TestAnswerMetrics(unittest.TestCase):

    def test_extract_single_citation(self):
        self.assertEqual(
            extract_citations("The answer is supported [1]."),
            [1],
        )

    def test_extract_multiple_citations(self):
        self.assertEqual(
            extract_citations("First [1]. Second [2]."),
            [1, 2],
        )

    def test_extract_repeated_citations(self):
        self.assertEqual(
            extract_citations("First [2]. Again [2]."),
            [2, 2],
        )

    def test_extract_double_digit_citation(self):
        self.assertEqual(
            extract_citations("Supported by [10]."),
            [10],
        )

    def test_extract_no_citations(self):
        self.assertEqual(
            extract_citations("No references provided."),
            [],
        )

    def test_ignore_non_numeric_brackets(self):
        self.assertEqual(
            extract_citations("Example [text] [1]."),
            [1],
        )

    def test_all_citations_valid(self):
        result = evaluate_citations("Answer [1] [2].", 2)

        self.assertEqual(result["valid_citations"], 2)
        self.assertEqual(result["invalid_citations"], 0)
        self.assertEqual(result["citation_validity_rate"], 1.0)
        self.assertTrue(result["has_citations"])

    def test_mixed_valid_and_invalid_citations(self):
        result = evaluate_citations("Answer [1] [5].", 3)

        self.assertEqual(result["valid_citations"], 1)
        self.assertEqual(result["invalid_citations"], 1)
        self.assertEqual(result["invalid_references"], [5])
        self.assertEqual(result["citation_validity_rate"], 0.5)

    def test_zero_citation_is_invalid(self):
        result = evaluate_citations("Answer [0].", 3)

        self.assertEqual(result["invalid_references"], [0])
        self.assertEqual(result["citation_validity_rate"], 0.0)

    def test_answer_without_citations(self):
        result = evaluate_citations("Insufficient information.", 3)

        self.assertFalse(result["has_citations"])
        self.assertEqual(result["total_citations"], 0)
        self.assertEqual(result["citation_validity_rate"], 0.0)

    def test_unique_citation_count(self):
        result = evaluate_citations("Answer [1] [1] [2].", 2)

        self.assertEqual(result["total_citations"], 3)
        self.assertEqual(result["unique_citations"], 2)

    def test_no_available_sources(self):
        result = evaluate_citations("Answer [1].", 0)

        self.assertEqual(result["invalid_citations"], 1)
        self.assertEqual(result["citation_validity_rate"], 0.0)

    def test_negative_source_count(self):
        with self.assertRaises(ValueError):
            evaluate_citations("Answer [1].", -1)


if __name__ == "__main__":
    unittest.main()
