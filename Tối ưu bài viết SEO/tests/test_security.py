import unittest

from seo_agent.security import UnsafeUrlError, redact_secrets, validate_public_url, validate_redirect


class SecurityTests(unittest.TestCase):
    def test_rejects_private_and_unsafe_urls(self):
        for url in ("file:///etc/passwd", "http://localhost/x", "https://127.0.0.1/x", "https://10.0.0.4/x", "https://user:pass@example.com/x"):
            with self.subTest(url=url):
                with self.assertRaises(UnsafeUrlError):
                    validate_public_url(url)

    def test_accepts_https_public_url_and_relative_with_base(self):
        self.assertEqual(validate_public_url("https://Example.com/a#fragment"), "https://example.com/a")
        self.assertEqual(validate_public_url("/article", base_url="https://example.com"), "https://example.com/article")

    def test_redirect_cross_domain_requires_allowlist(self):
        with self.assertRaises(UnsafeUrlError):
            validate_redirect("https://example.com", "https://other.example/x")

    def test_redacts_secrets(self):
        self.assertEqual(redact_secrets("token=abc password=xyz"), "token=<redacted> password=<redacted>")

