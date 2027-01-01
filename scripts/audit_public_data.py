#!/usr/bin/env python3
"""Read-only audit for credential-like values in public INU TV scan JSON.

Only counts are printed. Values and URLs are never emitted.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SENSITIVE_KEYS = re.compile(
    r"(?:^|[_-])(?:token|access_token|auth|authinfo|authorization|api[_-]?key|"
    r"session|sessionid|signature|sig|password|passwd|license[_-]?key)(?:$|[_-])",
    re.IGNORECASE,
)
SENSITIVE_TEXT_QUERY = re.compile(
    r"[?&](?:token|access_token|auth|authinfo|authorization|api[_-]?key|"
    r"session|sessionid|signature|sig|password|passwd|license[_-]?key)=",
    re.IGNORECASE,
)
VALUE_MARKERS = re.compile(
    r"(?:bearer\s+[a-z0-9._~+/-]+=*|eyJ[a-zA-Z0-9_-]{20,}\.[a-zA-Z0-9_-]{10,})",
    re.IGNORECASE,
)


def url_has_sensitive_query(value):
    if not isinstance(value, str):
        return False
    try:
        return any(SENSITIVE_KEYS.search(key) for key, _ in parse_qsl(urlsplit(value).query, keep_blank_values=True))
    except ValueError:
        return False


def text_has_sensitive_marker(value):
    return isinstance(value, str) and bool(VALUE_MARKERS.search(value) or SENSITIVE_TEXT_QUERY.search(value))


def audit(channels, results):
    url_fields = 0
    diagnostic_fields = 0
    for item in channels.get("channels", []):
        if isinstance(item, dict) and url_has_sensitive_query(item.get("url")):
            url_fields += 1
    records = results.get("results", {})
    if isinstance(records, dict):
        for key, item in records.items():
            if url_has_sensitive_query(key):
                url_fields += 1
            if not isinstance(item, dict):
                continue
            if url_has_sensitive_query(item.get("url")):
                url_fields += 1
            if text_has_sensitive_marker(item.get("detail")):
                diagnostic_fields += 1
    return url_fields, diagnostic_fields


def main():
    data = ROOT / "data"
    channels = json.loads((data / "channels.json").read_text(encoding="utf-8"))
    results = json.loads((data / "scan-results.json").read_text(encoding="utf-8"))
    urls, diagnostics = audit(channels, results)
    print(f"credential_like_url_fields={urls}")
    print(f"credential_like_diagnostic_fields={diagnostics}")
    if urls or diagnostics:
        print("PUBLIC_DATA_AUDIT=FAIL (values suppressed)")
        return 1
    print("PUBLIC_DATA_AUDIT=PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
