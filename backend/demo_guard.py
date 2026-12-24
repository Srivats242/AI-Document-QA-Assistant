"""Read-only public demo, bounded requests, and durable global admission limits."""

import math
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

MAX_JSON_BYTES = 16 * 1024
# Rolling windows in seconds. Reserve an attempted request even if it fails.
DEMO_LIMITS = {
    "ask": ((60, 1), (86400, 20)),
    "search": ((60, 12), (86400, 300)),
    "read": ((60, 60), (86400, 1000)),
}
SEARCH_PATHS = {"/search", "/search/all"}
POST_PATHS = SEARCH_PATHS | {"/ask"}


class DemoRateLimiter:
    """Shared admission state on the persistent disk, not keyed by IP."""

    def __init__(self, path: Path, *, clock=time.time):
        self.path = path
        self.clock = clock

    def admit(self, bucket: str) -> int | None:
        """Return retry-after seconds if denied; otherwise reserve one slot."""
        limits = DEMO_LIMITS[bucket]
        with closing(sqlite3.connect(str(self.path), timeout=3)) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS demo_events "
                "(bucket TEXT NOT NULL, admitted_at REAL NOT NULL)"
            )
            db.execute("BEGIN IMMEDIATE")
            now = self.clock()
            db.execute("DELETE FROM demo_events WHERE admitted_at <= ?", (now - 86400,))
            retry = 0
            for window, limit in limits:
                rows = db.execute(
                    "SELECT admitted_at FROM demo_events "
                    "WHERE bucket = ? AND admitted_at > ? ORDER BY admitted_at",
                    (bucket, now - window),
                ).fetchall()
                if len(rows) >= limit:
                    retry = max(retry, math.ceil(rows[len(rows) - limit][0] + window - now))
            if not retry:
                db.execute("INSERT INTO demo_events VALUES (?, ?)", (bucket, now))
            db.commit()
            return max(1, retry) if retry else None


class PublicDemoMiddleware:
    """Reject mutations before reading bodies; bound JSON and costly routes."""

    def __init__(self, app, limiter: DemoRateLimiter):
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        method = scope["method"]
        path = scope["path"].rstrip("/") or "/"

        async def reject(status, detail, headers=None):
            response = JSONResponse({"detail": detail}, status_code=status, headers=headers)
            await response(scope, receive, send)

        if method not in {"GET", "HEAD", "OPTIONS", "POST"} or (
            method == "POST" and path not in POST_PATHS
        ):
            return await reject(403, "This public demo is read-only. Document uploads and deletion are disabled.")

        if method == "POST":
            # Buffer at most a small JSON request, including streamed bodies.
            incoming = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                body = message.get("body", b"")
                if len(incoming) + len(body) > MAX_JSON_BYTES:
                    return await reject(413, "Request body exceeds the public demo limit.")
                incoming.extend(body)
                if not message.get("more_body", False):
                    break

            original_receive = receive
            delivered = False

            async def replay():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": bytes(incoming), "more_body": False}
                return await original_receive()

            receive = replay

        bucket = None
        if method == "POST":
            bucket = "ask" if path == "/ask" else "search"
        elif method in {"GET", "HEAD"} and (
            path == "/stats" or path == "/documents" or path.startswith("/documents/")
        ):
            bucket = "read"

        if bucket:
            try:
                retry_after = await run_in_threadpool(self.limiter.admit, bucket)
            except (sqlite3.Error, OSError):
                # Never fail open if usage reservations cannot be recorded.
                return await reject(503, "Public demo usage tracking is temporarily unavailable.")
            if retry_after is not None:
                return await reject(
                    429,
                    f"Shared public demo limit reached. Try again in {retry_after} seconds.",
                    {"Retry-After": str(retry_after)},
                )

        return await self.app(scope, receive, send)
