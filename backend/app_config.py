"""Runtime configuration for the live API; benchmark paths remain independent."""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")


@dataclass(frozen=True)
class AppConfig:
    environment: str
    cors_origins: tuple[str, ...]
    chroma_db_path: Path


def parse_origins(value: str, *, production: bool) -> tuple[str, ...]:
    origins = []
    for raw in value.split(","):
        origin = raw.strip()
        try:
            parts = urlsplit(origin)
            host = parts.hostname
            port = parts.port
        except ValueError as exc:
            raise ValueError("CORS_ALLOWED_ORIGINS must contain valid HTTP(S) origins") from exc

        if (
            parts.scheme not in ("http", "https")
            or not host
            or not host.isascii()
            or any(char.isspace() for char in origin)
            or any(char in origin for char in ("*", "?", "#", "\\"))
            or parts.username is not None
            or parts.password is not None
            or parts.path not in ("", "/")
        ):
            raise ValueError("CORS_ALLOWED_ORIGINS must contain exact HTTP(S) origins")
        if production and parts.scheme != "https":
            raise ValueError("Production CORS origins must use HTTPS")

        # Browsers omit a default port and a trailing slash from Origin.
        host = f"[{host}]" if ":" in host else host
        default_port = 443 if parts.scheme == "https" else 80
        authority = host if port is None or port == default_port else f"{host}:{port}"
        normalized = f"{parts.scheme}://{authority}"
        if normalized not in origins:
            origins.append(normalized)
    return tuple(origins)


def load_config(environ: Mapping[str, str], backend_dir: Path = BACKEND_DIR) -> AppConfig:
    """Validate settings without loading models, a database, or a remote API."""
    root = backend_dir.resolve()
    environment = environ.get("APP_ENV", "development").strip().lower()
    if environment not in ("development", "production"):
        raise ValueError("APP_ENV must be development or production")
    production = environment == "production"

    raw_origins = environ.get("CORS_ALLOWED_ORIGINS")
    if raw_origins is None:
        if production:
            raise ValueError("Production requires explicit CORS_ALLOWED_ORIGINS")
        origins = DEFAULT_ORIGINS
    else:
        origins = parse_origins(raw_origins, production=production)

    raw_path = environ.get("CHROMA_DB_PATH")
    if raw_path is None:
        if production:
            raise ValueError("Production requires an explicit absolute CHROMA_DB_PATH")
        db_path = root / "chroma_db"
    else:
        if not raw_path.strip():
            raise ValueError("CHROMA_DB_PATH cannot be empty")
        db_path = Path(raw_path.strip()).expanduser()
        if production and not db_path.is_absolute():
            raise ValueError("Production CHROMA_DB_PATH must be absolute")
        if not db_path.is_absolute():
            db_path = root / db_path

    db_path = db_path.resolve()
    benchmark_path = (root / "evaluation" / "benchmark_db").resolve()
    if db_path == benchmark_path or benchmark_path in db_path.parents:
        raise ValueError("Live storage must not use the benchmark database")
    if production:
        dev_path = (root / "chroma_db").resolve()
        if db_path == dev_path or dev_path in db_path.parents:
            raise ValueError("Production must use a separate storage directory")
        key = environ.get("GROQ_API_KEY", "").strip()
        if not key or key == "your_groq_api_key_here":
            raise ValueError("Production requires a configured GROQ_API_KEY")

    return AppConfig(environment, origins, db_path)


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    # Host environment variables take precedence over backend/.env.
    load_dotenv(BACKEND_DIR / ".env", override=False)
    return load_config(os.environ)
