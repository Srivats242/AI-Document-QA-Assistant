"""Read-only smoke checks for the published Maple Library demo."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from urllib.request import HTTPRedirectHandler, Request, build_opener


class CheckFailed(ValueError):
    """Safe to display: messages never include upstream content."""


def require(condition, message):
    if not condition:
        raise CheckFailed(message)


def origin(value):
    require(isinstance(value, str) and value.startswith("https://"),
            "Expected an HTTPS origin")
    host = value[8:]
    labels = host.split(".")
    require(len(host) <= 253 and len(labels) >= 2 and
            all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                for part in labels) and labels[-1].isalpha(),
            "Expected a lowercase hostname without credentials, path or port")
    return value


MAX_BODY = 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CheckFailed("Unexpected redirect")


def fetch(url, frontend, timeout, payload=None):
    headers = {"Origin": frontend, "Accept-Encoding": "identity"}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    request = Request(url, data=body, headers=headers)
    with build_opener(NoRedirect).open(request, timeout=timeout) as response:
        require(response.status == 200, "Expected HTTP 200")
        data = response.read(MAX_BODY + 1)
        require(len(data) <= MAX_BODY, "Response exceeds size limit")
        return response.headers, data


def decode(headers, body, frontend):
    require(headers.get("Access-Control-Allow-Origin") == frontend,
            "Unexpected CORS origin")
    require(headers.get_content_type() == "application/json", "Expected JSON")
    try:
        result = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise CheckFailed("Invalid JSON") from None
    require(isinstance(result, dict), "Expected a JSON object")
    return result


def check_frontend(headers, body):
    require(headers.get_content_type() == "text/html", "Expected frontend HTML")
    require(b"Document Q&amp;A Assistant" in body or b"Document Q&A Assistant" in body,
            "Application title missing")


def check_health(data):
    require(data.get("status") == "healthy", "API is not healthy")


def check_permissions(data):
    require(data.get("read_only_demo") is True, "Public demo is not read-only")
