"""Isolated media publication-policy tests; no production catalog integration."""
import unittest
import re
from urllib.parse import urlsplit

APPROVED_MEDIA_LICENSES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "PUBLIC-DOMAIN"}

def _https_url(value):
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlsplit(value.strip())
    return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password

def evaluate_candidate(candidate):
    if not isinstance(candidate, dict):
        return False, "invalid candidate metadata"
    if candidate.get("rights_verified") is not True:
        return False, "redistribution rights not explicitly verified"
    license_id = candidate.get("media_license")
    if license_id not in APPROVED_MEDIA_LICENSES:
        return False, "media license missing or not approved"
    if not _https_url(candidate.get("license_url")):
        return False, "verifiable license URL required"
    if not _https_url(candidate.get("source_url")):
        return False, "public source URL required"
    if not _https_url(candidate.get("attribution_url")):
        return False, "attribution/source backlink required"
    if license_id.startswith("CC-BY") and not str(candidate.get("attribution_text", "")).strip():
        return False, "CC attribution text required"
    return True, "evidence fields satisfy publication policy"


def validate_playlist_text(text):
    """Reject DRM/license directives and embedded access material before review."""
    if not isinstance(text, str) or not text.lstrip().startswith("#EXTM3U"):
        return False, "invalid_m3u"
    forbidden = (
        r"(?im)^\\s*#KODIPROP:.*(?:license|drm|widevine|clearkey)",
        r"(?im)^\\s*#EXTVLCOPT:.*(?:cookie|authorization|token)",
        r"(?i)(?:[?&](?:token|auth|signature|session|key)=|https://[^\\s/@:]+:[^\\s/@]+@)",
    )
    if any(re.search(pattern, text) for pattern in forbidden):
        return False, "drm_or_access_material"
    return True, "plain_m3u_candidate"

class PublicationGateTests(unittest.TestCase):
    def setUp(self):
        self.candidate = {
            "rights_verified": True, "media_license": "CC-BY-4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "source_url": "https://media.example.org/live.m3u8",
            "attribution_url": "https://media.example.org/credits",
            "attribution_text": "Title — Creator — source",
        }

    def test_explicit_cc_by_evidence(self):
        self.assertTrue(evaluate_candidate(self.candidate)[0])

    def test_unverified_rights_rejected(self):
        self.candidate["rights_verified"] = False
        self.assertFalse(evaluate_candidate(self.candidate)[0])

    def test_missing_license_rejected(self):
        self.candidate["media_license"] = None
        self.assertFalse(evaluate_candidate(self.candidate)[0])

    def test_software_license_not_media_license(self):
        self.candidate["media_license"] = "MIT"
        self.assertFalse(evaluate_candidate(self.candidate)[0])

    def test_cc_by_requires_attribution_text(self):
        self.candidate["attribution_text"] = ""
        self.assertFalse(evaluate_candidate(self.candidate)[0])

    def test_non_https_source_rejected(self):
        self.candidate["source_url"] = "http://media.example.org/live.m3u8"
        self.assertFalse(evaluate_candidate(self.candidate)[0])

    def test_credentials_in_url_rejected(self):
        self.candidate["source_url"] = "https://user:pass@media.example.org/live.m3u8"
        self.assertFalse(evaluate_candidate(self.candidate)[0])

    def test_plain_m3u_candidate_allowed_for_separate_rights_review(self):
        playlist = "#EXTM3U\\n#EXTINF:-1 tvg-id=\\"Demo.id\\",Demo\\nhttps://media.example/live.m3u8\\n"
        self.assertTrue(validate_playlist_text(playlist)[0])

    def test_drm_license_directive_rejected(self):
        playlist = "#EXTM3U\\n#KODIPROP:inputstream.adaptive.license_type=widevine\\n"
        self.assertFalse(validate_playlist_text(playlist)[0])

    def test_embedded_signed_access_material_rejected(self):
        playlist = "#EXTM3U\\nhttps://media.example/live.m3u8?token=REDACTED\\n"
        self.assertFalse(validate_playlist_text(playlist)[0])

    def test_non_m3u_rejected(self):
        self.assertFalse(validate_playlist_text("not a playlist")[0])

    def test_riot_playlist_without_rights_rejected(self):
        riot = {"rights_verified": False, "media_license": None,
                "source_url": "https://github.com/riotryulianto/iptv-playlists"}
        self.assertFalse(evaluate_candidate(riot)[0])

if __name__ == "__main__":
    unittest.main()
