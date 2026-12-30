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


SAMPLE = "Fictional_Library_Service_Guide.pdf"


def positive(value):
    return type(value) is int and value > 0


def check_inventory(data):
    docs = data.get("documents")
    require(positive(data.get("count")) and data["count"] == 1 and
            isinstance(docs, list) and len(docs) == 1 and isinstance(docs[0], dict),
            "Expected exactly one public sample")
    doc = docs[0]
    require(doc.get("filename") == SAMPLE, "Unexpected public document")
    require(isinstance(doc.get("document_id"), str) and doc["document_id"].strip(),
            "Missing sample identifier")
    require(type(doc.get("indexed_pages")) is int and doc["indexed_pages"] == 2 and
            positive(doc.get("total_chunks")) and doc["total_chunks"] >= 2,
            "Incomplete sample index")
    return doc


def check_stats(data, doc):
    expected = {"total_documents": 1, "total_indexed_pages": 2,
                "total_chunks": doc["total_chunks"]}
    for key, count in expected.items():
        require(positive(data.get(key)) and data[key] == count, "Statistics mismatch")


QUESTION = "How many books may a member borrow and for how long?"


def check_sources(items, count, doc):
    require(positive(count) and isinstance(items, list) and len(items) == count,
            "Inconsistent evidence count")
    for source in items:
        require(isinstance(source, dict) and source.get("filename") == SAMPLE and
                source.get("document_id") == doc["document_id"], "Unexpected source")
        require(positive(source.get("page_number")) and source["page_number"] <= 2,
                "Invalid page reference")
        require(isinstance(source.get("text"), str) and source["text"].strip(),
                "Missing evidence text")
    return [s for s in items if s["page_number"] == 1 and
            "8 books for 21 days" in " ".join(s["text"].lower().split())]


def check_search(data, doc):
    require(data.get("question") == QUESTION, "Unexpected search question")
    require(check_sources(data.get("matches"), data.get("total_matches"), doc),
            "Borrowing policy missing from results")


def check_answer(data, doc):
    require(data.get("question") == QUESTION, "Unexpected answer question")
    answer = data.get("answer")
    require(isinstance(answer, str), "Missing answer text")
    cleaned = answer.lower().replace("*", "")
    require(re.search(r"\b(?:8|eight)\s+books\b", cleaned) and
            re.search(r"\b(?:21|twenty[- ]one)\s+days\b", cleaned),
            "Expected borrowing terms missing")
    sources = data.get("sources")
    evidence = check_sources(sources, data.get("total_sources"), doc)
    for number, source in enumerate(sources, 1):
        require(source.get("citation") == f"[{number}]", "Invalid citation numbering")
    cited = set(re.findall(r"\[\d+\]", answer))
    require(cited <= {s["citation"] for s in sources}, "Unknown citation")
    require(any(s["citation"] in cited for s in evidence), "Missing supporting citation")


def verify(frontend, api, timeout, mode, passed, request=fetch):
    origin(frontend)
    origin(api)
    require(frontend != api, "Use distinct frontend and API origins")
    require(mode in ("basic", "search", "answer"), "Invalid verification mode")
    require(type(timeout) is int and 1 <= timeout <= 120, "Invalid timeout")

    def get(path, payload=None):
        headers, body = request(api + path, frontend, timeout, payload)
        return decode(headers, body, frontend)

    check_frontend(*request(frontend + "/", frontend, timeout))
    passed.append("frontend")
    check_health(get("/health"))
    passed.append("health")
    check_permissions(get("/capabilities"))
    passed.append("read_only")
    doc = check_inventory(get("/documents"))
    passed.append("inventory")
    check_stats(get("/stats"), doc)
    passed.append("statistics")
    if mode != "basic":
        check_search(get("/search/all", {"question": QUESTION, "limit": 3}), doc)
        passed.append("search")
    if mode == "answer":
        check_answer(get("/ask", {"question": QUESTION, "limit": 2}), doc)
        passed.append("answer")


def receipt(revision, frontend, api, mode, passed, error):
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "Expected full commit SHA")
    return {
        "revision": revision,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "frontend": origin(frontend),
        "api": origin(api),
        "mode": mode,
        "passed": list(passed),
        "ok": error is None,
        "failure": error,
    }


def write_receipt(path, report):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", required=True)
    parser.add_argument("--api", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--mode", choices=["basic", "search", "answer"], default="basic")
    parser.add_argument("--timeout", type=int, default=30, help="Socket timeout in seconds")
    parser.add_argument("--report", type=Path, help="Create a new JSON receipt")
    args = parser.parse_args(argv)
    passed = []
    try:
        report = receipt(args.revision, args.frontend, args.api, args.mode, [], None)
    except CheckFailed as exc:
        print(str(exc), file=sys.stderr)
        return 2
    error = None
    try:
        verify(args.frontend, args.api, args.timeout, args.mode, passed)
    except CheckFailed as exc:
        error = str(exc)
    except Exception as exc:
        error = "Request failed: " + type(exc).__name__
    report.update(ok=error is None, passed=passed, failure=error)
    print(json.dumps(report, indent=2))
    if args.report:
        try:
            write_receipt(args.report, report)
        except OSError:
            print("Could not create a new verification receipt", file=sys.stderr)
            return 2
    return int(error is not None)


if __name__ == "__main__":
    sys.exit(main())
