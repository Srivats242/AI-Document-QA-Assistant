import unittest
from unittest.mock import Mock, patch

from seed_demo import SAMPLE_FILENAME, main, sample_pdf_bytes, seed_pdf


class TestSeedDemo(unittest.TestCase):
    def test_sample_pdf_indexes_two_pages_and_is_repeatable(self):
        store = Mock()
        store.get_document_by_hash.return_value = None
        data = sample_pdf_bytes()
        self.assertEqual(data, sample_pdf_bytes())
        document_id, created = seed_pdf(data, SAMPLE_FILENAME, store)
        self.assertTrue(created)
        stored_id, filename, chunks = store.store_document.call_args.args
        self.assertEqual(stored_id, document_id)
        self.assertEqual(filename, SAMPLE_FILENAME)
        self.assertEqual({chunk["page_number"] for chunk in chunks}, {1, 2})
        self.assertIn("Fictional Maple Library", chunks[0]["text"])
        store.get_document_by_hash.return_value = {"document_id": document_id}
        self.assertEqual(seed_pdf(data, SAMPLE_FILENAME, store), (document_id, False))
        store.store_document.assert_called_once()

    def test_reject_invalid_pdf(self):
        store = Mock()
        with self.assertRaises(ValueError):
            seed_pdf(b"not-a-pdf", "invalid.pdf", store)
        store.store_document.assert_not_called()

    @patch("sys.argv", ["seed_demo", "--public-pdf", "private.pdf"])
    @patch("seed_demo.get_config")
    def test_explicit_public_confirmation_required(self, config):
        with self.assertRaises(SystemExit):
            main()
        config.assert_not_called()

    @patch("sys.argv", ["seed_demo", "--sample"])
    @patch("seed_demo.get_config")
    def test_seed_refuses_local_index(self, config):
        config.return_value.environment = "development"
        with self.assertRaises(SystemExit):
            main()
