#!/usr/bin/env python3
"""Isolated, read-only assessment of DhanyTV OTT playlist for INU TV.

Never writes the production catalog and never emits streaming URLs or headers
to the report/logs. Only probes a small list of broadcaster-origin candidates.
"""
import argparse
import concurrent.futures
import datetime as dt
import ipaddress
import json
import pathlib
import re
import subprocess
import urllib.parse
import urllib.request

SOURCE = "https://raw.githubusercontent.com/dhasap/dhanytv/main/dhanytv-ott.m3u"
BASE = pathlib.Path(__file__).resolve().parents[1]
ALLOWED_PROBE_HOSTS = {
    "ott-balancer.tvri.go.id",
    "edge.medcom.id",
    "nusantaratv.siar.us",
}
SENSITIVE_QUERY = re.compile(r"(?:^|[&;])(?:token|key|auth|signature|session|expires|password|secret|license)=", re.I)

def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "INU-TV-Compatibility-Audit/1.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(8_000_000).decode("utf-8", "replace")

def parse_entries(content):
    entries = []
    meta = None
    headers = False
    for raw in content.splitlines():
        line = raw.strip()
        if line.startswith("#EXTINF:"):
            attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', line))
            meta = {"name": line.rsplit(",", 1)[-1].strip()[:100],
                    "tvg_id": attrs.get("tvg-id", ""), "group": attrs.get("group-title", "")}
            headers = False
        elif meta is not None and line.startswith(("#EXTVLCOPT:", "#KODIPROP:", "#EXTHTTP:", "#EXTGRP:")):
            if not line.startswith("#EXTGRP:"):
                headers = True
        elif meta is not None and line and not line.startswith("#"):
            entries.append({**meta, "url": line, "custom_headers": headers})
            meta = None
    return entries

def safe_for_probe(item):
    if item["custom_headers"]:
        return False
    try:
        url = urllib.parse.urlsplit(item["url"])
        host = (url.hostname or "").lower()
        if host not in ALLOWED_PROBE_HOSTS or url.scheme != "https" or url.username or url.password:
            return False
        if not url.path.lower().endswith(".m3u8") or SENSITIVE_QUERY.search(url.query):
            return False
        return True
    except ValueError:
        return False

def probe(item, timeout):
    cmd = ["ffprobe", "-v", "error", "-rw_timeout", str(timeout * 1000000),
           "-analyzeduration", "2000000", "-probesize", "1500000",
           "-show_entries", "stream=codec_type,codec_name", "-of", "json", item["url"]]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout+4)
        streams = json.loads(proc.stdout or "{}").get("streams", []) if proc.returncode == 0 else []
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        status = "video_detected" if video else "failed"
        codec = str(video.get("codec_name", ""))[:30] if video else ""
    except (subprocess.TimeoutExpired, OSError, ValueError):
        status, codec = "failed", ""
    return {"channel": item["name"], "status": status, "codec": codec}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=12)
    ap.add_argument("--output", default="audit-output/dhanytv-summary.json")
    args = ap.parse_args()
    if not (0 <= args.limit <= 12 and 1 <= args.timeout <= 30):
        ap.error("invalid probe limit/timeout")

    incoming = parse_entries(download(SOURCE))
    if not incoming:
        raise SystemExit("Source empty or invalid - do not publish anything")
    old = json.loads((BASE / "data/channels.json").read_text(encoding="utf-8"))
    current = old.get("channels", [])
    existing = {item.get("url") for item in current}
    urls = [c["url"] for c in incoming]
    unique = set(urls)
    with_headers = sum(bool(c["custom_headers"]) for c in incoming)
    matches = len(unique & existing)
    candidates = [e for e in incoming if safe_for_probe(e)]
    # Official broadcasters only, diverse by name; report never contains URLs.
    chosen = []
    chosen_names = set()
    for entry in candidates:
        if entry["name"] not in chosen_names and len(chosen) < args.limit:
            chosen.append(entry)
            chosen_names.add(entry["name"])

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        tests = list(pool.map(lambda x: probe(x, args.timeout), chosen))
    tested_ok = sum(x["status"] == "video_detected" for x in tests)
    report = {
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "source": "dhasap/dhanytv:dhanytv-ott.m3u",
        "testMethod": "ffprobe direct-video detection; not proof of rights, browser compatibility, CORS, or DRM support",
        "sourceEntries": len(incoming),
        "sourceUniqueUrls": len(unique),
        "sourceDuplicateUrls": len(urls)-len(unique),
        "sourceEntriesWithCustomHeaders": with_headers,
        "existingCatalogUrls": len(existing),
        "exactUrlOverlap": matches,
        "newUniqueUrlsNotInExisting": len(unique - existing),
        "narrowDirectProbeCandidates": len(candidates),
        "sampleProbed": len(tests),
        "sampleVideoDetected": tested_ok,
        "sampleFailed": len(tests)-tested_ok,
        "eligibleSampleNotProbed": max(0, len(candidates)-len(tests)),
        "tests": tests,
        "rightsClearedForRepublishing": False,
        "productionChanged": False,
    }
    output = BASE / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    # Only non-sensitive aggregate results in job logs.
    print("DhanyTV audit:", json.dumps({k: v for k, v in report.items()
           if k not in ("tests", "generatedAt")}, ensure_ascii=False))

if __name__ == "__main__":
    main()
