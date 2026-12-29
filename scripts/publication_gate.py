#!/usr/bin/env python3
"""Fail-closed publication policy for IPTV candidates; never modifies production data."""
import datetime as dt
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

REQUIRED = ("channel_url", "source_name", "license", "rights_evidence_url", "verified_at")
PRIVATE = re.compile(r"(?:token|auth|password|signature|session|key)=", re.I)

def validate_entry(item):
    if not isinstance(item, dict):
        return False, "entry_not_object"
    missing = [key for key in REQUIRED if not isinstance(item.get(key), str) or not item[key].strip()]
    if missing:
        return False, "missing:" + ",".join(missing)
    if item.get("redistribution_allowed") is not True:
        return False, "redistribution_not_explicitly_allowed"
    for field in ("channel_url", "rights_evidence_url"):
        parsed = urlparse(item[field])
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            return False, "unsafe_url:" + field
        if PRIVATE.search(parsed.query):
            return False, "private_or_signed_url:" + field
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", item["verified_at"]):
        return False, "invalid_verified_at"
    try:
        dt.date.fromisoformat(item["verified_at"])
    except ValueError:
        return False, "invalid_verified_at"
    return True, "approved_candidate"

def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        good = {"channel_url":"https://stream.example/live.m3u8","source_name":"Official broadcaster","license":"CC BY 4.0","rights_evidence_url":"https://broadcaster.example/terms","verified_at":"2026-12-26","redistribution_allowed":True}
        assert validate_entry(good)[0]
        for patch in ({"redistribution_allowed":False},{"redistribution_allowed":None},{"rights_evidence_url":""},{"channel_url":"http://stream.example/live.m3u8"},{"channel_url":"https://stream.example/live.m3u8?token=secret"},{"verified_at":"2026-02-30"},{"verified_at":"2026-99-99"}):
            bad = dict(good); bad.update(patch); assert not validate_entry(bad)[0], patch
        print("publication_gate_self_test=PASS cases=8")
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
