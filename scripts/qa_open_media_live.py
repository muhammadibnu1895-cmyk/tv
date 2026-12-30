#!/usr/bin/env python3
"""Verify the separately licensed Open Media M3U and probe its public HLS stream."""
import json
import pathlib
import re
import subprocess
import sys
from urllib.parse import urlparse

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLAYLIST = ROOT / "playlists" / "open-media.m3u"
SENSITIVE = re.compile(r"(?:token|auth|password|signature|session|key)=", re.I)


def main():
    lines = PLAYLIST.read_text(encoding="utf-8").splitlines()
    assert lines and lines[0].strip() == "#EXTM3U", "invalid M3U header"
    assert any("ireplay.tv/blog/" in line for line in lines if line.startswith("#")), "source attribution missing"
    assert any("Creative Commons Attribution" in line for line in lines if line.startswith("#")), "license attribution missing"
    entries = []
    pending = False
    for line in lines:
        line = line.strip()
        if line.startswith("#EXTINF:"):
            assert not pending, "EXTINF without stream URL"
            pending = True
        elif pending and line and not line.startswith("#"):
            entries.append(line)
            pending = False
    assert not pending, "last EXTINF has no URL"
    assert len(entries) == 1, f"expected one Open Media entry, got {len(entries)}"
    parsed = urlparse(entries[0])
    assert parsed.scheme == "https" and parsed.hostname, "stream must use public HTTPS"
    assert not parsed.username and not parsed.password, "embedded credentials are forbidden"
    assert not SENSITIVE.search(parsed.query), "signed/private query parameter is forbidden"

    command = [
        "ffprobe", "-v", "error", "-rw_timeout", "20000000",
        "-analyzeduration", "3000000", "-probesize", "1500000",
        "-read_intervals", "%+8", "-show_entries",
        "stream=codec_type,codec_name", "-of", "json", entries[0],
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise RuntimeError("FFprobe failed: " + (result.stderr or "no diagnostic")[-500:])
    streams = json.loads(result.stdout or "{}").get("streams", [])
    videos = [s for s in streams if s.get("codec_type") == "video"]
    assert videos, "public Open Media stream has no detected video"
    print("Open Media M3U attribution and URL policy: PASS")
    print("Public HLS FFprobe video: PASS")
    print("Video codec: " + str(videos[0].get("codec_name", "unknown")))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("OPEN MEDIA QA FAILED: " + str(exc), file=sys.stderr)
        raise
