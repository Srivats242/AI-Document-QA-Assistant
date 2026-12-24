import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app_config import DEFAULT_ORIGINS, get_config, load_config, parse_origins


class TestAppConfig(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve() / "backend"
        self.production = {
            "APP_ENV": "production",
            "CORS_ALLOWED_ORIGINS": "https://demo.example.test",
            "CHROMA_DB_PATH": str(self.root.parent / "mounted-data" / "chroma"),
            "GROQ_API_KEY": "test-placeholder-not-a-real-key",
        }

    def test_local_defaults_preserve_existing_database(self):
        config = load_config({}, self.root)
        self.assertEqual(config.environment, "development")
        self.assertEqual(config.cors_origins, DEFAULT_ORIGINS)
        self.assertEqual(config.chroma_db_path, self.root / "chroma_db")

    def test_relative_paths_are_backend_relative(self):
        config = load_config({"CHROMA_DB_PATH": "custom/index"}, self.root)
        self.assertEqual(config.chroma_db_path, self.root / "custom" / "index")

    def test_normalizes_and_deduplicates_origins(self):
        self.assertEqual(
            parse_origins("https://Demo.EXAMPLE.test:443/, https://demo.example.test, http://localhost:8080", production=False),
            ("https://demo.example.test", "http://localhost:8080"),
        )

    def test_rejects_invalid_origins(self):
        for value in (
            "*", "https://*.example.test", "example.test", "https://example.test/path",
            "https://user:pass@example.test", "https://example.test?query=1",
            "https://example.test#fragment", "", "https://example.test:bad",
            "https://example.test,",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_origins(value, production=False)

    def test_production_configuration(self):
        config = load_config(self.production, self.root)
        self.assertEqual(config.environment, "production")
        self.assertEqual(config.cors_origins, ("https://demo.example.test",))
        self.assertEqual(config.chroma_db_path, Path(self.production["CHROMA_DB_PATH"]))
        self.assertNotIn("test-placeholder-not-a-real-key", repr(config))

    def test_required_production_values(self):
        for name in ("CORS_ALLOWED_ORIGINS", "CHROMA_DB_PATH", "GROQ_API_KEY"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                load_config({k: v for k, v in self.production.items() if k != name}, self.root)

    def test_unsafe_production_settings_rejected(self):
        for overrides in (
            {"CORS_ALLOWED_ORIGINS": "http://demo.example.test"},
            {"CHROMA_DB_PATH": "relative/index"},
            {"CHROMA_DB_PATH": str(self.root / "chroma_db")},
            {"GROQ_API_KEY": "your_groq_api_key_here"},
            {"GROQ_API_KEY": " "},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                load_config({**self.production, **overrides}, self.root)

    def test_live_index_cannot_use_benchmark_database(self):
        for mode in ("development", "production"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                load_config({
                    **self.production, "APP_ENV": mode,
                    "CHROMA_DB_PATH": str(self.root / "evaluation" / "benchmark_db"),
                }, self.root)

    def test_rejects_invalid_mode_and_empty_path(self):
        for value in ({"APP_ENV": "produciton"}, {"CHROMA_DB_PATH": ""}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                load_config(value, self.root)

    @patch("app_config.load_dotenv")
    def test_config_cached_and_environment_precedence(self, dotenv):
        get_config.cache_clear()
        self.addCleanup(get_config.cache_clear)
        with patch.dict("os.environ", self.production, clear=True):
            first = get_config()
            self.assertIs(first, get_config())
            self.assertEqual(first.environment, "production")
        dotenv.assert_called_once()
        self.assertFalse(dotenv.call_args.kwargs["override"])
