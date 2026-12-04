import unittest

from rag_prompt import build_rag_prompt


class TestNumericalGrounding(unittest.TestCase):

    def setUp(self):
        self.matches = [
            {
                "filename": "report.pdf",
                "page_number": 5,
                "text": "The total annual revenue was $25 million."
            }
        ]

        self.prompt = build_rag_prompt(
            "What was the annual revenue?",
            self.matches
        )

    def test_numerical_accuracy_rules(self):
        self.assertIn(
            "Numerical accuracy and evidence interpretation:",
            self.prompt
        )

    def test_exact_numerical_values(self):
        self.assertIn(
            "Preserve exact numerical values",
            self.prompt
        )

    def test_distinguish_metrics(self):
        self.assertIn(
            "Distinguish between totals, subtotals",
            self.prompt
        )

    def test_table_interpretation(self):
        self.assertIn(
            "verify the row label, column heading, year, and unit",
            self.prompt
        )

    def test_definition_priority(self):
        self.assertIn(
            "prioritize an explicit definition",
            self.prompt
        )

    def test_section_attribution(self):
        self.assertIn(
            "Do not attribute information to a specific document section",
            self.prompt
        )

    def test_existing_rules_preserved(self):
        for section in [
            "Evidence rules:",
            "Citation rules:",
            "Answer style:"
        ]:
            with self.subTest(section=section):
                self.assertIn(section, self.prompt)

    def test_source_content_preserved(self):
        self.assertIn(
            "The total annual revenue was $25 million.",
            self.prompt
        )

        self.assertIn(
            "[1] Document: report.pdf",
            self.prompt
        )


if __name__ == "__main__":
    unittest.main()
