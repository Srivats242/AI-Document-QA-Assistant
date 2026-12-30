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
