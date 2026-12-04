import unittest

from context_expander import select_relevant_context

class TestQueryAwareContext(unittest.TestCase):

    def setUp(self):
        self.chunks = [
            "A definition explains the meaning of psychology.",
            "This passage discusses unrelated historical events.",
            "This passage describes educational opportunities.",
            "Original passage about critical thinking."
        ]

        self.original = self.chunks[-1]

    def test_select_relevant_distant_chunk(self):
        result = select_relevant_context(
            "What is the definition of psychology?",
            self.chunks,
            self.original,
            100
        )

        self.assertIn(self.chunks[0], result)
        self.assertIn(self.original, result)

    def test_preserve_original_chunk(self):
        result = select_relevant_context(
            "Historical events",
            self.chunks,
            self.original,
            100
        )

        self.assertIn(self.original, result)

    def test_respect_context_budget(self):
        result = select_relevant_context(
            "Definition of psychology",
            self.chunks,
            self.original,
            100
        )

        self.assertLessEqual(len(result), 100)

    def test_preserve_document_order(self):
        result = select_relevant_context(
            "Definition of psychology",
            self.chunks,
            self.original,
            100
        )

        self.assertLess(
            result.index(self.chunks[0]),
            result.index(self.original)
        )

    def test_missing_original_chunk(self):
        result = select_relevant_context(
            "Question",
            self.chunks,
            "Missing original passage.",
            100
        )

        self.assertEqual(
            result,
            "Missing original passage."
        )

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            select_relevant_context(
                "Question",
                self.chunks,
                self.original,
                0
            )

    def test_original_exceeds_budget(self):
        result = select_relevant_context(
            "Question",
            self.chunks,
            self.original,
            10
        )

        self.assertEqual(result, self.original[:10])

    def test_nonconsecutive_chunks_are_separated(self):
        result = select_relevant_context(
            "Definition of psychology",
            self.chunks,
            self.original,
            100
        )

        self.assertIn("\n...\n", result)

if __name__ == "__main__":
    unittest.main()
