import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from unittest.mock import patch

from seo_agent.wordpress_rank_math import WordPressRankMathProvider


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class FakeOpener:
    def __init__(self, responses):
        self.responses = responses
        self.urls = []

    def open(self, request, timeout):
        self.urls.append(request.full_url)
        payload = self.responses[request.full_url]
        return FakeResponse(payload)


class WordPressRankMathTests(unittest.TestCase):
    def make_provider(self, opener):
        return WordPressRankMathProvider(
            base_url="https://fuwa.com.vn",
            username="reader",
            application_password="secret",
            opener=opener,
        )

    def test_live_provider_reads_focus_keyword_without_writes(self):
        opener = FakeOpener({
            "https://fuwa.com.vn/wp-json/wp/v2/posts?slug=example-post&per_page=10&context=view": [
                {"id": 123, "link": "https://fuwa.com.vn/example-post/"}
            ],
            "https://fuwa.com.vn/wp-json/fuwa3e-agent2/v1/seo-meta/123": {
                "post_id": 123,
                "meta": {"rank_math_focus_keyword": {"state": "set", "value": "keyword chính"}},
            },
        })
        result = self.make_provider(opener).resolve("https://fuwa.com.vn/example-post/")
        self.assertEqual(result.status, "VERIFIED")
        self.assertEqual(result.focus_keyword, "keyword chính")
        self.assertEqual(len(opener.urls), 2)

    def test_missing_focus_keyword_is_not_inferred(self):
        opener = FakeOpener({
            "https://fuwa.com.vn/wp-json/wp/v2/posts?slug=example-post&per_page=10&context=view": [
                {"id": 123, "link": "https://fuwa.com.vn/example-post/"}
            ],
            "https://fuwa.com.vn/wp-json/fuwa3e-agent2/v1/seo-meta/123": {
                "post_id": 123,
                "meta": {"rank_math_focus_keyword": {"state": "not_set", "value": None}},
            },
        })
        result = self.make_provider(opener).resolve("https://fuwa.com.vn/example-post/")
        self.assertEqual(result.status, "NOT_SET")
        self.assertIsNone(result.focus_keyword)

    def test_non_allowed_host_is_rejected(self):
        with self.assertRaises(ValueError):
            WordPressRankMathProvider(
                base_url="https://example.com",
                username="reader",
                application_password="secret",
            )

    def test_env_file_does_not_need_to_be_copied_into_agent2(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text(
                "WP_BASE_URL=https://fuwa.com.vn\n"
                "WP_USERNAME=reader\n"
                "WP_APPLICATION_PASSWORD=secret\n",
                encoding="utf-8",
            )
            provider = WordPressRankMathProvider.from_env_file(path)
            self.assertEqual(provider.base_url, "https://fuwa.com.vn")
            self.assertEqual(provider.username, "reader")

    def test_agent1_process_environment_cannot_override_agent2_env_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text(
                "WP_BASE_URL=https://fuwa.com.vn\n"
                "WP_USERNAME=agent2-reader\n"
                "WP_APPLICATION_PASSWORD=agent2-secret\n",
                encoding="utf-8",
            )
            with patch.dict(
                os.environ,
                {
                    "WP_BASE_URL": "https://agent1.example.invalid",
                    "WP_USERNAME": "agent1-user",
                    "WP_APPLICATION_PASSWORD": "agent1-secret",
                },
                clear=False,
            ):
                provider = WordPressRankMathProvider.from_env_file(path)
            self.assertEqual(provider.username, "agent2-reader")
            self.assertEqual(provider.application_password, "agent2-secret")


if __name__ == "__main__":
    unittest.main()
