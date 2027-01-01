import unittest

from scripts.audit_public_data import audit, text_has_sensitive_marker, url_has_sensitive_query


class PublicDataAuditTests(unittest.TestCase):
    def test_detects_sensitive_query_key_without_echoing_value(self):
        self.assertTrue(url_has_sensitive_query("https://example.invalid/live.m3u8?access_token=fixture-only"))

    def test_allows_plain_public_url(self):
        self.assertFalse(url_has_sensitive_query("https://example.invalid/live.m3u8?quality=720p"))

    def test_detects_bearer_or_jwt_like_diagnostic(self):
        self.assertTrue(text_has_sensitive_marker("probe failed: Bearer fixture-value"))
        self.assertTrue(text_has_sensitive_marker("probe failed: eyJ" + "a" * 25 + "." + "b" * 15))

    def test_detects_sensitive_query_in_ffprobe_diagnostic(self):
        self.assertTrue(text_has_sensitive_marker("ffprobe failed: https://example.invalid/live.m3u8?session=fixture-only"))

    def test_audit_counts_only_and_does_not_need_real_credentials(self):
        channels = {"channels": [{"url": "https://example.invalid/a?token=fixture"}]}
        results = {"results": {"https://example.invalid/a?token=fixture": {
            "url": "https://example.invalid/a?token=fixture",
            "detail": "probe failed: Bearer fixture-value"
        }}}
        self.assertEqual(audit(channels, results), (3, 1))


if __name__ == "__main__":
    unittest.main()
