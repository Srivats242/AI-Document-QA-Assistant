"""Offline regression tests for the public release checks."""

from contextlib import redirect_stdout, redirect_stderr
from email.message import Message
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import verify_demo as demo


FRONT = "https://demo.example.org"
API = "https://api.example.org"
REV = "a" * 40


class Verification(unittest.TestCase):
    def setUp(self):
        self.doc = dict(document_id="abc", filename=demo.SAMPLE, indexed_pages=2, total_chunks=3)
        self.inventory = dict(count=1, documents=[self.doc])
        self.stats = dict(total_documents=1, total_indexed_pages=2, total_chunks=3)
        self.source = dict(document_id="abc", filename=demo.SAMPLE, page_number=1,
                           text="Borrow up to 8 books for 21 days.", citation="[1]")
        self.answer = dict(question=demo.QUESTION, answer="8 books for 21 days [1].",
                           total_sources=1, sources=[self.source])
        self.search = dict(question=demo.QUESTION, total_matches=1, matches=[self.source])
        self.headers = Message()
        self.headers["Content-Type"] = "application/json; charset=utf-8"
        self.headers["Access-Control-Allow-Origin"] = FRONT
        self.passed = []

    def test_sample_answer(self):
        demo.check_answer(self.answer, self.doc)

    def test_unencrypted_endpoint(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('http://demo.example.org')

    def test_embedded_credentials(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://u:p@example.org')

    def test_path_in_origin(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://example.org/prefix')

    def test_query_in_origin(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://example.org?token=a')

    def test_ambiguous_authority(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://demo.example.org:8443')

    def test_empty_dns_label(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://demo..org')

    def test_overlong_dns_label(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx.org')

    def test_leading_hyphen(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://-test.example.org')

    def test_loopback_literal(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://127.0.0.1')

    def test_header_injection(self):
        with self.assertRaises(demo.CheckFailed):
            demo.origin('https://demo.example.org\r\nOrigin: other')

    def test_valid_hyphenated_host(self):
        self.assertEqual(demo.origin("https://qa-2.example.org"), "https://qa-2.example.org")

    def test_redirect_refusal(self):
        with self.assertRaises(demo.CheckFailed):
            demo.NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.org")

    def test_cors_wildcard(self):
        self.headers.replace_header("Access-Control-Allow-Origin", "*")
        with self.assertRaises(demo.CheckFailed):
            demo.decode(self.headers, b"{}", FRONT)

    def test_missing_origin_header(self):
        del self.headers["Access-Control-Allow-Origin"]
        with self.assertRaises(demo.CheckFailed):
            demo.decode(self.headers, b"{}", FRONT)

    def test_proxy_html_as_json(self):
        self.headers.replace_header("Content-Type", "text/html")
        with self.assertRaises(demo.CheckFailed):
            demo.decode(self.headers, b"{}", FRONT)

    def test_truncated_json(self):
        with self.assertRaises(demo.CheckFailed):
            demo.decode(self.headers, b"{", FRONT)

    def test_invalid_utf8_body(self):
        with self.assertRaises(demo.CheckFailed):
            demo.decode(self.headers, b"\xff", FRONT)

    def test_array_instead_of_api_object(self):
        with self.assertRaises(demo.CheckFailed):
            demo.decode(self.headers, b"[]", FRONT)

    def test_json_charset_parameter(self):
        self.assertEqual(demo.decode(self.headers, b"{}", FRONT), {})

    def test_generic_landing_page(self):
        self.headers.replace_header("Content-Type", "text/html")
        with self.assertRaises(demo.CheckFailed):
            demo.check_frontend(self.headers, b"<html>Welcome</html>")

    def test_degraded_health(self):
        with self.assertRaises(demo.CheckFailed):
            demo.check_health({"status": "starting"})

    def test_write_enabled_demo(self):
        with self.assertRaises(demo.CheckFailed):
            demo.check_permissions({"read_only_demo": False})

    def test_string_permission_flag(self):
        with self.assertRaises(demo.CheckFailed):
            demo.check_permissions({"read_only_demo": "true"})

    def test_missing_capability(self):
        with self.assertRaises(demo.CheckFailed):
            demo.check_permissions({})

    def test_empty_library(self):
        with self.assertRaises(demo.CheckFailed):
            demo.check_inventory({"count": 0, "documents": []})

    def test_unexpected_extra_document(self):
        self.inventory["documents"].append(dict(self.doc))
        with self.assertRaises(demo.CheckFailed):
            demo.check_inventory(self.inventory)

    def test_boolean_document_count(self):
        self.inventory["count"] = True
        with self.assertRaises(demo.CheckFailed):
            demo.check_inventory(self.inventory)

    def test_unapproved_sample(self):
        self.doc["filename"] = 'personal.pdf'
        with self.assertRaises(demo.CheckFailed):
            demo.check_inventory(self.inventory)

    def test_missing_document_id(self):
        self.doc["document_id"] = ' '
        with self.assertRaises(demo.CheckFailed):
            demo.check_inventory(self.inventory)

    def test_partial_index(self):
        self.doc["indexed_pages"] = 1
        with self.assertRaises(demo.CheckFailed):
            demo.check_inventory(self.inventory)

    def test_insufficient_chunks(self):
        self.doc["total_chunks"] = 1
        with self.assertRaises(demo.CheckFailed):
            demo.check_inventory(self.inventory)

    def test_total_documents_drift(self):
        self.stats["total_documents"] = 2
        with self.assertRaises(demo.CheckFailed):
            demo.check_stats(self.stats, self.doc)

    def test_total_chunks_drift(self):
        self.stats["total_chunks"] = 4
        with self.assertRaises(demo.CheckFailed):
            demo.check_stats(self.stats, self.doc)

    def test_total_indexed_pages_drift(self):
        self.stats["total_indexed_pages"] = 3
        with self.assertRaises(demo.CheckFailed):
            demo.check_stats(self.stats, self.doc)

    def test_mismatched_search_echo(self):
        self.search["question"] = "stale"
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_inconsistent_match_count(self):
        self.search["total_matches"] = 2
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_foreign_source(self):
        self.source["document_id"] = 'other'
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_incorrect_attribution(self):
        self.source["filename"] = 'other.pdf'
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_zero_page(self):
        self.source["page_number"] = 0
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_page_beyond_sample(self):
        self.source["page_number"] = 3
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_boolean_page(self):
        self.source["page_number"] = True
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_wrong_evidence_page(self):
        self.source["page_number"] = 2
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_blank_passage(self):
        self.source["text"] = ' '
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_irrelevant_passage(self):
        self.source["text"] = 'Wi-Fi is free'
        with self.assertRaises(demo.CheckFailed):
            demo.check_search(self.search, self.doc)

    def test_wrapped_pdf_lines(self):
        self.source["text"] = "8 books\n  for 21 days"
        demo.check_search(self.search, self.doc)

    def test_missing_page_citation(self):
        self.answer["answer"] = '8 books for 21 days'
        with self.assertRaises(demo.CheckFailed):
            demo.check_answer(self.answer, self.doc)

    def test_unknown_citation(self):
        self.answer["answer"] = '8 books for 21 days [1] [7]'
        with self.assertRaises(demo.CheckFailed):
            demo.check_answer(self.answer, self.doc)

    def test_wrong_loan_period(self):
        self.answer["answer"] = '8 books for 121 days [1]'
        with self.assertRaises(demo.CheckFailed):
            demo.check_answer(self.answer, self.doc)

    def test_wrong_book_limit(self):
        self.answer["answer"] = '18 books for 21 days [1]'
        with self.assertRaises(demo.CheckFailed):
            demo.check_answer(self.answer, self.doc)

    def test_absent_answer(self):
        self.answer["answer"] = None
        with self.assertRaises(demo.CheckFailed):
            demo.check_answer(self.answer, self.doc)

    def test_source_label_order(self):
        self.source["citation"] = "[2]"
        with self.assertRaises(demo.CheckFailed):
            demo.check_answer(self.answer, self.doc)

    def test_stale_answer(self):
        self.answer["question"] = "another request"
        with self.assertRaises(demo.CheckFailed):
            demo.check_answer(self.answer, self.doc)

    def test_citation_to_irrelevant_page(self):
        self.answer["sources"].append(dict(self.source, page_number=2, citation="[2]", text="Wi-Fi"))
        self.answer.update(total_sources=2, answer="8 books for 21 days [2]")
        with self.assertRaises(demo.CheckFailed):
            demo.check_answer(self.answer, self.doc)

    def test_formatted_and_spelled_out_terms(self):
        self.answer["answer"] = "**Eight books** for twenty-one days [1]"
        demo.check_answer(self.answer, self.doc)

    def test_short_revision(self):
        with self.assertRaises(demo.CheckFailed):
            demo.receipt("123", FRONT, API, "basic", [], None)

    def test_same_host_configuration(self):
        with self.assertRaises(demo.CheckFailed):
            demo.verify(FRONT, FRONT, 10, "basic", self.passed)

    def test_unbounded_socket_timeout(self):
        with self.assertRaises(demo.CheckFailed):
            demo.verify(FRONT, API, 0, "basic", self.passed)

    def test_unsupported_check_mode(self):
        with self.assertRaises(demo.CheckFailed):
            demo.verify(FRONT, API, 5, "all", self.passed)

    def test_receipt_captures_a_snapshot(self):
        report = demo.receipt(REV, FRONT, API, "basic", self.passed, None)
        self.passed.append("late")
        self.assertEqual(report["passed"], [])
        self.assertTrue(report["ok"])

    def test_receipt_collision_does_not_erase_prior_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.json"
            demo.write_receipt(path, {"ok": False})
            with self.assertRaises(FileExistsError):
                demo.write_receipt(path, {"ok": True})
            self.assertEqual(json.loads(path.read_text()), {"ok": False})

    def respond(self, url, frontend, timeout, payload=None):
        self.assertEqual(frontend, FRONT)
        self.assertEqual(timeout, 30)
        if url == FRONT + "/":
            headers = Message()
            headers["Content-Type"] = "text/html"
            return headers, b"<title>AI Document Q&amp;A Assistant</title>"
        self.assertTrue(url.startswith(API + "/"))
        route = url[len(API):]
        records = {
            "/health": {"status": "healthy"},
            "/capabilities": {"read_only_demo": True},
            "/documents": self.inventory, "/stats": self.stats,
            "/search/all": self.search, "/ask": self.answer,
        }
        if route in ("/search/all", "/ask"):
            self.assertEqual(payload["question"], demo.QUESTION)
        else:
            self.assertIsNone(payload)
        return self.headers, json.dumps(records[route]).encode()

    def test_complete_run(self):
        demo.verify(FRONT, API, 30, "answer", self.passed, self.respond)
        self.assertEqual(self.passed, ["frontend", "health", "read_only", "inventory",
                                       "statistics", "search", "answer"])

    def test_default_checks_do_not_spend_inference_quota(self):
        with patch.object(self, "respond", wraps=self.respond) as request:
            demo.verify(FRONT, API, 30, "basic", self.passed, request)
            self.assertEqual(request.call_count, 5)
            self.assertTrue(all(len(call.args) < 4 or call.args[3] is None for call in request.call_args_list))

    def test_retrieval_without_generation(self):
        demo.verify(FRONT, API, 30, "search", self.passed, self.respond)
        self.assertEqual(self.passed[-1], "search")
        self.assertNotIn("answer", self.passed)

    def test_inventory_failure_stops_before_search(self):
        self.doc["filename"] = "private"
        with self.assertRaises(demo.CheckFailed):
            demo.verify(FRONT, API, 30, "answer", self.passed, self.respond)
        self.assertEqual(self.passed, ["frontend", "health", "read_only"])

    def test_cli_redacts_transport_errors(self):
        output = StringIO()
        with patch.object(demo, "verify", side_effect=TimeoutError("hidden secret")), redirect_stdout(output):
            status = demo.main(["--frontend", FRONT, "--api", API, "--revision", REV])
        self.assertEqual(status, 1)
        self.assertNotIn("hidden secret", output.getvalue())
        self.assertFalse(json.loads(output.getvalue())["ok"])

    def test_cli_refuses_invalid_destinations_before_network_io(self):
        with patch.object(demo, "verify") as request, redirect_stderr(StringIO()):
            status = demo.main(["--frontend", FRONT, "--api", "http://bad.org", "--revision", REV])
        self.assertEqual(status, 2)
        request.assert_not_called()
