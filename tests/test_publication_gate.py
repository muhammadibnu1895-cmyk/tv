import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("publication_gate", ROOT / "scripts" / "publication_gate.py")
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


class PublicationGateTests(unittest.TestCase):
    def setUp(self):
        self.good = {
            "channel_url": "https://stream.example/live.m3u8",
            "source_name": "Official broadcaster",
            "license": "CC BY 4.0",
            "rights_evidence_url": "https://broadcaster.example/terms",
            "verified_at": "2026-12-28",
            "redistribution_allowed": True,
        }

    def test_explicitly_approved_https_candidate(self):
        self.assertEqual(GATE.validate_entry(self.good), (True, "approved_candidate"))

    def test_missing_rights_evidence_is_rejected(self):
        candidate = dict(self.good, rights_evidence_url="")
        self.assertFalse(GATE.validate_entry(candidate)[0])

    def test_redistribution_must_be_explicit(self):
        for value in (False, None, "yes", 1):
            with self.subTest(value=value):
                self.assertFalse(GATE.validate_entry(dict(self.good, redistribution_allowed=value))[0])

    def test_http_stream_is_rejected(self):
        self.assertFalse(GATE.validate_entry(dict(self.good, channel_url="http://stream.example/live.m3u8"))[0])

    def test_credentials_and_signed_query_are_rejected(self):
        cases = (
            "https://user:pass@stream.example/live.m3u8",
            "https://stream.example/live.m3u8?token=redacted",
            "https://stream.example/live.m3u8?signature=redacted",
        )
        for url in cases:
            with self.subTest(url=url):
                self.assertFalse(GATE.validate_entry(dict(self.good, channel_url=url))[0])

    def test_invalid_verification_date_is_rejected(self):
        for value in ("28-12-2026", "2026-02-31", "yesterday"):
            with self.subTest(value=value):
                self.assertFalse(GATE.validate_entry(dict(self.good, verified_at=value))[0])

    def test_non_object_is_rejected(self):
        self.assertFalse(GATE.validate_entry("not-an-object")[0])


if __name__ == "__main__":
    unittest.main()
