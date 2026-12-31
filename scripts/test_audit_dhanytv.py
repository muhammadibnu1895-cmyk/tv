import unittest
from audit_dhanytv import parse_entries, safe_for_probe

class PlaylistSafetyTests(unittest.TestCase):
    def entry(self, url, custom_headers=False):
        return {"name":"Example","url":url,"custom_headers":custom_headers}

    def test_parse_basic_m3u(self):
        rows = parse_entries('#EXTM3U\n#EXTINF:-1 tvg-id="X.id",Example\nhttps://ott-balancer.tvri.go.id/live/test.m3u8\n')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["tvg_id"], "X.id")
        self.assertFalse(rows[0]["custom_headers"])

    def test_parse_marks_custom_headers(self):
        rows = parse_entries('#EXTM3U\n#EXTINF:-1,Example\n#EXTVLCOPT:http-user-agent=test\nhttps://ott-balancer.tvri.go.id/live/test.m3u8\n')
        self.assertTrue(rows[0]["custom_headers"])

    def test_allowlisted_https_hls(self):
        self.assertTrue(safe_for_probe(self.entry("https://ott-balancer.tvri.go.id/live/test.m3u8")))

    def test_reject_non_allowlisted_host(self):
        self.assertFalse(safe_for_probe(self.entry("https://example.invalid/live/test.m3u8")))

    def test_reject_http(self):
        self.assertFalse(safe_for_probe(self.entry("http://ott-balancer.tvri.go.id/live/test.m3u8")))

    def test_reject_credentials_and_sensitive_query(self):
        self.assertFalse(safe_for_probe(self.entry("https://user:pass@ott-balancer.tvri.go.id/live/test.m3u8")))
        self.assertFalse(safe_for_probe(self.entry("https://ott-balancer.tvri.go.id/live/test.m3u8?token=private")))

    def test_reject_headers_and_non_hls(self):
        self.assertFalse(safe_for_probe(self.entry("https://ott-balancer.tvri.go.id/live/test.m3u8", True)))
        self.assertFalse(safe_for_probe(self.entry("https://ott-balancer.tvri.go.id/live/test.mpd")))

if __name__ == "__main__":
    unittest.main()
