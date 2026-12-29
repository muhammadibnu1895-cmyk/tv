import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.publication_gate import validate_entry

BASE = {
    "channel_url": "https://stream.example/live.m3u8",
    "source_name": "Official broadcaster",
    "license": "CC BY 4.0",
    "rights_evidence_url": "https://broadcaster.example/terms",
    "verified_at": "2026-12-26",
    "redistribution_allowed": True,
}

class PublicationGateTests(unittest.TestCase):
    def test_explicitly_approved_https_candidate(self):
        self.assertEqual(validate_entry(BASE), (True, "approved_candidate"))

    def test_rejects_non_object(self):
        self.assertFalse(validate_entry("not-an-object")[0])

    def test_rejects_missing_rights_evidence(self):
        item = dict(BASE, rights_evidence_url="")
        self.assertFalse(validate_entry(item)[0])

    def test_rejects_missing_license(self):
        item = dict(BASE, license="")
        self.assertFalse(validate_entry(item)[0])

    def test_requires_explicit_redistribution_permission(self):
        for value in (False, None, "yes", 1):
            with self.subTest(value=value):
                self.assertFalse(validate_entry(dict(BASE, redistribution_allowed=value))[0])

    def test_rejects_http_stream(self):
        self.assertFalse(validate_entry(dict(BASE, channel_url="http://stream.example/live.m3u8"))[0])

    def test_rejects_signed_or_private_query(self):
        for query in ("?token=redacted", "?signature=redacted", "?session=redacted"):
            with self.subTest(query=query):
                self.assertFalse(validate_entry(dict(BASE, channel_url="https://stream.example/live.m3u8"+query))[0])

    def test_rejects_url_userinfo(self):
        self.assertFalse(validate_entry(dict(BASE, channel_url="https://user:pass@stream.example/live.m3u8"))[0])

    def test_rejects_invalid_verification_date(self):
        for value in ("26-12-2026", "2026-2-6", ""):
            with self.subTest(value=value):
                self.assertFalse(validate_entry(dict(BASE, verified_at=value))[0])

    def test_rejects_impossible_calendar_dates(self):
        for value in ("2026-99-99", "2026-02-30", "2026-13-01"):
            with self.subTest(value=value):
                self.assertFalse(validate_entry(dict(BASE, verified_at=value))[0])

    def test_rejects_signed_rights_evidence_url(self):
        item = dict(BASE, rights_evidence_url="https://broadcaster.example/terms?signature=redacted")
        self.assertFalse(validate_entry(item)[0])

if __name__ == "__main__":
    unittest.main(verbosity=2)
