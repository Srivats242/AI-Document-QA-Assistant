import asyncio
import importlib.util
import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app_config import AppConfig
from demo_guard import DemoRateLimiter, MAX_JSON_BYTES, PublicDemoMiddleware


class TestDemoRateLimiter(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "usage.sqlite3"
        self.now = 100000.0
        self.limiter = DemoRateLimiter(self.path, clock=lambda: self.now)

    def test_restart_retains_reservation(self):
        self.assertIsNone(self.limiter.admit("ask"))
        restarted = DemoRateLimiter(self.path, clock=lambda: self.now)
        self.assertEqual(restarted.admit("ask"), 60)
        self.now += 60
        self.assertIsNone(restarted.admit("ask"))

    def test_rolling_daily_limit(self):
        for _ in range(20):
            self.assertIsNone(self.limiter.admit("ask"))
            self.now += 61
        self.assertEqual(self.limiter.admit("ask"), 86400 - 20 * 61)
        self.now = 100000.0 + 86400
        self.assertIsNone(self.limiter.admit("ask"))

    def test_separate_buckets(self):
        self.assertIsNone(self.limiter.admit("ask"))
        for _ in range(12):
            self.assertIsNone(self.limiter.admit("search"))
        self.assertEqual(self.limiter.admit("search"), 60)
        self.assertIsNone(self.limiter.admit("read"))

    def test_concurrent_admission_is_atomic(self):
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(lambda _: self.limiter.admit("ask"), range(8)))
        self.assertEqual(results.count(None), 1)
        self.assertEqual(results.count(60), 7)


class TestProductionDemoAPI(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        storage = Path(self.directory.name)
        config = AppConfig("production", ("https://demo.example.test",), storage)
        self.store = ModuleType("vector_store")
        for name in (
            "store_document", "search_document", "list_documents",
            "get_document_info", "delete_document", "search_all_documents",
            "search_answer_context", "get_document_by_hash", "get_document_stats",
        ):
            setattr(self.store, name, Mock())
        self.store.list_documents.return_value = []
        self.store.search_answer_context.return_value = [{
            "document_id": "public-doc", "filename": "sample.pdf",
            "page_number": 1, "text": "Public evidence.", "distance": 0.1,
        }]
        source = Path(__file__).resolve().parents[1] / "main.py"
        spec = importlib.util.spec_from_file_location("isolated_demo_main", source)
        self.main = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"vector_store": self.store}), patch(
            "app_config.get_config", return_value=config
        ):
            spec.loader.exec_module(self.main)
        self.client = TestClient(self.main.app)

    def test_capabilities_and_read_only_methods(self):
        self.assertEqual(self.client.get("/capabilities").json(), {"read_only_demo": True})
        for method, path in (("POST", "/upload"), ("POST", "/upload/"),
                             ("DELETE", "/documents/public-doc"), ("PUT", "/documents/public-doc")):
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path)
                self.assertEqual(response.status_code, 403)
        self.store.store_document.assert_not_called()
        self.store.delete_document.assert_not_called()
        self.assertEqual(self.client.get("/documents").status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 404)

    def test_ask_rate_limit_cors_and_no_second_generation(self):
        matches = self.store.search_answer_context.return_value
        with patch.object(self.main, "fit_answer_context", return_value=matches), patch.object(
            self.main, "generate_answer", return_value="Public evidence [1]."
        ) as generate:
            first = self.client.post("/ask", json={"question": "What is this?"})
            second = self.client.post("/ask", json={"question": "Again?"},
                                      headers={"Origin": "https://demo.example.test"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)
        self.assertGreater(int(second.headers["retry-after"]), 0)
        self.assertEqual(second.headers["access-control-allow-origin"], "https://demo.example.test")
        self.store.search_answer_context.assert_called_once()
        generate.assert_called_once()

    def test_bounded_body_and_no_reservation_for_oversized_request(self):
        response = self.client.post(
            "/ask", content=iter([b"x" * MAX_JSON_BYTES, b"y"]),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)
        self.store.search_answer_context.assert_not_called()
        self.assertFalse((Path(self.directory.name) / "demo_usage.sqlite3").exists())

    def test_usage_failure_is_closed(self):
        with patch("demo_guard.DemoRateLimiter.admit", side_effect=sqlite3.OperationalError("private path")):
            response = self.client.post("/ask", json={"question": "Question?"})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private path", response.text)
        self.store.search_answer_context.assert_not_called()

    def test_blocked_upload_never_reads_body(self):
        middleware = PublicDemoMiddleware(Mock(), Mock())
        sent = []

        async def receive():
            self.fail("Blocked upload must not read the request body")

        async def send(message):
            sent.append(message)

        asyncio.run(middleware({"type": "http", "method": "POST", "path": "/upload"}, receive, send))
        self.assertEqual(sent[0]["status"], 403)
