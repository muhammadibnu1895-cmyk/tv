#!/usr/bin/env python3
"""Offline M3U parser and synthetic HLS regression; never writes production data."""
import importlib.util
import json
import pathlib
import subprocess
import tempfile

spec = importlib.util.spec_from_file_location("inu_scan", "scripts/scan.py")
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

fixture = """#EXTM3U
#EXTINF:-1 tvg-id="Fixture.us" group-title="QA",Fixture Channel
https://media.example.org/live.m3u8
"""
parsed = scan.parse(fixture, "QA")
assert len(parsed) == 1
assert parsed[0]["tvgId"] == "Fixture.us"
assert parsed[0]["group"] == "QA"
assert parsed[0]["url"] == "https://media.example.org/live.m3u8"
assert len(scan.parse_gist(fixture)) == 1

# Test unsafe entries in isolation: a valid fixture must not mask rejection.
for parameter in ("token", "session", "expires", "signature", "auth"):
    unsafe = f"""#EXTM3U
#EXTINF:-1,Unsafe fixture
https://media.example.org/live.m3u8?{parameter}=fixture
"""
    assert scan.parse_gist(unsafe) == [], f"{parameter} candidate was not rejected"

non_hls = """#EXTM3U
#EXTINF:-1,Segment
https://media.example.org/segment.ts
"""
assert scan.parse_gist(non_hls) == []
assert scan.normalized_name("Example TV (720p)") == scan.normalized_name("Example TV")

with tempfile.TemporaryDirectory() as tmp:
    playlist = pathlib.Path(tmp) / "fixture.m3u8"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
        "-i", "testsrc=size=320x180:rate=10", "-f", "lavfi", "-i",
        "sine=frequency=1000:sample_rate=44100", "-t", "4", "-c:v",
        "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-f", "hls",
        "-hls_time", "1", "-hls_list_size", "0", str(playlist)
    ], check=True)
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,codec_name", "-of", "json", str(playlist)
    ], check=True, capture_output=True, text=True)
    streams = json.loads(probe.stdout)["streams"]
    assert any(s.get("codec_type") == "video" for s in streams)
    assert any(s.get("codec_type") == "audio" for s in streams)

print("M3U metadata parsing: PASS")
print("Token/session/expiry/signature/auth candidate rejection: PASS")
print("Non-HLS candidate rejection: PASS")
print("Channel-name normalization: PASS")
print("Synthetic HLS FFprobe video/audio: PASS")
print("Real OTT Navigator device playback: NOT TESTED")
print("Publication rights for third-party streams: NOT ASSERTED")
