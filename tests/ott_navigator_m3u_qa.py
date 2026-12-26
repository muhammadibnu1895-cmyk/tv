#!/usr/bin/env python3
"""Offline OTT Navigator M3U structural QA. Does not fetch or publish streams."""
import json
import pathlib
import re
import sys
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parents[1]
catalog = json.loads((ROOT / "data/channels.json").read_text(encoding="utf-8"))
channels = catalog.get("channels")
assert isinstance(channels, list) and channels, "catalog channels must be a non-empty list"

lines = ["#EXTM3U"]
seen = set()
for index, channel in enumerate(channels, 1):
    assert isinstance(channel, dict), f"channel {index} must be an object"
    name = str(channel.get("name") or "").strip()
    url = str(channel.get("url") or "").strip()
    assert name, f"channel {index} has no name"
    parts = urlsplit(url)
    assert parts.scheme in ("http", "https") and parts.netloc, f"channel {index} URL must be absolute HTTP(S)"
    assert url not in seen, f"duplicate URL at channel {index}"
    seen.add(url)
    tvg_id = str(channel.get("tvgId") or "").replace('"', "'")
    group = str(channel.get("group") or "Uncategorized").replace('"', "'")
    logo = str(channel.get("logo") or "").replace('"', "'")
    safe_name = re.sub(r"[\\r\\n]+", " ", name).replace(",", " ")
    lines.append(f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-logo="{logo}" group-title="{group}",{safe_name}')
    lines.append(url)

m3u = "\\n".join(lines) + "\\n"
assert m3u.startswith("#EXTM3U\\n")
assert len(seen) == len(channels)
assert sum(1 for line in m3u.splitlines() if line.startswith("#EXTINF:")) == len(channels)
assert sum(1 for line in m3u.splitlines() if line.startswith(("http://", "https://"))) == len(channels)
print(json.dumps({
    "catalog_entries": len(channels),
    "unique_urls": len(seen),
    "duplicate_urls": 0,
    "m3u_extinf_entries": len(channels),
    "structural_validation": "passed",
    "network_playback_tested": False,
    "production_files_modified": False
}))
