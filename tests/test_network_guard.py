import socket
import unittest
from unittest.mock import patch
from scripts.network_guard import public_addresses, safe_https_url, validate_redirect_chain

def answer(*ips):
    return [(socket.AF_INET if ":" not in ip else socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in ips]

class NetworkGuardTests(unittest.TestCase):
    def test_https_syntax_and_sensitive_query(self):
        self.assertTrue(safe_https_url("https://media.example/live.m3u8"))
        for value in ("http://media.example/a", "https://user:pass@media.example/a",
                      "https://media.example/a?AuthInfo=fixture", "https://localhost/a",
                      "https://media.example/a#fragment"):
            self.assertFalse(safe_https_url(value))

    def test_public_dns_answer_accepted(self):
        with patch("scripts.network_guard.socket.getaddrinfo", return_value=answer("8.8.8.8")):
            self.assertEqual(len(public_addresses("media.example")), 1)

    def test_mixed_public_private_dns_answer_rejected(self):
        with patch("scripts.network_guard.socket.getaddrinfo", return_value=answer("8.8.8.8", "127.0.0.1")):
            self.assertEqual(public_addresses("media.example"), [])

    def test_unresolved_dns_fails_closed(self):
        with patch("scripts.network_guard.socket.getaddrinfo", side_effect=socket.gaierror):
            self.assertEqual(public_addresses("missing.example"), [])

    def test_private_literal_rejected(self):
        self.assertEqual(public_addresses("10.0.0.8"), [])

    def test_redirect_chain_checks_every_hop(self):
        def resolver(host, *args):
            return answer("8.8.8.8") if host == "media.example" else answer("127.0.0.1")
        ok, reason = validate_redirect_chain(
            ["https://media.example/start", "https://internal.example/live"], resolver=resolver)
        self.assertFalse(ok)
        self.assertEqual(reason, "non_public_or_unresolved_host")

    def test_redirect_limit(self):
        urls = ["https://media.example/" + str(i) for i in range(7)]
        with patch("scripts.network_guard.socket.getaddrinfo", return_value=answer("8.8.8.8")):
            self.assertEqual(validate_redirect_chain(urls)[1], "redirect_limit_or_empty")

    def test_http_redirect_rejected(self):
        ok, reason = validate_redirect_chain(["https://media.example/a", "http://media.example/b"],
            resolver=lambda *args: answer("8.8.8.8"))
        self.assertFalse(ok)
        self.assertEqual(reason, "unsafe_redirect_url")

if __name__ == "__main__":
    unittest.main()
