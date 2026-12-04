import unittest
from unittest.mock import Mock

from context_expander import (
    chunk_sort_key,
    merge_chunks,
    expand_page_context,
)


class TestContextExpander(unittest.TestCase):

    def setUp(self):
        self.collection = Mock()

        self.match = {
            "document_id": "DOC001",
            "filename": "example.pdf",
            "page_number": 2,
            "text": "Original passage.",
            "distance": 0.2,
            "relevance_score": 4.5
        }

        self.collection.get.return_value = {
            "ids": [
                "DOC001_chunk_10",
                "DOC001_chunk_9"
            ],
            "documents": [
                "Additional evidence.",
                "Original passage."
            ]
        }

    def test_numeric_chunk_sorting(self):
        ids = ["doc_chunk_10", "doc_chunk_2"]

        self.assertEqual(
            sorted(ids, key=chunk_sort_key),
            ["doc_chunk_2", "doc_chunk_10"]
        )

    def test_merge_chunks(self):
        self.assertEqual(
            merge_chunks(["First passage.", "Second passage."]),
            "First passage.\nSecond passage."
        )

    def test_remove_overlap(self):
        overlap = "This is overlapping text."

        result = merge_chunks([
            "Beginning. " + overlap,
            overlap + " Additional evidence."
        ])

        self.assertEqual(result.count(overlap), 1)
        self.assertIn("Additional evidence.", result)

    def test_duplicate_chunks(self):
        self.assertEqual(
            merge_chunks(["Same text.", "Same text."]),
            "Same text."
        )

    def test_empty_chunks(self):
        self.assertEqual(merge_chunks(["", " "]), "")

    def test_expand_context(self):
        result = expand_page_context(
            [self.match],
            self.collection
        )

        self.assertEqual(
            result[0]["text"],
            "Original passage.\nAdditional evidence."
        )

    def test_preserve_metadata(self):
        result = expand_page_context(
            [self.match],
            self.collection
        )[0]

        for key in self.match:
            if key != "text":
                self.assertEqual(result[key], self.match[key])

    def test_original_match_not_modified(self):
        expand_page_context(
            [self.match],
            self.collection
        )

        self.assertEqual(
            self.match["text"],
            "Original passage."
        )

    def test_empty_page_fallback(self):
        self.collection.get.return_value = {
            "ids": [],
            "documents": []
        }

        result = expand_page_context(
            [self.match],
            self.collection
        )

        self.assertEqual(
            result[0]["text"],
            self.match["text"]
        )

    def test_context_limit(self):
        result = expand_page_context(
            [self.match],
            self.collection,
            max_chars_per_page=20
        )

        self.assertLessEqual(len(result[0]["text"]), 20)
        self.assertIn("Original passage.", result[0]["text"])

    def test_cache_repeated_pages(self):
        expand_page_context(
            [self.match, self.match],
            self.collection
        )

        self.collection.get.assert_called_once()

    def test_invalid_context_limit(self):
        with self.assertRaises(ValueError):
            expand_page_context(
                [self.match],
                self.collection,
                max_chars_per_page=0
            )

    def test_empty_matches(self):
        self.assertEqual(
            expand_page_context([], self.collection),
            []
        )

        self.collection.get.assert_not_called()

    def test_document_and_page_filter(self):
        expand_page_context(
            [self.match],
            self.collection
        )

        self.collection.get.assert_called_once_with(
            where={
                "$and": [
                    {"document_id": "DOC001"},
                    {"page_number": 2}
                ]
            },
            include=["documents"]
        )

    def test_mismatched_fields(self):
        self.collection.get.return_value = {
            "ids": ["DOC001_chunk_1"],
            "documents": []
        }

        with self.assertRaises(ValueError):
            expand_page_context(
                [self.match],
                self.collection
            )


if __name__ == "__main__":
    unittest.main()
