#!/usr/bin/env python3
"""Fail-closed candidate policy checks. This is static validation, not DNS/redirect validation."""
import datetime as dt
import ipaddress
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

REQUIRED = ("channel_url", "source_name", "license", "rights_evidence_url", "verified_at")
PRIVATE_QUERY = re.compile(r"(?:token|auth|password|signature|session|key|credential|access_token|api_key|authinfo|usersessionid|userid)=", re.I)
LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan")

def safe_https(value):
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlparse(value)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        return False
    if parsed.username or parsed.password or parsed.fragment or PRIVATE_QUERY.search(parsed.query):
        return False
    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or any(host.endswith(s) for s in LOCAL_SUFFIXES):
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True
    return address.is_global

def validate_entry(item):
    if not isinstance(item, dict):
        return False, "entry_not_object"
    missing = [key for key in REQUIRED if not isinstance(item.get(key), str) or not item[key].strip()]
    if missing:
        return False, "missing:" + ",".join(missing)
    if item.get("redistribution_allowed") is not True:
        return False, "redistribution_not_explicitly_allowed"
    for field in ("channel_url", "rights_evidence_url"):
        if not safe_https(item[field]):
            return False, "unsafe_url:" + field
    try:
        verified = dt.date.fromisoformat(item["verified_at"])
        if verified.isoformat() != item["verified_at"] or verified > dt.date.today():
            return False, "invalid_verified_at"
    except ValueError:
        return False, "invalid_verified_at"
    return True, "approved_candidate"

def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        good = {"channel_url":"https://stream.example/live.m3u8","source_name":"Official broadcaster","license":"CC BY 4.0","rights_evidence_url":"https://broadcaster.example/terms","verified_at":dt.date.today().isoformat(),"redistribution_allowed":True}
        assert validate_entry(good)[0]
        for field, value in (
            ("redistribution_allowed", False),
            ("redistribution_allowed", None),
            ("channel_url", "http://stream.example/live.m3u8"),
            ("channel_url", "https://127.0.0.1/live.m3u8"),
            ("channel_url", "https://10.0.0.8/live.m3u8"),
            ("channel_url", "https://[::1]/live.m3u8"),
            ("channel_url", "https://localhost/live.m3u8"),
            ("channel_url", "https://media.local/live.m3u8"),
            ("channel_url", "https://user:pass@stream.example/live.m3u8"),
            ("channel_url", "https://stream.example/live.m3u8?token=fixture"),
            ("channel_url", "https://stream.example/live.m3u8?AuthInfo=fixture"),
            ("channel_url", "https://stream.example/live.m3u8?userSessionId=fixture"),
            ("channel_url", "https://stream.example/live.m3u8?userid=fixture"),
            ("rights_evidence_url", "https://evidence.example/terms#private"),
            ("verified_at", "2026-02-31"),
        ):
            bad = dict(good); bad[field] = value
            assert not validate_entry(bad)[0], (field, value)
        print("publication_gate_self_test=PASS cases=15")
        return 0
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/approved-candidates.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise SystemExit("candidate_manifest_must_be_array")
    rejected = []
    for index, item in enumerate(data):
        ok, reason = validate_entry(item)
        if not ok:
            rejected.append({"index": index, "reason": reason})
    print(json.dumps({"candidates":len(data),"approved":len(data)-len(rejected),"rejected":rejected}, indent=2))
    return 1 if rejected else 0

if __name__ == "__main__":
    raise SystemExit(main())
