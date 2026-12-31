import datetime as dt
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
            "verified_at": dt.date.today().isoformat(),
            "redistribution_allowed": True,
        }

    def test_explicitly_approved_https_candidate(self):
        self.assertEqual(GATE.validate_entry(self.good), (True, "approved_candidate"))

    def test_redistribution_must_be_boolean_true(self):
        for value in (False, None, "yes", 1):
            with self.subTest(value=value):
                self.assertFalse(GATE.validate_entry(dict(self.good, redistribution_allowed=value))[0])

    def test_http_is_rejected_for_both_urls(self):
        for field in ("channel_url", "rights_evidence_url"):
            with self.subTest(field=field):
                self.assertFalse(GATE.validate_entry(dict(self.good, **{field:"http://example.com/path"}))[0])

    def test_private_and_loopback_ip_literals_are_rejected(self):
        for host in ("127.0.0.1", "10.0.0.8", "192.168.1.2", "[::1]", "[fc00::1]"):
            with self.subTest(host=host):
                self.assertFalse(GATE.validate_entry(dict(self.good, channel_url=f"https://{host}/live.m3u8"))[0])

    def test_local_hostnames_are_rejected(self):
        for host in ("localhost", "box.local", "router.internal", "nas.lan"):
            with self.subTest(host=host):
                self.assertFalse(GATE.validate_entry(dict(self.good, channel_url=f"https://{host}/live.m3u8"))[0])

    def test_credentials_signed_queries_and_fragments_are_rejected(self):
        urls = (
            "https://user:pass@stream.example/live.m3u8",
            "https://stream.example/live.m3u8?token=fixture",
            "https://stream.example/live.m3u8?access_token=fixture",
            "https://stream.example/live.m3u8?AuthInfo=fixture",
            "https://stream.example/live.m3u8?userSessionId=fixture",
            "https://stream.example/live.m3u8?userid=fixture",
            "https://stream.example/live.m3u8#session",
        )
        for url in urls:
            with self.subTest(url=url):
                self.assertFalse(GATE.validate_entry(dict(self.good, channel_url=url))[0])

    def test_invalid_or_future_dates_are_rejected(self):
        for value in ("31-12-2026", "2026-02-31", "yesterday", (dt.date.today()+dt.timedelta(days=1)).isoformat()):
            with self.subTest(value=value):
                self.assertFalse(GATE.validate_entry(dict(self.good, verified_at=value))[0])

    def test_missing_rights_evidence_and_non_object_are_rejected(self):
        self.assertFalse(GATE.validate_entry(dict(self.good, rights_evidence_url=""))[0])
        self.assertFalse(GATE.validate_entry("not-an-object")[0])

if __name__ == "__main__":
    unittest.main()
