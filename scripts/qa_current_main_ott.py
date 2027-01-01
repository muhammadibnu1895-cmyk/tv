#!/usr/bin/env python3
"""Read-only regression checks for the current INU TV production snapshot."""
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHANNELS = ROOT / "data/channels.json"
RESULTS = ROOT / "data/scan-results.json"
INDEX = ROOT / "index.html"
SENSITIVE = re.compile(r"(?:[?&](?:token|auth|password|signature|session|key|expires)=)", re.I)

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (CHANNELS, RESULTS)}
    catalog = load(CHANNELS)
    scan = load(RESULTS)
    channels = catalog.get("channels", [])
    urls = [c.get("url", "") for c in channels]
    assert channels, "catalog must not be empty"
    assert all(isinstance(u, str) and re.match(r"^https?://", u, re.I) for u in urls), "all entries must have HTTP(S) URLs"
    assert len(urls) == len(set(urls)), "duplicate stream URL found"
    sensitive_count = sum(bool(SENSITIVE.search(u)) for u in urls)
    assert sensitive_count == 0, f"public catalog contains {sensitive_count} URL(s) matching sensitive-parameter policy"
    assert scan.get("total") == len(channels), "scan total differs from catalog"
    records = scan.get("results", {})
    tested = sum(u in records for u in urls)
    ok = sum(u in records and records[u].get("status") == "ok" for u in urls)
    fail = sum(u in records and records[u].get("status") == "fail" for u in urls)
    untested = len(urls) - tested
    assert scan.get("tested") == tested, "tested count mismatch"
    assert scan.get("ok") == ok, "ok count mismatch"
    assert scan.get("fail") == fail, "fail count mismatch"
    assert scan.get("untested") == untested, "untested count mismatch"
    assert tested == ok + fail, "status accounting mismatch"

    lines = ["#EXTM3U"]
    for ch in channels:
        name = str(ch.get("name", "Unknown")).replace("\\r", " ").replace("\\n", " ")
        tvgid = str(ch.get("tvgId", "")).replace('"', "")
        group = str(ch.get("group", "")).replace('"', "")
        lines.append(f'#EXTINF:-1 tvg-id="{tvgid}" group-title="{group}",{name}')
        lines.append(ch["url"])
    m3u = "\\n".join(lines) + "\\n"
    assert m3u.startswith("#EXTM3U\\n")
    assert sum(1 for line in m3u.splitlines() if line.startswith("#EXTINF:")) == len(channels)
    assert sum(1 for line in m3u.splitlines() if re.match(r"^https?://", line, re.I)) == len(channels)
    html = INDEX.read_text(encoding="utf-8")
    assert "hls.js@1" in html, "expected HLS.js v1 browser integration not found"
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (CHANNELS, RESULTS)}
    assert before == after, "QA modified production JSON"
    print(f"Catalog URLs: {len(urls)}")
    print(f"Duplicate URLs: {len(urls) - len(set(urls))}")
    print(f"Sensitive-parameter policy matches: {sensitive_count}")
    print(f"Video detected (historical FFprobe): {ok}")
    print(f"Failed (historical FFprobe): {fail}")
    print(f"Untested: {untested}")
    print("M3U structure: PASS")
    print("Production JSON unchanged: PASS")
    print("Browser integration marker: HLS.js v1 present (not a browser playback test)")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"QA FAILED: {exc}", file=sys.stderr)
        raise
