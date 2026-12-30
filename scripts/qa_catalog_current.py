#!/usr/bin/env python3
"""Read-only catalog accounting and freshness QA against the checked-out production snapshot."""
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
catalog_path = ROOT / "data/channels.json"
scan_path = ROOT / "data/scan-results.json"
before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (catalog_path, scan_path)}
catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
scan = json.loads(scan_path.read_text(encoding="utf-8"))
channels = catalog.get("channels", [])
urls = [item.get("url") for item in channels]
assert all(isinstance(url, str) and url.startswith(("http://", "https://")) for url in urls)
unique = set(urls)
duplicates = len(urls) - len(unique)
assert duplicates == 0, f"duplicate URLs: {duplicates}"
results = scan.get("results", {})
tested = sum(url in results for url in urls)
ok = sum(url in results and results[url].get("status") == "ok" for url in urls)
failed = sum(url in results and results[url].get("status") == "fail" for url in urls)
untested = len(urls) - tested
assert scan.get("total") == len(urls)
assert scan.get("tested") == tested
assert scan.get("ok") == ok
assert scan.get("fail") == failed
assert scan.get("untested") == untested
assert tested == ok + failed

now = dt.datetime.now(dt.timezone.utc)
ages = {"under_24h": 0, "1_to_7d": 0, "7_to_30d": 0, "over_30d": 0}
for url in urls:
    item = results.get(url)
    if not item:
        continue
    stamp = dt.datetime.fromisoformat(item["checkedAt"].replace("Z", "+00:00"))
    age = (now - stamp).total_seconds()
    assert age >= 0, "future checkedAt for catalog entry"
    days = age / 86400
    bucket = "under_24h" if days < 1 else "1_to_7d" if days < 7 else "7_to_30d" if days < 30 else "over_30d"
    ages[bucket] += 1
assert sum(ages.values()) == tested
after = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (catalog_path, scan_path)}
assert before == after, "QA modified production JSON"
print(json.dumps({
    "catalog_generated_at": catalog.get("generatedAt"),
    "scan_generated_at": scan.get("generatedAt"),
    "channels": len(urls), "unique_urls": len(unique), "duplicate_urls": duplicates,
    "tested": tested, "video_detected": ok, "failed": failed, "untested": untested,
    "freshness_buckets": ages, "stale_over_30d": ages["over_30d"],
    "production_files_read_only": before == after
}, indent=2))
